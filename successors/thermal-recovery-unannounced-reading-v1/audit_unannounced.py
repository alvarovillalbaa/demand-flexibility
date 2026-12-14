"""Verify unannounced-outage minima via independent inequality elimination."""

from collections import Counter
from fractions import Fraction as Q
from itertools import product

from run_unannounced import load, require
from audit_gap import at_cap, cut_slack, delta, eliminate, freeze_stock, interval
from audit_gap import inventory_upper, literal_hours, replay_full, tail_commands, verify_witness


def planes(context, transport, i, budget, following):
    _, _, store, _, _, top, minimum = context
    normal, limited, fresh = transport
    r = store.retention
    lower, upper = following[budget]
    allowed = {(0, -1, 0, -minimum[i]), (0, 0, -1, -minimum[i+1]),
               (0, 1, 0, normal[i]), (0, 0, 1, normal[i+1]),
               (-r, -1, 0, -lower), (r, 1, 0, upper), (r*r, r, 1, top[i+2])}
    if budget:
        lock_lower, lock_upper = following[budget-1]
        require(lock_lower <= lower <= upper <= lock_upper, "viability nested in remaining restrictions")
        allowed.add((-r, 0, 0, limited[i]-lock_lower))
    for first, last in product((False, True), repeat=2):
        used = first+last
        if used > budget:
            continue
        for use_a_limit, use_b_limit in product((False, first), (False, last)):
            const = r*limited[i]*use_a_limit + limited[i+1]*use_b_limit
            a, b = 0 if use_a_limit else -r, 0 if use_b_limit else -1
            allowed.add((-r*r, a, b, const-fresh[i+2][budget-used]))
    return allowed


def reconstruct(context, cap, budget):
    hours, _, store, _, _, top, _ = context
    transport = at_cap(context, cap, budget)
    _, _, fresh = transport
    pending = [[(lo, top[i]) for lo in row] for i, row in enumerate(fresh)]
    for i in reversed(range(len(hours)-1)):
        following = pending[i+1]
        pending[i] = [interval(eliminate(eliminate(planes(context, transport, i, k, following), 2), 1),
                               store.capacity) if following[k] is not None else None
                      for k in range(budget+1)]
    return pending, transport


def contains(band, stock):
    return band is not None and band[0] <= stock <= band[1]


def verify_policy(context, transport, pending, budget, witness):
    hours, _, store, opening, target, top, minimum = context
    normal, limited, fresh = transport
    gap = witness["missing_hour"]
    locks = set(witness["lock_hours"])
    stock = list(map(Q, witness["path"]["store_path_kWh_th"]))
    requests = list(map(Q, witness["requested_increment_kWh_th"]))
    reserve = witness["reserve_increment_kWh_th"]
    rem = witness["remaining_budget"]
    r = store.retention
    require(len(stock) == len(rem) == len(hours)+1 and len(requests) == len(reserve) == len(hours)
            and stock[0] == opening and rem[0] == budget and target <= stock[-1] <= top[-1],
            "opening, terminal service and complete recovery roster")
    checked = 0
    for i, a in enumerate(requests):
        b = reserve[i]
        actual = min(a, limited[i]) if i in locks else a
        require(minimum[i] <= a <= normal[i] and stock[i+1] == r*stock[i]+actual
                and 0 <= stock[i+1] <= store.capacity, "literal clipped action and physical stock")
        if gap is None or i < gap:
            if i < len(hours)-1:
                require(b is not None and contains(pending[i][rem[i]], stock[i]), "pre-outage viability")
                b = Q(b)
                require(all(s*stock[i]+u*a+v*b <= bound
                            for s, u, v, bound in planes(context, transport, i, rem[i], pending[i+1])),
                        "same command satisfies both observation branches before disclosure")
                checked += 1
            else:
                require(b is None, "no dropout at terminal observation")
        else:
            require(b is None, "restored stock removes outage contingency")
        if gap is not None and i == gap-1:
            require(b == requests[i+1] and rem[i+1] is None, "execute the previously chosen blind command")
        elif gap is None or i != gap:
            require(rem[i+1] == rem[i]-(actual<a), "fresh stock conservatively updates restrictions")
            bounds = pending[i+1][rem[i+1]] if gap is None or i < gap else (fresh[i+1][rem[i+1]], top[i+1])
            require(contains(bounds, stock[i+1]), "observed stock remains viable")
    return checked


def audit(plan, refs, earlier, local, prior, result, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    original = {case["scenario_id"]: case for case in plain["cases"]}
    end, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    require(all(result[k] == v for k, v in marker.items()) and result["scenarios"].keys() == original.keys()
            and (end, stop) == (result["event_end_hour"], result["recovery_end_hour"]), "complete pinned cohorts")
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
        target, terminal_hi = map(Q, old["accepted_terminal_band_kWh_th"])
        top = inventory_upper(hours, store, terminal_hi)
        minimum = [delta(h.power_floor, h.heat, store.charge_eff, store.discharge_eff) for h in hours]
        context = hours, baseline, store, start, target, top, minimum
        plant = Q(old["plant_peak_kW"])
        processor = original[tag]
        base_program, treatment, _ = processor["programs"]
        accepted = result["scenarios"][tag]
        old_cases = prior["scenarios"][tag]["cases"]
        for row, announced, ancestor in zip(accepted["cases"], old_cases, old["cases"], strict=True):
            budget, peak = row["allowed_locked_hours"], row["fresh_minimum_kW"]
            require((budget, peak) == (announced["allowed_locked_hours"], announced["fresh_minimum_kW"])
                    == (ancestor["allowed_locked_hours"], ancestor["minimum_peak_kW"]), "same case and fresh cap")
            old_bracket = announced.get("minimum_for_all_missing_hours_kW")
            require(row["announced_minimum_kW"] == old_bracket, "same verified announced threshold")
            if peak is None:
                require(row["status"] == "excluded_with_fresh_stock" and cut_slack(
                    hours, baseline, store, plant, start, top, target, ancestor["certificate"], budget) < 0,
                    "fresh-stock obstruction reused")
                counts["inherited_fresh_exclusions"] += 1
                continue
            if old_bracket is None:
                require(row["status"] == "excluded_with_announcement"
                        and announced["excluded_missing_hours_at_full_plant"], "known dropout already impossible")
                counts["inherited_announced_exclusions"] += 1
                continue
            announced_lo, announced_hi = map(Q, old_bracket)
            prior_pending, _ = reconstruct(context, announced_hi, budget)
            fits_old = contains(prior_pending[0][budget], start)
            bracket = row["minimum_unannounced_cap_kW"]
            if bracket is None:
                pending, _ = reconstruct(context, plant, budget)
                require(not fits_old and not contains(pending[0][budget], start)
                        and row["status"] == "excluded_at_full_plant" and not row["witnesses"],
                        "independent full-plant exclusion without warning")
                counts["new_full_plant_exclusions"] += 1
            else:
                lo, hi = map(Q, bracket)
                require(announced_lo <= lo <= hi <= plant and hi-lo <= Q(plan["cap_enclosure_width_kW"]),
                        "narrow valid cap enclosure")
                pending, transport = reconstruct(context, hi, budget)
                require(contains(pending[0][budget], start), "independent sufficient endpoint")
                if fits_old:
                    require(row["status"] == "within_announced_bracket" and (lo, hi) == (announced_lo, announced_hi),
                            "no extra cap resolved within the announced enclosure")
                else:
                    low, _ = reconstruct(context, lo, budget)
                    require(row["status"] == "increased" and announced_hi <= lo < hi
                            and not contains(low[0][budget], start), "excluded lower endpoint and strict increase")
                expected = []
                if budget in plan["witness_budgets"]:
                    for gap in (None, *plan["witness_missing_hours"]):
                        tapes = {(), tuple(range(len(hours)-budget, len(hours)))}
                        if gap:
                            tapes |= {(gap-1,), (gap,), (gap-1, gap)}
                        expected.extend((gap, tape) for tape in sorted(tapes) if len(tape) <= budget)
                require(expected == [(w["missing_hour"], tuple(w["lock_hours"])) for w in row["witnesses"]],
                        "registered witnesses including no dropout")
                for witness in row["witnesses"]:
                    counts["shared_commands_checked"] += verify_policy(context, transport, pending, budget, witness)
                    gap = witness["missing_hour"]
                    if gap is not None:
                        verify_witness(context, transport, {gap: pending}, hi, budget, witness)
                    closing = Q(witness["path"]["store_path_kWh_th"][-1])
                    late, final = tail_commands(case, full, store, base_program["actions"], stop, closing)
                    require(final == Q(case["scenario"]["terminal_store_kwh"]), "late continuation restores original closing")
                    continued = base_program | {"actions": base_program["actions"][:stop] + late}
                    p, s = replay_full(processor, full, treatment, continued, witness["path"], end, stop,
                                       plain["protocol"]["tolerances"])
                    errors = [max(p, errors[0]), max(s, errors[1])]
                    counts["full_plant_trajectories_checked"] += 1
                counts[row["status"]] += 1
            opening = row["opening_band_at_upper_kWh_th"]
            require(pending[0][budget] == (tuple(map(Q, opening)) if opening is not None else None),
                    "exact opening viability interval")
            counts["cases_compared_to_announcement"] += 1
        baseline_cap = Q(old_cases[0]["fresh_minimum_kW"])
        require(set(accepted["guaranteed_restricted_hours_by_headroom_kW"]) == set(plan["headroom_kW"]),
                "complete registered headroom grid")
        for margin, value in accepted["guaranteed_restricted_hours_by_headroom_kW"].items():
            cap = baseline_cap + Q(margin)
            admitted = []
            for record in old_cases:
                k, peak = record["allowed_locked_hours"], record["fresh_minimum_kW"]
                if peak is not None and Q(peak) <= cap:
                    bands, _ = reconstruct(context, cap, k)
                    if contains(bands[0][k], start):
                        admitted.append(k)
            require(max(admitted, default=None) == value, "exact headroom restriction guarantee")
            counts["headroom_decisions"] += 1
    require(counts["inherited_fresh_exclusions"] + counts["inherited_announced_exclusions"]
            + counts["cases_compared_to_announcement"] == 75 and counts["headroom_decisions"] == 9,
            "full case and headroom coverage")
    return {"status": "PASS", **counts, "max_replay_power_error_kW": errors[0], "max_replay_stock_error_kWh_th": errors[1]}
