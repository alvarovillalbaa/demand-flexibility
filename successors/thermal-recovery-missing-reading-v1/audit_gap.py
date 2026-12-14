"""Verify missing-reading admission via independent half-space elimination."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise, product
import sys

from run_gap import HERE, load, require

sys.path.insert(0, str(HERE.with_name("thermal-recovery-headroom-v1.2")))
from verify_tail import tail_commands
from audit_headroom import available, cut_slack, delta, freeze_stock, inventory_upper, literal_hours, replay_full
from audit_reserve import weighted_bands


def eliminate(inequalities, index):
    keep, above, below = set(), [], []
    for row in inequalities:
        if row[index] > 0:
            above.append(row)
        elif row[index] < 0:
            below.append(row)
        else:
            keep.add(row)
    for a, b in product(above, below):
        combined = tuple(u/Q(a[index])-v/Q(b[index]) for u, v in zip(a, b, strict=True))
        keep.add(combined)
    return keep


def interval(rows, capacity):
    lo, hi = Q(0), capacity
    for x, *rest, bound in rows:
        require(not any(rest), "control coefficients eliminated")
        if x > 0:
            hi = min(hi, bound/Q(x))
        elif x < 0:
            lo = max(lo, bound/Q(x))
        elif bound < 0:
            return None
    return (lo, hi) if lo <= hi else None


def block_interval(r, capacity, physical, normal, limited, floors, ceil, k):
    # Each inequality is w*x + a*u + b*v <= z, with both commands explicit.
    m, n = physical
    p, q = normal
    c, d = limited
    rows = {(0, -1, 0, -m), (0, 0, -1, -n), (0, 1, 0, p), (0, 0, 1, q),
            (-r, -1, 0, 0), (r, 1, 0, capacity), (r*r, r, 1, ceil)}
    for first, last in product((False, True), repeat=2):
        if first + last > k:
            continue
        # Expand each clipped lower bound over its linear pieces.
        for a_uses_limit, b_uses_limit in product((False, first), (False, last)):
            constant = r*c*a_uses_limit+d*b_uses_limit
            rows.add((-r*r, 0 if a_uses_limit else -r, 0 if b_uses_limit else -1,
                      constant-floors[k-first-last]))
    if k:
        rows.add((-r, 0, 0, c))
    return interval(eliminate(eliminate(rows, 1), 2), capacity)


def previous_intervals(next_bands, r, capacity, minimum, normal, limited):
    result = []
    for k, wanted in enumerate(next_bands):
        if wanted is None:
            result.append(None)
            continue
        lo, hi = wanted
        planes = {(0, -1, -minimum), (0, 1, normal), (-r, -1, -lo), (r, 1, hi)}
        if k:
            alternative = next_bands[k-1]
            require(alternative is not None, "larger lock count cannot enlarge a stock band")
            l, h = alternative
            require(l <= lo <= hi <= h, "nested restrictions at restored feedback")
            planes |= {(-r, -1, -l), (-r, 0, limited-l)}
        result.append(interval(eliminate(planes, 1), capacity))
    return result


def at_cap(context, cap, k):
    rows, base, store, start, target, upper, minimum = context
    r = store.retention
    normal = [available(h, store, cap) for h in rows]
    limited = [available(h, store, min(cap, b)) for h, b in zip(rows, base, strict=True)]
    fresh = weighted_bands(normal, limited, r, target, k)
    require(fresh[0][k] <= start and all(floor[k] <= ceiling for floor, ceiling in zip(fresh, upper, strict=True)),
            "at least fresh-stock feasibility at every probed cap")
    return normal, limited, fresh


def admit_hours(context, cap, k):
    rows, _, store, start, _, upper, minimum = context
    r, capacity = store.retention, store.capacity
    normal, limited, fresh = at_cap(context, cap, k)
    result = {}
    for i in range(len(rows)-1):
        block = [block_interval(r, capacity, minimum[i:i+2], normal[i:i+2], limited[i:i+2],
                                fresh[i+2], upper[i+2], rem) for rem in range(k+1)]
        bands = [block]
        for j in reversed(range(i)):
            bands.append(previous_intervals(bands[-1], r, capacity, minimum[j], normal[j], limited[j]))
        initial = bands[-1][k]
        if initial is not None and initial[0] <= start <= initial[1]:
            result[i+1] = bands[::-1]
    return result, (normal, limited, fresh)


def verify_witness(context, transport, admitted, cap, k, row):
    hours, baseline, store, opening, target, upper, minimum = context
    normal, limited, fresh = transport
    r = store.retention
    gap = row["missing_hour"]
    locks = set(row["lock_hours"])
    path = row["path"]
    stock, heat, power = (list(map(Q, path[key])) for key in ("store_path_kWh_th", "produced_heat_kW", "electrical_path_kW"))
    requested = list(map(Q, row["requested_increment_kWh_th"]))
    remain = row["remaining_budget"]
    require(stock[0] == opening and remain[0] == k and len(remain) == len(stock) == len(hours)+1
            and remain[gap] is None and target <= stock[-1] <= upper[-1], "resumed exact stock and terminal service")
    for i, (h, (before, after), a, q, p) in enumerate(zip(hours, pairwise(stock), requested, heat, power, strict=True)):
        limit = min(cap, baseline[i]) if i in locks else cap
        applied = min(a, limited[i]) if i in locks else a
        require(minimum[i] <= a <= normal[i] and 0 <= after <= store.capacity and after == r*before+applied
                and applied == delta(q, h.heat, store.charge_eff, store.discharge_eff)
                and h.power_floor <= q <= h.power_ceiling
                and p == (store.active + q/h.cop if q else store.idle) <= limit,
                "literal recovery heat, stock and electrical clipping")
        if i == gap-1:
            count = remain[i]
            require(admitted[gap][i][count][0] <= before <= admitted[gap][i][count][1],
                    "gap opening lies in the eliminated stock interval")
            explanations = []
            b = requested[i+1]
            for first, last in product((0, 1), repeat=2):
                if first+last > count:
                    continue
                hidden = r*before+(min(a, limited[i]) if first else a)
                restored = r*hidden+(min(b, limited[i+1]) if last else b)
                require(0 <= hidden <= store.capacity and fresh[i+2][count-first-last] <= restored <= upper[i+2],
                        "same pair of commands clears every hidden branch")
                if restored == stock[i+2]:
                    explanations.append(first+last)
            require(explanations and remain[i+2] == count-min(explanations), "only compatible restrictions debited")
        elif i != gap:
            require(remain[i+1] == remain[i]-(applied<a), "exact observed update outside the gap")


def audit(plan, refs, earlier, local, result, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    original = {c["scenario_id"]: c for c in plain["cases"]}
    end, stop = (local[k] for k in ("event_end_hour", "recovery_end_hour"))
    require(result["scenarios"].keys() == original.keys() and all(result[k] == v for k, v in marker.items())
            and (result["event_end_hour"], result["recovery_end_hour"]) == (end, stop), "pinned roster and deadlines")
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    counts = Counter()
    errors = [0.0, 0.0]
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, full = literal_hours(case)
        hours = full[end:stop]
        base, treated = (programs[tag, arm] for arm in ("baseline", "treatment"))
        start = freeze_stock(treated[end-1]["store_kwh"])
        baseline = [Q(row["electrical_kw"]) for row in base[end:stop]]
        old = earlier["scenarios"][tag]
        target, top = map(Q, old["accepted_terminal_band_kWh_th"])
        upper = inventory_upper(hours, store, top)
        minimum = [delta(h.power_floor, h.heat, store.charge_eff, store.discharge_eff) for h in hours]
        context = hours, baseline, store, start, target, upper, minimum
        all_hours = set(range(1, len(hours)))
        processor = original[tag]
        base_program, treatment, _ = processor["programs"]
        day_end = Q(case["scenario"]["terminal_store_kwh"])
        for row, prior, ancestor in zip(result["scenarios"][tag]["cases"], local["scenarios"][tag]["cases"], old["cases"], strict=True):
            budget, peak = row["allowed_locked_hours"], row["fresh_minimum_kW"]
            require((budget, peak) == (prior["allowed_locked_hours"], prior["minimum_peak_kW"])
                    == (ancestor["allowed_locked_hours"], ancestor["minimum_peak_kW"]), "same case and inherited cap")
            if peak is None:
                require(row["status"] == "excluded_with_fresh_stock" and cut_slack(hours, baseline, store, Q(old["plant_peak_kW"]),
                        start, upper, target, ancestor["certificate"], budget) < 0, "fresh-stock obstruction reused")
                counts["inherited_full_plant_exclusions"] += 1
                continue
            initial, transport = admit_hours(context, Q(peak), budget)
            require(sorted(initial) == row["admitted_missing_hours_at_fresh_cap"], "every tested missing hour checked independently")
            counts["placements_at_fresh_limits"] += len(all_hours)
            counts["admitted_placements_at_fresh_limits"] += len(initial)
            bracket = row["minimum_for_all_missing_hours_kW"]
            if bracket is None:
                high, _ = admit_hours(context, Q(old["plant_peak_kW"]), budget)
                require(row["status"] == "excluded_at_full_plant" and not row["witnesses"]
                        and sorted(all_hours - high.keys()) == row["excluded_missing_hours_at_full_plant"]
                        and high.keys() != all_hours, "certificate excludes some blackout time even at full plant")
                counts["new_full_plant_exclusions"] += 1
                continue
            lo, hi = map(Q, bracket)
            require(row["excluded_missing_hours_at_full_plant"] is None
                    and Q(peak) <= lo <= hi <= Q(old["plant_peak_kW"])
                    and hi-lo <= Q(plan["cap_enclosure_width_kW"]), "registered exact or bracketed threshold")
            if lo == hi:
                require(row["status"] == "same_exact_minimum" and lo == Q(peak) and initial.keys() == all_hours,
                        "full blackout roster fits at the exact inherited lower bound")
                admitted = initial
                counts["same_exact_minima"] += 1
            else:
                excluded, _ = admit_hours(context, lo, budget)
                admitted, transport = admit_hours(context, hi, budget)
                require(row["status"] == "increased" and excluded.keys() != all_hours and admitted.keys() == all_hours,
                        "independent lower and upper threshold endpoints")
                counts["increased_minima"] += 1
            expected = []
            if budget in plan["witness_budgets"]:
                for gap in plan["witness_missing_hours"]:
                    candidates = {(), (gap-1,), (gap,), (gap-1, gap), tuple(range(len(hours)-budget, len(hours)))}
                    expected.extend((gap, tape) for tape in sorted(candidates) if len(tape) <= budget)
            require(expected == [(w["missing_hour"], tuple(w["lock_hours"])) for w in row["witnesses"]],
                    "all registered blackout and restriction witnesses")
            for witness in row["witnesses"]:
                verify_witness(context, transport, admitted, hi, budget, witness)
                closing = Q(witness["path"]["store_path_kWh_th"][-1])
                late, final = tail_commands(case, full, store, base_program["actions"], stop, closing)
                require(final == day_end, "late continuation restores original final stock")
                continued = base_program | {"actions": base_program["actions"][:stop] + late}
                p, s = replay_full(processor, full, treatment, continued, witness["path"], end, stop,
                                   plain["protocol"]["tolerances"])
                errors = [max(p, errors[0]), max(s, errors[1])]
                counts["full_plant_trajectories_checked"] += 1
    require(counts["placements_at_fresh_limits"] == 72*23 and counts["inherited_full_plant_exclusions"] == 3,
            "complete 75-case study")
    return {"status": "PASS", **counts, "max_replay_power_error_kW": errors[0], "max_replay_stock_error_kWh_th": errors[1]}
