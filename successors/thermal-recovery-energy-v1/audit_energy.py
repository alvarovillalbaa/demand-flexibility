"""Rebuild backward energy hulls and check full-plant recovery witnesses."""

from bisect import bisect_left
from fractions import Fraction as Q
from itertools import pairwise

from audit_recovery import freeze_stock, literal_hours, replay_full
from run_recovery import load, require


def lower_chain(points):
    chain = []
    for point in sorted(points):
        x, y = point
        if chain and x == chain[-1][0]:
            continue
        while len(chain) > 1:
            (a, u), (b, v) = chain[-2:]
            if (b-a)*(y-u)-(v-u)*(x-a) > 0:
                break
            chain.pop()
        chain.append(point)
    return chain


def value_at(hull, x):
    i = bisect_left(hull, (x,))
    if i < len(hull) and hull[i][0] == x:
        return hull[i][1]
    (a, u), (b, v) = hull[i-1:i+1]
    return ((b-x)*u+(x-a)*v)/(b-a)


def backward_actions(row, device, ceiling, mode):
    left = row.power_floor
    right = min(row.power_ceiling, max(Q(0), (ceiling-device.active)*row.cop))
    if ceiling < device.idle or right < left or (mode == "1" and right == 0):
        return []
    if mode == "0" and left > 0:
        return []
    knots = {Q(0)} if mode == "0" else {left, right}
    if mode != "0" and left < row.heat < right:
        knots.add(row.heat)
    points = []
    for heat in knots:
        difference = heat-row.heat
        change = difference/device.discharge_eff if difference <= 0 else difference*device.charge_eff
        power = device.idle if heat == 0 and mode != "1" else device.active + heat/row.cop
        points.append((-change, power))
    return lower_chain(points)


def backward(rows, device, cap, target, opening, modes):
    next_cost = [(target, Q(0))]
    for hour in reversed(range(len(rows))):
        allowed = backward_actions(rows[hour], device, cap, modes.get(hour))
        hull = lower_chain([((after+change)/device.retention, later+now)
                            for after, later in next_cost for change, now in allowed])
        if not hull:
            return None
        low, high = max(Q(0), hull[0][0]), min(device.capacity, hull[-1][0])
        if low > high:
            return None
        next_cost = [(low, value_at(hull, low))]
        next_cost.extend((s, cost) for s, cost in hull if low < s < high)
        if low < high:
            next_cost.append((high, value_at(hull, high)))
    return value_at(next_cost, opening) if next_cost[0][0] <= opening <= next_cost[-1][0] else None


def check_cover(plan, arm, rows, store, cap, start, target):
    branches, leaves = arm["splits"], arm["leaves"]
    require(len(branches) <= plan["maximum_on_off_splits"] and len(leaves) == len(branches)+1
            and not branches.keys() & leaves.keys(), "complete declared on/off branch count")
    pending = [("", {})]
    seen = set()
    feasible = []
    while pending:
        path, fixed = pending.pop()
        seen.add(path)
        if path in branches:
            hour = branches[path]
            require(type(hour) is int and 0 <= hour < len(rows) and hour not in fixed, "undecided branch hour")
            pending.extend((path+mode, fixed | {hour: mode}) for mode in "01")
            continue
        bound = leaves[path]
        cost = backward(rows, store, cap, target, start, fixed)
        require(cost == (None if bound is None else Q(bound)), "exact independently reconstructed leaf cost")
        if cost is not None:
            feasible.append(cost)
    require(seen == branches.keys() | leaves.keys() and feasible, "exhaustive feasible and infeasible leaves")
    return min(feasible), len(leaves), len(feasible)


def witness_cost(rows, device, limit, start, target, witness):
    stock, heat, power = (list(map(Q, witness[key])) for key in
                          ("store_path_kWh_th", "produced_heat_kW", "electrical_path_kW"))
    require(stock[0] == start and stock[-1] == target and all(0 <= e <= device.capacity for e in stock),
            "exact opening and terminal stock and interior bounds")
    for (before,after), q, p, row in zip(pairwise(stock), heat, power, rows, strict=True):
        diff = q-row.heat
        expect = before*device.retention + (diff*device.charge_eff if diff >= 0 else diff/device.discharge_eff)
        require(after == expect and row.power_floor <= q <= row.power_ceiling
                and p == (device.active + q/row.cop if q else device.idle) and p <= limit,
                "feasible useful heat, inventory and literal on/off power")
    return sum(power)


def audit(plan, refs, prior, study, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    scenarios = {c["scenario_id"]: c for c in plain["cases"]}
    end, stop = (source["protocol"][k] for k in ("event_end_hour", "recovery_end_hour"))
    require(all(study[k] == v for k,v in marker.items())
            and stop-end == study["hours_after_event"] == plan["hours_after_event"]
            and set(study["scenarios"]) == set(scenarios), "complete frozen scenario and deadline roster")
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    total_leaves = feasible_leaves = checked = 0
    worst_power = worst_stock = 0.0
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = study["scenarios"][tag]
        store, hours = literal_hours(case)
        before, base = programs[tag, "treatment"], programs[tag, "baseline"]
        opening, target = freeze_stock(before[end-1]["store_kwh"]), freeze_stock(base[stop-1]["store_kwh"])
        baseline = sum(Q(x["electrical_kw"]) for x in base[end:stop])
        index = prior["comparisons"][tag]["deadlines"][str(stop-end)]["limits"]["absolute_peak"]
        peak = Q(index["minimum_kW"])
        require(Q(row["baseline_recovery_kWh"]) == baseline and Q(row["minimum_peak_kW"]) == peak
                and Q(row["inherited_witness_rebound_kWh"]) == Q(index["signed_recovery_kWh"])
                and set(row["arms"]) == set(plan["peak_factors"]), "exact baseline and inherited minimum peak")
        for factor in plan["peak_factors"]:
            arm = row["arms"][factor]
            cap = peak*Q(factor)
            require(Q(arm["peak_cap_kW"]) == cap, "registered cap")
            lo, cells, usable = check_cover(plan, arm, hours[end:stop], store, cap, opening, target)
            upper = witness_cost(hours[end:stop], store, cap, opening, target, arm["witness"])
            met = upper-lo <= Q(plan["target_energy_width_kWh"])
            require(0 <= lo <= upper and list(map(Q, arm["minimum_electrical_kWh"])) == [lo, upper]
                    and list(map(Q, arm["signed_recovery_kWh"])) == [lo-baseline, upper-baseline]
                    and arm["target_met"] == met
                    and (met or len(arm["splits"]) == plan["maximum_on_off_splits"]), "exact rebound bounds and stop")
            producer = scenarios[tag]
            baseline_program, treatment_program, _ = producer["programs"]
            p, e = replay_full(producer, hours, treatment_program, baseline_program, arm["witness"],
                               end, stop, plain["protocol"]["tolerances"])
            checked += 1
            total_leaves += cells
            feasible_leaves += usable
            worst_power, worst_stock = max(p, worst_power), max(e, worst_stock)
    return {"status": "PASS", "trajectories_verified": checked, "hourly_plant_replay_steps": 48*checked,
            "on_off_leaves_verified": total_leaves, "feasible_relaxation_leaves": feasible_leaves,
            "largest_power_residual_kW": worst_power, "largest_deadline_stock_residual_kWh_th": worst_stock}
