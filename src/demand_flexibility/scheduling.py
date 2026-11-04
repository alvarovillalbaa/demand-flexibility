"""Finite-state constrained scheduling, with a separate trajectory acceptance gate."""
from .assets import (VERSION, actions, digest, initial, power, reference,
                     target, timestamp, transition, utc)
from .aggregation import compose
from .verification import trajectory


def objective(values, s):
    begin, end = s["event"]
    dt = s["interval_s"] / 3600
    return sum((5 if begin <= t < end else 0.02) * p * p + 0.01 * dt * p
               for t, p in enumerate(values))


def optimize_asset(a, s, other, locked, issue, temporal):
    n = s["steps"]
    begin, end = s["event"]
    dt = s["interval_s"] / 3600
    def cost(t, u):
        p = power(a, u, s)
        return (5 if begin <= t < end else 0.02) * (other[t] + p) ** 2 + 0.01 * dt * p
    def candidates(t):
        if t < issue:
            return (round(locked[t] * dt * a["efficiency"] / a["quantum_kwh"]),)
        return actions(a, t)
    if not temporal:
        return [power(a, min(candidates(t), key=lambda u: cost(t, u)), s) for t in range(n)]
    states, parents = {initial(a): 0.0}, []
    for t in range(n):
        nxt, back = {}, {}
        for state, score in states.items():
            for u in candidates(t):
                ns = transition(a, s, t, state, u)
                if ns is None:
                    continue
                value = score + cost(t, u)
                if ns not in nxt or value < nxt[ns] - 1e-10:
                    nxt[ns], back[ns] = value, (state, u)
        states = nxt
        parents.append(back)
    state = target(a)
    if state not in states:
        raise ValueError("no feasible trajectory for asset")
    result = []
    for t in reversed(range(n)):
        state, u = parents[t][state]
        result.append(power(a, u, s))
    return result[::-1]


def request_for(s, baseline_peak_kw):
    begin, end = s["event"]
    return {"type": "FlexRequest", "schema_version": VERSION, "request_id": s["scenario_id"],
            "start_utc": timestamp(s, begin), "end_utc": timestamp(s, end),
            "interval_s": s["interval_s"], "requested_reduction_kw": baseline_peak_kw * 0.1,
            "notice_time_utc": timestamp(s, max(0, begin - 4)),
            "recovery_horizon_s": (s["steps"] - end) * s["interval_s"],
            "baseline_id": "reference-v1", "service_priorities": "all_obligations_hard"}


def validate_request(request, s):
    from .assets import number
    number(request["requested_reduction_kw"], "requested reduction")
    if (request["type"] != "FlexRequest" or request["schema_version"] != VERSION or
            request["baseline_id"] != "reference-v1" or request["interval_s"] != s["interval_s"] or
            request["service_priorities"] != "all_obligations_hard" or
            request["start_utc"] != timestamp(s, s["event"][0]) or
            request["end_utc"] != timestamp(s, s["event"][1]) or
            request["recovery_horizon_s"] != (s["steps"] - s["event"][1]) * s["interval_s"]):
        raise ValueError("request baseline, event or recovery mismatch")
    offset = (utc(request["notice_time_utc"]) - utc(s["start_utc"])).total_seconds() / s["interval_s"]
    if offset != int(offset) or not 0 <= offset <= s["event"][0]:
        raise ValueError("notice time outside supported horizon")
    return int(offset)


def schedule(request, envelope, *, controller="constrained", temporal=True):
    if controller not in ("reference", "rule", "constrained"):
        raise ValueError("unsupported controller")
    checked = compose(envelope["envelopes"], envelope["uncertainty"])
    if checked != envelope:
        raise ValueError("portfolio snapshot changed")
    s = envelope["envelopes"][0]["scenario"]
    issue = validate_request(request, s)
    assets = [e["asset"] for e in envelope["envelopes"]]
    baseline = {a["asset_id"]: reference(a, s) for a in assets}
    proposed = {k: list(v) for k, v in baseline.items()}
    failures = []
    if controller == "rule":
        for a in assets:
            k = a["asset_id"]
            for t in range(max(issue, s["event"][0]), s["event"][1]):
                proposed[k][t] = 0.0
    elif controller == "constrained":
        for _ in range(4):
            for a in assets:
                k = a["asset_id"]
                other = [s["uncontrolled_kw"][t] + sum(v[t] for key, v in proposed.items() if key != k)
                         for t in range(s["steps"])]
                try:
                    proposed[k] = optimize_asset(a, s, other, baseline[k], issue, temporal)
                except ValueError as exc:
                    failures.append({"asset_id": k, "reason": str(exc)})
                    proposed[k] = baseline[k]
    # The transparent rule is intentionally a causal activation policy. Its local
    # safety guard is applied during execution; the planned trace is guarded too.
    if controller == "rule":
        from .counterfactuals import execute
        proposed, _ = execute(assets, proposed, s, {"stress": "nominal"},
                              local_guard=True, activation_rule=True)
    validations = {a["asset_id"]: trajectory(a, proposed[a["asset_id"]], s) for a in assets}
    rejected = [k for k, v in validations.items() if not v["valid"]]
    accepted = {k: baseline[k] if k in rejected else v for k, v in proposed.items()}
    accepted_checks = {a["asset_id"]: trajectory(a, accepted[a["asset_id"]], s)["valid"] for a in assets}
    if not all(accepted_checks.values()):
        raise ValueError("neither proposal nor fallback is feasible")
    return {"type": "FlexSchedule", "schema_version": VERSION, "request": request,
            "portfolio": envelope, "controller": controller, "temporal": temporal,
            "activation_id": digest({"request": request, "snapshot": envelope["snapshot_sha256"],
                                     "controller": controller, "temporal": temporal}),
            "baseline_power_kw": baseline, "proposed_power_kw": proposed,
            "power_kw": accepted, "rejected_asset_ids": rejected,
            "proposal_violations": {k: v["violations"] for k, v in validations.items()},
            "remaining_obligation": {a["asset_id"]: target(a) * a["quantum_kwh"] for a in assets},
            "fallback_policy": "local_reference_on_snapshot_change", "solver_failures": failures}
