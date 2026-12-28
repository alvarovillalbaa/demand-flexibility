"""Verify blind-prefix viability and replay retained commands independently."""

from collections import Counter
from fractions import Fraction as Q
from itertools import product

from audit_gap import delta, eliminate, freeze_stock, interval, inventory_upper, literal_hours, replay_full, tail_commands
from audit_unannounced import contains, reconstruct
from run_two import ARMS, load, require


def literal_rows(context, amounts, i, budget, targets):
    hours, _, store, _, _, _, minimum = context
    r = store.retention
    normal, limited = amounts
    count = len(targets)
    if any(v[budget] is None for v in targets):
        return None
    constraints = {(Q(-1), *([0]*count), Q(0)), (Q(1), *([0]*count), store.capacity)}
    for k in range(count):
        for sign, value in ((-1, -minimum[i+k]), (1, normal[i+k])):
            constraints.add((0, *(sign if j == k else 0 for j in range(count)), value))
    for n, rows in enumerate(targets, 1):
        base = [r**(n-1-j) if j < n else 0 for j in range(count)]
        low, high = rows[budget]
        constraints.add((r**n, *base, high))
        for tape in product((False, True), repeat=n):
            used = sum(tape)
            if used > budget:
                continue
            lower, upper = rows[budget-used]
            require(lower <= low <= high <= upper, "clip outcomes access a nested continuation band")
            for saturated in product(*((False, True) if flag else (False,) for flag in tape)):
                shift = sum(base[j]*limited[i+j] for j, fixed in enumerate(saturated) if fixed)
                a = [0 if j < n and saturated[j] else -base[j] for j in range(count)]
                constraints.add((-r**n, *a, shift-lower))
    return constraints


def compact(planes):
    bounds = {}
    for *a, b in planes:
        scale = next((abs(v) for v in a if v), Q(1))
        key = tuple(Q(v)/scale for v in a)
        if key not in bounds or b/scale < bounds[key]:
            bounds[key] = b/scale
    return {(*a, b) for a, b in bounds.items()}


def reconstruct_two(context, cap, budget, arm):
    hours, _, store, _, _, upper, _ = context
    single, transport = reconstruct(context, cap, budget)
    normal, limited, lower = transport
    fresh = [[(lo, upper[t]) for lo in row] for t, row in enumerate(lower)]
    two = list(fresh)
    for i in reversed(range(len(hours))):
        continuations = [two[i+1]]
        if i+2 <= len(hours):
            continuations.append((single if arm == "any_two" else fresh)[i+2])
        if i+3 <= len(hours):
            continuations.append(fresh[i+3])
        row = []
        for k in range(budget+1):
            planes = literal_rows(context, (normal, limited), i, k, continuations)
            if planes is None:
                row.append(None)
                continue
            for column in range(1, len(continuations)+1):
                planes = compact(eliminate(planes, column))
            row.append(interval(planes, store.capacity))
        two[i] = row
    return two, single, fresh, (normal, limited)


def literal_witness(context, tables, budget, arm, saved):
    hours, _, store, start, target, upper, _ = context
    two, one, fresh, amounts = tables
    _, limited = amounts
    r = store.retention
    stock = list(map(Q, saved["path"]["store_path_kWh_th"]))
    requests = list(map(Q, saved["requested_increment_kWh_th"]))
    missing, locked = set(saved["missing"]), set(saved["locked_hours"])
    require(len(stock) == len(hours)+1 and len(requests) == len(hours) and stock[0] == start
            and target <= stock[-1] <= upper[-1], "complete witness and terminal service")
    require(len(missing) <= 2 and all(0 < t < len(hours) for t in missing) and len(locked) <= budget
            and (arm != "single_burst" or len(missing) < 2 or max(missing)-min(missing) == 1), "admissible tape")
    number = 0
    i, m = 0, 2
    for plan in saved["plans"]:
        require(plan["hour"] == i and plan["remaining_locks"] == budget and plan["remaining_losses"] == m,
                "current information budget is correct")
        u = tuple(map(Q, plan["commands"]))
        current = (fresh, one, two)[m]
        targets = [current[i+1]]
        if m and i+2 <= len(hours):
            targets.append((one if arm == "any_two" and m == 2 else fresh)[i+2])
        if m == 2 and i+3 <= len(hours):
            targets.append(fresh[i+3])
        require(len(u) == len(targets) and contains(current[i][budget], stock[i]), "admissible known opening stock")
        planes = literal_rows(context, amounts, i, budget, targets)
        require(all(sum(a*x for a, x in zip(row[:-1], (stock[i], *u), strict=True)) <= row[-1] for row in planes),
                "blind commands are feasible for every possible resumption")
        n = 1
        while i+n in missing:
            n += 1
        require(n <= len(u) and list(u[:n]) == requests[i:i+n], "same reserved commands through the hidden block")
        for j, choice in enumerate(u[:n]):
            hour = i+j
            actual = min(choice, limited[hour]) if hour in locked else choice
            require(stock[hour+1] == r*stock[hour]+actual and 0 <= stock[hour+1] <= store.capacity,
                    "literal actual clipped stock")
        explanations = []
        for bits in product((False, True), repeat=n):
            if sum(bits) <= budget:
                x = r**n*stock[i]
                for j, restrict in enumerate(bits):
                    x += r**(n-j-1)*(min(u[j], limited[i+j]) if restrict else u[j])
                if x == stock[i+n]:
                    explanations.append(sum(bits))
        require(explanations, "restored stock consistent with at least one hidden path")
        budget -= min(explanations)
        m = (m-(n-1) if arm == "any_two" else 0) if n > 1 else m
        i += n
        number += 1
    require(i == len(hours), "complete blind and fresh chronology")
    return number


def audit(plan, refs, earlier, local, previous, result, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    original = {case["scenario_id"]: case for case in plain["cases"]}
    end, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    require(all(result[k] == v for k, v in marker.items()) and result["scenarios"].keys() == original.keys()
            and (end, stop) == (result["event_end_hour"], result["recovery_end_hour"]), "complete pinned cohorts")
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    stats = Counter()
    errors = [0.0, 0.0]
    for case in source["cases"]:
        name = case["scenario_id"]
        store, full = literal_hours(case)
        hours = full[end:stop]
        base, treated = (programs[name, arm] for arm in ("baseline", "treatment"))
        start = freeze_stock(treated[end-1]["store_kwh"])
        baseline = [Q(row["electrical_kw"]) for row in base[end:stop]]
        old = earlier["scenarios"][name]
        target, terminal_hi = map(Q, old["accepted_terminal_band_kWh_th"])
        top = inventory_upper(hours, store, terminal_hi)
        minimum = [delta(h.power_floor, h.heat, store.charge_eff, store.discharge_eff) for h in hours]
        context = hours, baseline, store, start, target, top, minimum
        current = result["scenarios"][name]
        require(set(current) == {"full_plant", *plan["headroom_kW"]}, "same four recovery caps")
        before = previous["scenarios"][name]
        base_program, treatment, _ = original[name]["programs"]
        for label, probe in current.items():
            if label == "full_plant":
                cap = Q(old["plant_peak_kW"])
                bound = max(r["allowed_locked_hours"] for r in before["cases"] if r.get("minimum_unannounced_cap_kW") is not None)
            else:
                cap = Q(before["cases"][0]["fresh_minimum_kW"])+Q(label)
                bound = before["guaranteed_restricted_hours_by_headroom_kW"][label]
            require(cap == Q(probe["cap_kW"]) and bound == probe["single_loss_maximum_locked_hours"]
                    and set(probe["arms"]) == set(ARMS), "matching one-loss filter and admitted arms")
            for arm, card in probe["arms"].items():
                tables = reconstruct_two(context, cap, bound, arm)
                choices = [k for k, b in enumerate(tables[0][0]) if contains(b, start)]
                accepted = max(choices, default=None)
                expected = [tuple(map(Q,b)) if b is not None else None for b in card["opening_bands_kWh_th"]]
                require(expected == tables[0][0] and accepted == card["maximum_locked_hours"],
                        "independent exact opening bands and maximum restriction guarantee")
                stats["opening_bands"] += len(expected)
                stats["cap_arm_decisions"] += 1
                tapes = []
                if label != "full_plant" and accepted is not None:
                    dropouts = [(), (1,), (1, 2), (12, 13), (22, 23)]
                    if arm == "any_two":
                        dropouts.extend(((1, 23), (8, 17)))
                    tapes = [(d, tuple(range(len(hours)-accepted, len(hours)))) for d in dropouts]
                require(tapes == [(tuple(w["missing"]), tuple(w["locked_hours"])) for w in card["witnesses"]],
                        "complete registered replay roles")
                for case_witness in card["witnesses"]:
                    stats["reserved_blocks_checked"] += literal_witness(context, tables, accepted, arm, case_witness)
                    closing = Q(case_witness["path"]["store_path_kWh_th"][-1])
                    late, final = tail_commands(case, full, store, base_program["actions"], stop, closing)
                    require(final == Q(case["scenario"]["terminal_store_kwh"]), "late continuation restores original closing")
                    continued = base_program | {"actions": base_program["actions"][:stop] + late}
                    p, s = replay_full(original[name], full, treatment, continued, case_witness["path"], end, stop,
                                       plain["protocol"]["tolerances"])
                    errors = [max(p, errors[0]), max(s, errors[1])]
                    stats["full_plant_trajectories_checked"] += 1
            fast, broad = (probe["arms"][arm]["maximum_locked_hours"] for arm in ARMS)
            require(broad is None or fast is not None and broad <= fast <= bound,
                    "separated losses cannot enlarge the guaranteed restriction budget")
    require(stats["cap_arm_decisions"] == 24, "all new headroom and plant-limit roles")
    return {"status": "PASS", "counts": dict(stats), "maximum_power_error_kW": errors[0],
            "maximum_stock_error_kWh_th": errors[1]}
