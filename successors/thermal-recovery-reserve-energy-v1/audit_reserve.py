"""Verify suffix reserves, forward energy bounds and literal executed commands."""

from collections import Counter
from fractions import Fraction as Q
from itertools import accumulate, pairwise
import sys

from run_reserve import ARMS, HERE, encode, load, require, summarize

sys.path.insert(0, str(HERE.with_name("thermal-recovery-headroom-v1.2")))
from verify_tail import tail_commands
from audit_headroom import available, cut_slack, delta, freeze_stock, inventory_upper, literal_hours, replay_full
from audit_energy import backward_actions
from energy import advance, clip, interpolate


def weighted_bands(normal, limited, r, target, budget):
    """Unroll every minimum-stock inequality, ranking discounted losses."""
    table = []
    for i in range(len(normal)):
        base, w, losses = Q(0), Q(1), []
        minima = [Q(0)] * (budget + 1)
        for j in range(i, len(normal)):
            w /= r
            base += w * normal[j]
            losses.append(w * (normal[j] - limited[j]))
            penalties = [Q(0), *accumulate(sorted(losses, reverse=True))]
            required = w * target if j == len(normal) - 1 else Q(0)
            for k, old in enumerate(minima):
                minima[k] = max(old, required - base + penalties[min(k, len(losses))])
        table.append(minima)
    return [*table, [target] * (budget + 1)]


def guard_all(lower, upper, must_heat, normal, limited, r, budget, opening):
    require(lower[0][budget] <= opening <= upper[0], "literal opening admits the planning budget")
    checked = 0
    for i in range(len(normal)):
        for k in range(budget + 1):
            floor = lower[i + 1][k]
            require(lower[i][k] <= upper[i] and floor <= upper[i + 1]
                    and must_heat[i] <= limited[i] <= normal[i], "ordered state and action bounds")
            for before in (lower[i][k], upper[i]):
                retained = r * before
                least = max(retained + must_heat[i], floor)
                most = min(retained + normal[i], upper[i + 1])
                require(least <= most, "nonempty request interval at both stock endpoints")
                if k:
                    require(min(least, retained + limited[i]) >= lower[i + 1][k - 1],
                            "lowest clipped command preserves the post-restriction reserve")
                checked += 1
    return checked


def electricity(rows, store, caps):
    return [list(reversed([(-d, cost) for d, cost in backward_actions(row, store, cap, None)]))
            for row, cap in zip(rows, caps, strict=True)]


def forward(action_curves, upper, r, terminal, start, end, opening):
    """Independent forward min-plus convolution, ending anywhere in the band."""
    states = [(opening, Q(0))]
    for i in range(start, end):
        reached = advance(states, action_curves[i], r, upper[i + 1])
        require(reached, "exact feasible forward energy domain")
        states = [(x, y) for x, y, _, _ in reached]
    choices = clip(states, terminal, upper[-1])
    require(choices, "forward energy domain reaches the terminal band")
    return min(cost for _, cost in choices)


def verify_path(arm, card, locked, rows, store, budget, lower, upper, normal, limited, caps,
                nominal_curve, nominal_value, opening, target):
    path = card["path"]
    stock, heat, power = (list(map(Q, path[k])) for k in ("store_path_kWh_th", "produced_heat_kW", "electrical_path_kW"))
    preference, command = (list(map(Q, card[k])) for k in ("nominal_preference_kWh_th", "requested_stock_kWh_th"))
    counts = card["remaining_budget"]
    require(counts[0] == budget and stock[0] == opening and target <= stock[-1] <= upper[-1]
            and len(counts) == len(stock) == len(rows) + 1, "same opening and achieved terminal band")
    probes = 0
    for i, (row, q, power_kw, (a, b), want, request, (k, next_k)) in enumerate(zip(
            rows, heat, power, pairwise(stock), preference, command, pairwise(counts), strict=True)):
        retained = store.retention * a
        minimum = max(lower[i + 1][k], retained + delta(row.power_floor, row.heat, store.charge_eff, store.discharge_eff))
        maximum = min(upper[i + 1], retained + normal[i])
        require(k >= 0 and minimum <= maximum and lower[i][k] <= a <= upper[i], "valid opening feedback state")
        if arm == "guarded_nominal_energy":
            require(0 <= want <= upper[i + 1] and nominal_curve[i][0][0] <= want - retained <= nominal_curve[i][-1][0],
                    "nominal preference has a legal first increment")
            stage_cost = interpolate(nominal_curve[i], want - retained)[1]
            suffix_cost = nominal_value(i + 1, want)
            require(stage_cost + suffix_cost == nominal_value(i, a), "forward optimal relaxed preference at the observed stock")
            probes += 1
        else:
            require(want == minimum, "minimal safe stock preference")
        applied = min(request, retained + limited[i]) if i in locked else request
        gross = store.active + q / row.cop if q else store.idle
        require(request == min(max(want, minimum), maximum)
                and b == applied == retained + delta(q, row.heat, store.charge_eff, store.discharge_eff)
                and row.power_floor <= q <= row.power_ceiling and power_kw == gross <= caps[i]
                and next_k == k - (applied < request) and next_k >= 0
                and lower[i + 1][next_k] <= b <= upper[i + 1], "clipping, thermal balance and observable budget")
    require(sum(power) == Q(card["recovery_kWh"]), "literal electricity sum")
    return probes


def audit(refs, inherited, local, result, marker):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    originals = {c["scenario_id"]: c for c in plain["cases"]}
    end, stop = (local[k] for k in ("event_end_hour", "recovery_end_hour"))
    require(all(result[k] == v for k, v in marker.items()) and (result["event_end_hour"], result["recovery_end_hour"]) == (end, stop)
            and result["scenarios"].keys() == originals.keys(), "complete authoritative roster")
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    counts = Counter()
    errors = [0.0, 0.0]
    for case in producer["cases"]:
        tag = case["scenario_id"]
        store, full_rows = literal_hours(case)
        rows = full_rows[end:stop]
        base, treated = (programs[tag, arm] for arm in ("baseline", "treatment"))
        start = freeze_stock(treated[end - 1]["store_kwh"])
        baseline = [Q(p["electrical_kw"]) for p in base[end:stop]]
        r = store.retention
        earlier = inherited["scenarios"][tag]
        lower_final, upper_final = map(Q, earlier["accepted_terminal_band_kWh_th"])
        upper = inventory_upper(rows, store, upper_final)
        minimum = [delta(h.power_floor, h.heat, store.charge_eff, store.discharge_eff) for h in rows]
        producer_case = originals[tag]
        baseline_program, treatment, _ = producer_case["programs"]
        terminal = Q(case["scenario"]["terminal_store_kwh"])
        for proved, old, measured in zip(earlier["cases"], local["scenarios"][tag]["cases"],
                                         result["scenarios"][tag]["cases"], strict=True):
            budget, value = old["allowed_locked_hours"], old["minimum_peak_kW"]
            require((measured["allowed_locked_hours"], measured["minimum_peak_kW"]) == (budget, value)
                    == (proved["allowed_locked_hours"], proved["minimum_peak_kW"]), "same registered budget and cap")
            if value is None:
                require(not measured["tapes"] and cut_slack(rows, baseline, store, Q(earlier["plant_peak_kW"]),
                        start, upper, lower_final, proved["certificate"], budget) < 0, "retained full-plant exclusion")
                counts["full_plant_exclusions"] += 1
                continue
            cap = Q(value)
            normal = [available(row, store, cap) for row in rows]
            limited = [available(row, store, min(cap, b)) for row, b in zip(rows, baseline, strict=True)]
            bands = weighted_bands(normal, limited, r, lower_final, budget)
            counts["guard_endpoint_checks"] += guard_all(bands, upper, minimum, normal, limited, r, budget, start)
            counts["verified_minimum_caps"] += 1
            expected = [("archived", t["lock_hours"]) for t in old["plant_witnesses"]]
            if budget == 1:
                expected += [("single_lock_sweep", tape) for tape in [[], *([i] for i in range(len(rows)))]]
            require(expected == [(t["role"], t["lock_hours"]) for t in measured["tapes"]], "same archived and swept tapes")
            if not expected:
                continue
            nominal_curve = electricity(rows, store, [cap] * len(rows))
            cached = {}

            def nominal_value(i, opening):
                key = (i, opening)
                if key not in cached:
                    cached[key] = forward(nominal_curve, upper, r, lower_final, i, len(rows), opening)
                return cached[key]

            for tape in measured["tapes"]:
                locked = set(tape["lock_hours"])
                caps = [min(cap, b) if i in locked else cap for i, b in enumerate(baseline)]
                optimistic = forward(electricity(rows, store, caps), upper, r, lower_final, 0, len(rows), start)
                require(optimistic == Q(tape["clairvoyant_lower_kWh"]), "independent clairvoyant convex lower bound")
                stock, gross = start, Q(0)
                for i, row in enumerate(rows):
                    kept = r * stock
                    stock = min(upper[i + 1], kept + (limited if i in locked else normal)[i])
                    movement = stock - kept
                    heat = row.heat + (movement / store.charge_eff if movement >= 0 else movement * store.discharge_eff)
                    gross += store.active + heat / row.cop if heat else store.idle
                require(gross == Q(tape["stock_maximizing_kWh"]), "same stock-maximizing comparator")
                tape["clairvoyant_lower_kWh"] = optimistic
                tape["stock_maximizing_kWh"] = gross
                for arm in ARMS:
                    card = tape["arms"][arm]
                    counts["nominal_optimality_checks"] += verify_path(arm, card, locked, rows, store, budget, bands, upper,
                                                                        normal, limited, caps, nominal_curve, nominal_value,
                                                                        start, lower_final)
                    stock_end = Q(card["path"]["store_path_kWh_th"][-1])
                    late, final = tail_commands(case, full_rows, store, baseline_program["actions"], stop, stock_end)
                    require(final == terminal, "end-of-day stock from late continuation")
                    continued = baseline_program | {"actions": baseline_program["actions"][:stop] + late}
                    p, s = replay_full(producer_case, full_rows, treatment, continued, card["path"], end, stop,
                                       plain["protocol"]["tolerances"])
                    errors = [max(p, errors[0]), max(s, errors[1])]
                    card["recovery_kWh"] = Q(card["recovery_kWh"])
                    counts["full_plant_trajectories_checked"] += 1
                counts[tape["role"] + "_tapes_checked"] += 1
    require(counts["verified_minimum_caps"] == 72 and counts["full_plant_exclusions"] == 3
            and counts["archived_tapes_checked"] == 30 and counts["single_lock_sweep_tapes_checked"] == 75
            and encode(summarize(result["scenarios"])) == encode(result["summary"]), "complete verified energy scorecard")
    return {"status": "PASS", **counts, "max_replay_power_error_kW": errors[0], "max_replay_stock_error_kWh_th": errors[1]}
