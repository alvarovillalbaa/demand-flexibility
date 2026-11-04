"""Causal activation, revealed disturbances and paired delivery measurement."""
from copy import deepcopy
from .assets import (VERSION, digest, initial, power, reference, reference_action,
                     target, validate_asset)
from .aggregation import availability_prediction
from .verification import trajectory


def execute(assets, commands, s, disturbance, *, local_guard=True, activation_rule=False):
    begin, end = s["event"]
    result, flags = {}, []
    for original in assets:
        a = deepcopy(original)
        k, state = a["asset_id"], initial(a)
        result[k] = []
        expired = False
        for t in range(s["steps"]):
            if t == begin:
                reason = None
                if k in disturbance.get("optout_ids", []):
                    reason = "participation_optout"
                if disturbance.get("communication_loss"):
                    reason = "communication_loss"
                if disturbance.get("delay_steps", 0):
                    reason = "delayed_instruction_changed_state"
                if disturbance.get("thermal_bias", 0) and a["type"] == "thermal":
                    reason = "weather_update"
                if disturbance.get("deadline_shift", 0) and a["type"] != "thermal":
                    a["deadline"] += disturbance["deadline_shift"]
                    reason = "changed_deadline"
                if reason:
                    expired = True
                    flags.append({"asset_id": k, "step": t, "reason": reason})
            u = round(commands[k][t] * s["interval_s"] / 3600 * a["efficiency"] / a["quantum_kwh"])
            if activation_rule and t >= end:
                u = reference_action(a, s, t, state)
            if expired:
                u = reference_action(a, s, t, state)
            if local_guard:
                old = u
                if a["type"] == "thermal":
                    u = max(s["heat_units"][t] - state,
                            min(u, a["capacity_units"] - state + s["heat_units"][t]))
                    # Recover the declared terminal state without using future weather.
                    if t == s["steps"] - 1:
                        u = initial(a) - state + s["heat_units"][t]
                elif a["arrival"] <= t < a["deadline"]:
                    remaining = target(a) - state
                    if a["type"] == "job" and not a["interruptible"] and 0 < state < target(a):
                        u = a["max_units"]
                    if remaining >= (a["deadline"] - t) * a["max_units"]:
                        u = a["max_units"]
                    u = min(u, remaining)
                else:
                    u = 0
                u = max(0, min(a["max_units"], u)) if a["available"][t] else 0
                if old != u:
                    flags.append({"asset_id": k, "step": t, "reason": "local_service_guard"})
            result[k].append(power(a, u, s))
            state += u - (s["heat_units"][t] if a["type"] == "thermal" else 0)
    return result, flags


def realize(planning_scenario, disturbance):
    s = deepcopy(planning_scenario)
    begin, end = s["event"]
    for t in range(begin, end):
        s["heat_units"][t] += disturbance.get("thermal_bias", 0)
    return s


def verify(schedule, counterfactual, protocol):
    """Verify the plan, then evaluate it against a separately supplied realization.

    Counterfactual contains the actual scenario and revealed disturbance. The
    policy identity is fixed; a caller cannot supply an inflated baseline trace.
    """
    from .scheduling import validate_request
    # Validate stored powers instead of trusting a producer's verdict. Re-running
    # optimization is unnecessary: feasibility and causality are the acceptance gate.
    p = schedule["portfolio"]
    from .aggregation import compose
    if compose(p["envelopes"], p["uncertainty"]) != p:
        raise ValueError("changed portfolio")
    s = p["envelopes"][0]["scenario"]
    assets = [e["asset"] for e in p["envelopes"]]
    actual = counterfactual["scenario"]
    disturbance = counterfactual["disturbance"]
    if realize(s, disturbance) != actual:
        raise ValueError("counterfactual exogenous realization mismatch")
    if protocol["baseline_id"] != "reference-v1" or schedule["request"]["baseline_id"] != "reference-v1":
        raise ValueError("unregistered baseline")
    if protocol["minimum_recovery_s"] > (s["steps"] - s["event"][1]) * s["interval_s"]:
        raise ValueError("insufficient recovery horizon")
    # Request validation shares the scheduler's parser but does not inspect outcomes.
    if schedule["schema_version"] != VERSION or schedule["type"] != "FlexSchedule":
        raise ValueError("unsupported schedule")
    locked_steps = validate_request(schedule["request"], s)
    keys = {a["asset_id"] for a in assets}
    if set(schedule["power_kw"]) != keys:
        raise ValueError("schedule asset ownership mismatch")
    for a in assets:
        validate_asset(a, s)
        k = a["asset_id"]
        if not trajectory(a, schedule["power_kw"][k], s)["valid"]:
            raise ValueError("accepted schedule violates deterministic constraints")
        if schedule["power_kw"][k][:locked_steps] != reference(a, s)[:locked_steps]:
            raise ValueError("schedule acts before notice")
        if schedule["baseline_power_kw"][k] != reference(a, s):
            raise ValueError("inflated counterfactual")
    baseline = {a["asset_id"]: reference(a, actual) for a in assets}
    # The reference also receives deadline changes at activation, using its current state.
    base_actual, base_flags = execute(assets, baseline, actual, disturbance)
    delivered, flags = execute(assets, schedule["power_kw"], actual, disturbance)
    checks, base_checks = {}, {}
    for a0 in assets:
        a = deepcopy(a0)
        if a["type"] != "thermal":
            a["deadline"] += disturbance.get("deadline_shift", 0)
        checks[a["asset_id"]] = trajectory(a, delivered[a["asset_id"]], actual)
        base_checks[a["asset_id"]] = trajectory(a, base_actual[a["asset_id"]], actual)
    n, (begin, end), dt = s["steps"], s["event"], s["interval_s"] / 3600
    aggregate = lambda powers: [actual["uncontrolled_kw"][t] + sum(v[t] for v in powers.values()) for t in range(n)]
    bp, dp = aggregate(base_actual), aggregate(delivered)
    delta = [b - d for b, d in zip(bp, dp)]
    peak = max(bp[begin:end])
    peak_reduction = peak - max(dp[begin:end])
    capacities = {k: max(0, sum(baseline_plan[t] - schedule["power_kw"][k][t] for t in range(begin, end)) / (end - begin))
                  for k, baseline_plan in schedule["baseline_power_kw"].items()}
    predictions = [availability_prediction(capacities, schedule["request"]["requested_reduction_kw"],
                                          {**p["uncertainty"], "method": method})
                   for method in ("joint_empirical", "independent")]
    physical_available = set(keys) - set(disturbance.get("optout_ids", []))
    available_offer = sum(c for k, c in capacities.items() if k in physical_available)
    if disturbance.get("communication_loss"):
        available_offer = 0.0
    violations = sum(len(c["violations"]) for c in checks.values())
    service_complete = all(c["valid"] for c in checks.values())
    total_delta = sum(delta) * dt
    per_asset = {}
    for a in assets:
        k = a["asset_id"]
        per_asset[k] = {"type": a["type"], "service_complete": checks[k]["valid"],
                        "event_mean_reduction_kw": sum(base_actual[k][t] - delivered[k][t] for t in range(begin, end)) / (end - begin),
                        "energy_change_kwh": sum(delivered[k][t] - base_actual[k][t] for t in range(n)) * dt,
                        "unrecovered_kwh": checks[k]["unrecovered_kwh"]}
    return {"type": "FlexDelivery", "schema_version": VERSION,
            "scenario_id": s["scenario_id"], "baseline_id": "reference-v1", "stress": disturbance["stress"],
            "controller": schedule["controller"], "temporal": schedule["temporal"],
            "activation_id": schedule["activation_id"], "baseline_snapshot_sha256": digest(base_actual),
            "requested_reduction_kw": schedule["request"]["requested_reduction_kw"],
            "offered_mean_reduction_kw": sum(capacities.values()), "available_offer_kw": available_offer,
            "event_peak_reduction_kw": peak_reduction,
            "event_peak_reduction_fraction": peak_reduction / peak if peak > protocol["minimum_baseline_kw"] else None,
            "event_mean_reduction_kw": sum(delta[begin:end]) / (end - begin),
            "event_reduction_kwh": sum(delta[begin:end]) * dt,
            "preconditioning_kwh": -sum(delta[:begin]) * dt,
            "rebound_kwh": -sum(delta[end:]) * dt,
            "post_event_peak_kw": max(dp[end:]), "baseline_post_event_peak_kw": max(bp[end:]),
            "total_horizon_energy_change_kwh": -total_delta,
            "shifted_energy_kwh": min(sum(max(0, x) for x in delta), sum(max(0, -x) for x in delta)) * dt,
            "net_reduction_kwh": total_delta,
            "service_preserving_shed_kwh": max(0, total_delta) if service_complete else None,
            "service_complete": service_complete, "baseline_service_complete": all(c["valid"] for c in base_checks.values()),
            "service_violation_count": violations,
            "proposal_rejected_assets": schedule["rejected_asset_ids"],
            "proposal_violation_count": sum(len(v) for v in schedule["proposal_violations"].values()),
            "solver_failures": schedule["solver_failures"], "availability_flags": flags,
            "baseline_flags": base_flags, "predictions": predictions, "per_asset": per_asset,
            "unrecovered_kwh": {k: c["unrecovered_kwh"] for k, c in checks.items()},
            "max_normalized_energy_residual": max(c["max_normalized_residual"] for c in checks.values()),
            "observed_power_kw": dp, "baseline_power_kw": bp,
            "asset_power_kw": delivered, "asset_baseline_power_kw": base_actual,
            "asset_checks": checks, "recovery_horizon_s": (n - end) * s["interval_s"]}
