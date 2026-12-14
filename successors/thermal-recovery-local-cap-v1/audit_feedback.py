"""Audit prefix minima with interval cuts and replay the matched plant tapes."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
import sys

from run_feedback import TAIL, load, require

sys.path.insert(0, str(TAIL))
from verify_tail import tail_commands
from audit_headroom import available, cut_slack, delta, freeze_stock, inventory_upper, literal_hours, replay_full


def interval_minimum(normal, limited, upper, opening, retention, budget, stop):
    # Unroll all possible upper clips before this prefix ends. Minima over
    # tapes and clip times commute, so each interval can choose its own losses.
    bound, ordinary, weight = upper[stop], Q(0), Q(1)
    losses = []
    for i in reversed(range(stop)):
        ordinary += weight * normal[i]
        losses.append(weight * (normal[i] - limited[i]))
        weight *= retention
        initial = upper[i] if i else opening
        bound = min(bound, weight * initial + ordinary - sum(sorted(losses, reverse=True)[:budget]))
    return bound


def audit_witness(rows, store, base_power, cap, upper, loading, old):
    path = loading["path"]
    stock, heat, power, requested = (list(map(Q, path[k])) for k in (
        "store_path_kWh_th", "produced_heat_kW", "electrical_path_kW", "requested_electrical_path_kW"))
    require(loading["lock_hours"] == old["lock_hours"], "matched restriction tape")
    for i, (row, (before, after), q, p, request) in enumerate(zip(
            rows, pairwise(stock), heat, power, requested, strict=True)):
        retained = store.retention * before
        allowed_change = upper[i + 1] - retained
        allowed_heat = row.heat + (allowed_change * store.discharge_eff if allowed_change < 0
                                   else allowed_change / store.charge_eff)
        ordinary = max(Q(0), (cap - store.active) * row.cop)
        command = min(row.power_ceiling, ordinary, allowed_heat)
        actual = min(cap, base_power[i]) if i in loading["lock_hours"] else cap
        executed = min(command, max(Q(0), (actual - store.active) * row.cop))
        require(request == (store.active + command / row.cop if command else store.idle)
                and q == executed and row.power_floor <= q <= row.power_ceiling
                and p == (store.active + q / row.cop if q else store.idle) and p <= actual
                and after == retained + delta(q, row.heat, store.charge_eff, store.discharge_eff)
                and 0 <= after <= upper[i + 1], "literal request, local clipping, heat and stock")
    difference = sum(power) - sum(map(Q, old["path"]["electrical_path_kW"]))
    require(difference == Q(loading["recovery_energy_difference_kWh"]), "matched one-hour electricity accounting")
    return stock, difference


def audit(refs, prior, result, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    producer = {x["scenario_id"]: x for x in plain["cases"]}
    end, stop = (source["protocol"][k] for k in ("event_end_hour", "recovery_end_hour"))
    epsilon = Q(source["protocol"]["tolerances"]["terminal_kwh"])
    require(all(result[key] == value for key, value in marker.items())
            and (end, stop) == (result["event_end_hour"], result["recovery_end_hour"])
            and set(result["scenarios"]) == set(producer), "matched original case set and dates")
    programs = {(p["scenario_id"], p["arm_id"]):p["response"]["trace"] for p in archive["programs"]}
    counts = Counter()
    power_error = stock_error = 0.0
    common = {extra: stop-end for extra in prior["common_guaranteed_hours_by_extra_W"]}
    all_differences = []
    per_case = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, full_rows = literal_hours(case)
        rows = full_rows[end:stop]
        base, treated = (programs[tag, arm] for arm in ("baseline", "treatment"))
        opening = freeze_stock(treated[end-1]["store_kwh"])
        reference = Q(base[stop-1]["store_kwh"])
        target, top = max(Q(0), reference-epsilon), min(store.capacity, reference+epsilon)
        upper = inventory_upper(rows, store, top)
        require(0 <= opening <= upper[0] and min(upper) >= 0, "valid literal upper envelope")
        base_power = [Q(row["electrical_kw"]) for row in base[end:stop]]
        original = producer[tag]
        baseline, treatment, _ = original["programs"]
        terminal = Q(case["scenario"]["terminal_store_kwh"])
        require(all(tail_commands(case, full_rows, store, baseline["actions"], stop, x)[1] == terminal
                    for x in (target, top)), "all recovery-band stocks reach the day-end target")
        counts["tail_band_endpoints_checked"] += 2
        saved = prior["scenarios"][tag]
        admitted, differences = [], []
        for earlier, card in zip(saved["cases"], result["scenarios"][tag]["cases"], strict=True):
            budget = earlier["allowed_locked_hours"]
            minimum = earlier["minimum_peak_kW"]
            cap = Q(saved["plant_peak_kW"] if minimum is None else minimum)
            require((card["allowed_locked_hours"], card["minimum_peak_kW"], Q(card["tested_cap_kW"]))
                    == (budget, minimum, cap), "same published capacity and restriction budget")
            normal = [available(row, store, cap) for row in rows]
            limited = [available(row, store, min(cap, b)) for row, b in zip(rows, base_power, strict=True)]
            bounds = [interval_minimum(normal, limited, upper, opening, store.retention, budget, j)
                      for j in range(1, len(rows) + 1)]
            require(bounds == list(map(Q, card["minimum_stock_by_prefix_kWh_th"])), "exact all-tape prefix minima")
            counts["prefix_minima_checked"] += len(bounds)
            counts["weighted_intervals_checked"] += len(rows) * (len(rows) + 1) // 2
            fits = min(bounds) >= 0 and bounds[-1] >= target
            require(fits == (minimum is not None), "same viability at all published thresholds")
            if fits:
                admitted.append((budget, cap))
                counts["unchanged_minimum_peaks"] += 1
            else:
                cert = earlier["certificate"]
                require(cut_slack(rows, base_power, store, cap, opening, upper, target, cert, budget) < 0,
                        "independent full-power exclusion at a necessary cut")
                counts["full_plant_exclusions"] += 1
            for old, witness in zip(earlier["plant_witnesses"], card["plant_witnesses"], strict=True):
                stock, difference = audit_witness(rows, store, base_power, cap, upper, witness, old)
                require(stock[0] == opening and target <= stock[-1] <= top, "literal opening and deadline endpoints")
                late, final = tail_commands(case, full_rows, store, baseline["actions"], stop, stock[-1])
                require(final == terminal, "witness reaches the end-of-day stock")
                continued = baseline | {"actions": baseline["actions"][:stop] + late}
                dp, ds = replay_full(original, full_rows, treatment, continued, witness["path"], end, stop,
                                     plain["protocol"]["tolerances"])
                power_error, stock_error = max(power_error, dp), max(stock_error, ds)
                differences.append(difference)
                counts["full_plant_trajectories_checked"] += 1
        nominal = admitted[0][1]
        common = {w: min(n, max(k for k, cap in admitted if cap <= nominal + Q(int(w), 1000)))
                  for w, n in common.items()}
        all_differences.extend(differences)
        per_case[tag] = {"minimum_kWh": min(differences), "maximum_kWh": max(differences)}
    require(common == prior["common_guaranteed_hours_by_extra_W"] == result["common_guaranteed_hours_by_extra_W"],
            "same reference headroom numbers")
    return {"status": "PASS", **counts, "common_guaranteed_hours_by_extra_W": common,
            "witness_recovery_energy_difference_kWh": per_case,
            "energy_differences_positive_zero_negative": [sum(d > 0 for d in all_differences),
                                                          sum(d == 0 for d in all_differences),
                                                          sum(d < 0 for d in all_differences)],
            "max_replay_power_error_kW": power_error, "max_replay_deadline_stock_error_kWh_th": stock_error}
