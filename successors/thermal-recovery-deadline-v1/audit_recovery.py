"""Check exact cap certificates and replay each complete thermal trajectory."""

import argparse
from bisect import bisect_left
from decimal import Decimal
from fractions import Fraction as Q
import json

from run_recovery import MODES, admit, bind, encode, load, recorded, require
from recovery import Hour, Store
from thermal_offer import replay


def freeze_stock(value):
    return Q(round(Q(value) * 1000000000), 1000000000)


def lerp(x, a, b, lo, hi):
    return ((b - x) * lo + (x - a) * hi) / (b - a)


def literal_hours(case):
    p, s = case["plant"], case["scenario"]
    idle = Q(p["control_kw"])
    store = Store(1 - Q(p["loss_per_h"]), Q(p["charge_efficiency"]), Q(p["discharge_efficiency"]),
                  Q(p["storage_kwh"]), idle, idle + Q(p["pump_kw"]) + Q(p["fan_kw"]))
    x_axis, y_axis = (list(map(Q, p["heating"][k])) for k in ("source_c", "supply_c"))
    grid = [list(map(Q, row)) for row in p["heating"]["cop"]]
    supply = Q(s["supply_c"])
    j = max(1, bisect_left(y_axis, supply))
    projected = [lerp(supply, y_axis[j - 1], y_axis[j], row[j - 1], row[j]) for row in grid]
    limit = Q(p["storage_power_kw"])
    hours = []
    for row in s["intervals"]:
        outside = Q(row["outdoor_c"])
        i = max(1, bisect_left(x_axis, outside))
        cop = lerp(outside, x_axis[i - 1], x_axis[i], projected[i - 1], projected[i])
        heat = Q(s["conductance_kw_k"]) * (Q(s["target_c"]) - outside) - Q(row["internal_kw"])
        hours.append(Hour(heat, cop, max(heat - limit, 0), heat + limit))
    return store, hours


def delta(heat, demand, eta_c, eta_d):
    d = heat - demand
    return d / eta_d if d < 0 else d * eta_c


def increments(rows, offsets, limit, store):
    low, high = [], []
    for hours, base in zip(rows, offsets, strict=True):
        require(limit + base >= store.idle, "control power available")
        maximum = max(0, min(hours.power_ceiling, (limit + base - store.active) * hours.cop))
        require(maximum >= hours.power_floor, "feasible hourly heat")
        low.append(delta(hours.power_floor, hours.heat, store.charge_eff, store.discharge_eff))
        high.append(delta(maximum, hours.heat, store.charge_eff, store.discharge_eff))
    return low, high


def verify(card, rows, bases, store, opening, target):
    limit = Q(card["minimum_kW"])
    high_lo, high_hi = target, target
    low, high = increments(rows, bases, limit, store)
    for a, b in zip(reversed(low), reversed(high), strict=True):
        high_lo = max(0, (high_lo - b) / store.retention)
        high_hi = min(store.capacity, (high_hi - a) / store.retention)
        require(high_lo <= high_hi, "backward feasible intervals")
    require(high_lo <= opening <= high_hi, "opening reaches deadline under retained cap")
    cert = card["certificate"]
    if cert["kind"] == "nonnegative":
        require(limit == 0, "nonnegative margin bound")
    elif cert["kind"] == "local_power":
        at = cert["hour"]
        h = rows[at]
        needed = (store.active + h.power_floor / h.cop) if h.power_floor else store.idle
        require(limit == needed - bases[at] and limit > 0, "literal local power lower bound")
    else:
        l, r, required = cert["start"], cert["end"], Q(cert["required_kWh_th"])
        require(cert["kind"] == "stock_interval" and 0 <= l < r <= len(rows) and limit > 0
                and required == (target if r == len(rows) else 0), "necessary inventory certificate scope")
        total = (opening if l == 0 else store.capacity) * store.retention ** (r - l)
        total += sum(high[t] * store.retention ** (r - 1 - t) for t in range(l, r))
        has_left_slope = any(store.active < bases[t] + limit <= store.active + rows[t].power_ceiling / rows[t].cop
                             for t in range(l, r))
        require(total == required and has_left_slope, "weighted stock identity excludes every smaller cap")
    states = list(map(Q, card["store_path_kWh_th"]))
    commands = list(map(Q, card["produced_heat_kW"]))
    gross = list(map(Q, card["electrical_path_kW"]))
    require(states[0] == opening and states[-1] == target and all(0 <= e <= store.capacity for e in states),
            "exact attained opening and target")
    for i, (before, after, q, p, h, baseline) in enumerate(zip(
            states[:-1], states[1:], commands, gross, rows, bases, strict=True)):
        increment = after - before * store.retention
        require(increment == delta(q, h.heat, store.charge_eff, store.discharge_eff)
                and low[i] <= increment <= high[i]
                and p == (store.active + q / h.cop if q else store.idle) and p <= baseline + limit,
                "exact hourly energy and power witness")
    return commands, gross


def replay_full(case, rows, treatment, baseline, cards, start, stop, tolerance):
    heat = list(map(Q, cards["produced_heat_kW"]))
    action = list(treatment["actions"][:start])
    scenario = case["scenario"]
    flow_per_heat = Q("4.18") * (Q(str(scenario["supply_c"])) - Q(str(scenario["return_c"])))
    for h, q, old in zip(rows[start:stop], heat, baseline["actions"][start:stop], strict=True):
        gap = q - h.heat
        action.append(old | {"heat_kw": float(q), "backup_kw": 0.0, "charge_kw": float(max(0, gap)),
                             "discharge_kw": float(max(0, -gap)), "flow_kg_s": float(q / flow_per_heat)})
    action.extend(baseline["actions"][stop:])
    result = replay(case["plant"], scenario, action, tolerance)
    require(result["valid"] and result["computed_intervals"] == 48, "full independent thermal service and terminal checks")
    trace = result["trace"]
    power = list(map(Q, cards["electrical_path_kW"]))
    residual = max(abs(t["electrical_kw"] - float(p)) for t, p in zip(trace[start:stop], power, strict=True))
    want = float(Q(cards["store_path_kWh_th"][-1]))
    err = abs(trace[stop - 1]["store_kwh"] - want)
    require(residual <= tolerance["response_absolute"] and err <= tolerance["terminal_kwh"],
            "exact witness agrees with full physical replay at registered tolerances")
    return residual, err


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    args = cli.parse_args()
    plan, refs, freeze = bind()
    marker = admit(freeze, args.freeze_sha256)
    saved = recorded(marker, args.study_sha256)
    require(saved["study"] == marker["study"] and saved["freeze_sha256"] == args.freeze_sha256, "same frozen result")
    source = json.loads(refs["EN-04"].read_bytes(), parse_float=Decimal)
    archive = json.loads(refs["EN-05"].read_bytes(), parse_float=Decimal)
    original = load(refs["EN-04"])
    require(saved["event_end_hour"] == source["protocol"]["event_end_hour"], "same event boundary")
    end = saved["event_end_hour"]
    tol = original["protocol"]["tolerances"]
    raw = {c["scenario_id"]: c for c in original["cases"]}
    programs = {(r["scenario_id"], r["arm_id"]): r for r in archive["programs"]}
    offers = {o["scenario_id"]: o for o in archive["offers"]}
    checked = 0
    worst_power = worst_stock = 0.0
    for case in source["cases"]:
        tag = case["scenario_id"]
        producer = raw[tag]
        base, treatment, _ = producer["programs"]
        store, hours = literal_hours(case)
        baseline = programs[tag, "baseline"]["response"]["trace"]
        earlier = programs[tag, "treatment"]["response"]["trace"]
        opening = freeze_stock(earlier[end - 1]["store_kwh"])
        scenario = saved["comparisons"][tag]
        require(Q(scenario["event_end_store_kWh_th"]) == opening and offers[tag]["admissible"]
                and Q(scenario["event_mean_relief_kW"]) == Q(offers[tag]["event_mean_reduction_kw"]),
                "same admitted event and store")
        for after in plan["deadlines_after_event_hours"]:
            stop = end + after
            card = scenario["deadlines"][str(after)]
            target = freeze_stock(baseline[stop - 1]["store_kwh"])
            require(Q(card["baseline_store_kWh_th"]) == target and card["deadline_utc"] == baseline[stop - 1]["end_utc"]
                    and Q(card["original_treatment_minus_baseline_kWh_th"]) == freeze_stock(earlier[stop - 1]["store_kwh"]) - target,
                    "same deadline targets and original discrepancy")
            base_power = [Q(t["electrical_kw"]) for t in baseline[end:stop]]
            for mode, caps in zip(MODES, (base_power, [Q(0)] * after), strict=True):
                arm = card["limits"][mode]
                _, power = verify(arm, hours[end:stop], caps, store, opening, target)
                require(sum(power) - sum(base_power) == Q(arm["signed_recovery_kWh"]), "exact signed recovery total")
                p, e = replay_full(producer, hours, treatment, base, arm, end, stop, tol)
                worst_power, worst_stock = max(p, worst_power), max(e, worst_stock)
                checked += 1
    require(checked == 144, "all scenario deadlines for both cap definitions")
    print(encode({"status": "PASS", "study_sha256": args.study_sha256, "deadline_caps_certified": checked,
                  "whole_trajectories_replayed": checked, "hourly_physics_steps_checked": checked * 48,
                  "largest_power_residual_kW": worst_power, "largest_deadline_stock_residual_kWh_th": worst_stock}).decode(), end="")


if __name__ == "__main__":
    main()
