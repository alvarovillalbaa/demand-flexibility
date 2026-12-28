"""Rebuild input, optimization and certificates independently of the scheduler."""

from collections import Counter
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import lcm

import study


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def stored(record):
    return json.loads(study.encode(record))


def verify_refinement(audit, before, after, leaf, record, maximum):
    start, end = (Q(leaf["index"] + i, 1 << leaf["depth"]) for i in (0, 1))
    if record["status"] == "raised":
        a = Q(record["retention"])
        effect = audit.periodic(after, a) - audit.periodic(before, a)
        check(start < a < end and effect == Q(record["difference_kW2"]) > 0, "exact refined counterexample")
        return "raised"
    scale = lcm(*(p.denominator for p in before + after)) ** 2
    powers = [tuple(int(x * x * scale) for x in series) for series in (before, after)]
    old, new = ([audit.rotate(i, series) for i in range(len(series))] for series in powers)
    cursor = start
    unresolved = False
    for row in record["partition"]:
        index, depth = row["index"], row["depth"]
        check(leaf["depth"] <= depth <= maximum and Q(index, 1 << depth) == cursor, "refined partition order")
        cursor = Q(index + 1, 1 << depth)
        if row["status"] == "unresolved":
            check(depth == maximum, "unresolved only at registered ceiling")
            unresolved = True
        else:
            check(row["status"] == "nonincrease", "typed refinement outcome")
            left, right = (audit.transform(rows, index, depth) for rows in (old, new))
            for match, alt in zip(row["baseline_hours"], right, strict=True):
                check(0 <= match < len(left) and all(x >= y for x, y in zip(left[match], alt, strict=True)),
                      "independent per-endpoint weak dominance")
    check(cursor == end, "refinement covers the source leaf")
    label = "unresolved" if unresolved else "nonincrease"
    check(record["status"] == label, "refined interval status")
    return label


def verify_proxy(audit, plan, first, second, proof):
    leaves = audit.verify_leaves(first, second, proof["leaves"], plan["bernstein_maximum_depth"])
    deltas = {r: audit.periodic(second, Q(r)) - audit.periodic(first, Q(r)) for r in plan["retention_anchors"]}
    check(stored(deltas) == proof["anchor_changes_kW2"], "independent periodic recurrence")
    raised = leaves["higher"] or any(v > 0 for v in deltas.values())
    refinements = Counter()
    if raised:
        check(not proof["refinements"], "no refinement needed after a strict witness")
    else:
        pending = (l for l in proof["leaves"] if l["sign"] == "unresolved")
        for leaf, record in zip(pending, proof["refinements"], strict=True):
            refinements[verify_refinement(audit, first, second, leaf, record, plan["refinement_maximum_depth"])] += 1
    status = "raised" if raised or refinements["raised"] else (
        "unresolved" if refinements["unresolved"] else "certified_nonincrease")
    check(status == proof["status"], "qualified whole-domain comparison")
    return sum(leaves.values()), sum(refinements.values()), status


def feasible_charge(schedule, slots, limits):
    seen = set()
    for times, energy, _ in slots:
        check(not seen.intersection(times) and sum(schedule[i] for i in times) == energy,
              "fixed energy in disjoint sessions")
        seen.update(times)
    check(len(schedule) == len(limits) == 24 and all(0 <= x <= y for x, y in zip(schedule, limits, strict=True))
          and all(x == 0 for i, x in enumerate(schedule) if i not in seen), "box and zero-outside constraints")


def optimal_marginal_order(values, schedule, limits, slots):
    for times, _, _ in slots:
        donors = [values[i] + schedule[i] for i in times if schedule[i] > 0]
        receivers = [values[i] + schedule[i] for i in times if schedule[i] < limits[i]]
        check(not donors or not receivers or max(donors) <= min(receivers),
              "exact quadratic optimality by feasible pairwise transfer")


def main():
    plan = study.load(study.HERE / "protocol.json")
    out = study.load(study.HERE / "results/study.json")
    parent_run, audit, _, _, bundle, prior, revised = study.bind(plan)
    _, original, decoder, hourly, dispatch = bundle
    parent = parent_run.module("verify_ev", parent_run.EV)
    rows = parent.original(original, hourly)
    start, end = decoder.limit_dates(original)
    event = set(original["event_hours_utc"])
    tape = sha256()
    proof_cache = {}
    objective_checks = allocations = leaves_checked = reviewed = full_cases = 0
    summaries = {str(h): {"counts": Counter(), "selected_by": Counter(),
                          "variants": {w: Counter() for w in plan["net_optimum_blend_fraction"]},
                          "matched_inherited_moved_kWh": Q(0), "selected_moved_kWh": Q(0)}
                 for h in plan["extensions_h"]}
    check(len(out["days"]) == (end - start).days, "complete calendar")
    for idx, (received, old_proxy, old_dispatch) in enumerate(zip(out["days"], prior["days"], dispatch["days"], strict=True)):
        mark = start + timedelta(days=idx)
        label = mark.date().isoformat()
        records = []
        for h in range(24):
            t = mark + timedelta(hours=h)
            state, pair = parent.observed(rows, t)
            tape.update(study.encode([t.isoformat(), state, pair]))
            records.append(pair)
        status = "unavailable" if None in records else ("boundary_censored" if records[0][-1] or records[-1][-1]
                else "analyzed" if any(x[-1] for x in records) else "no_charge")
        check(label == received["day"] == old_proxy["day"] == old_dispatch["day"]
              and status == received["status"] == old_proxy["status"] == old_dispatch["status"], "unchanged site-day role")
        if status != "analyzed":
            continue
        actual_ev = [r[-1] for r in records]
        original_load = {"grid_net": [i - e for i, e, _, _ in records],
                         "gross": [i + p - e for i, e, p, _ in records]}
        base = {k: [x - z for x, z in zip(v, actual_ev, strict=True)] for k, v in original_load.items()}
        for ext in map(str, plan["extensions_h"]):
            case = received["extensions"][ext]
            prior_case = old_proxy["extensions"][ext]
            old = list(map(Q, old_dispatch["extensions"][ext]["post_guarded"]["schedule_kWh"]))
            base_after = [a + b for a, b in zip(base["gross"], old, strict=True)]
            cap = [max(base_after[t] for t in (event if i in event else range(max(event) + 1, 24)
                                               if i > max(event) else range(24))) for i in range(24)]
            check(list(map(Q, case["electrical_ceiling_kW"])) == cap, "attained inherited ceilings")
            jobs = parent.jobs(actual_ev, int(ext))
            limits = [Q(0)] * 24
            for slots, _, rate in jobs:
                for t in slots:
                    limits[t] = min(cap[t] - base["gross"][t], rate)
            feasible_charge(old, jobs, limits)
            parents = {k: revised.get((label, ext, k), v["status"]) for k, v in prior_case["proxies"].items()}
            prior_joint = list(parents.values()) == ["certified_nonincrease"] * 2
            check(case["inherited_boundary_status"] == parents and case["inherited_jointly_certified"] == prior_joint,
                  "accepted inherited report after refinement")
            variants = case["variants"]
            check(set(variants) == set(plan["net_optimum_blend_fraction"]), "complete fixed blends")
            g = list(map(Q, variants["0"]["schedule_kWh"]))
            n = list(map(Q, variants["1"]["schedule_kWh"]))
            for vector, optimum in ((base["gross"], g), (base["grid_net"], n)):
                feasible_charge(optimum, jobs, limits)
                optimal_marginal_order(vector, optimum, limits, jobs)
                objective_checks += 1
            totals = summaries[ext]
            counts = totals["counts"]
            counts["days"] += 1
            if prior_joint:
                counts["inherited_joint"] += 1
            preferences = [(sum(p * p for p in base_after), "inherited", old)] if prior_joint else []
            for w in plan["net_optimum_blend_fraction"]:
                v = variants[w]
                charge = list(map(Q, v["schedule_kWh"]))
                check(charge == [a + Q(w) * (b - a) for a, b in zip(g, n, strict=True)], "exact fixed blend")
                feasible_charge(charge, jobs, limits)
                allocations += 1
                high = {k: [x + y for x, y in zip(base[k], charge, strict=True)] for k in original_load}
                squares = {k: sum(x ** 2 for x in vector) for k, vector in high.items()}
                check(stored(squares) == v["squared_load_sum_kW2"], "squared objective totals")
                outcomes = {}
                for k in high:
                    key = tuple(original_load[k]), tuple(high[k])
                    p = v["thermal"][k]
                    if key not in proof_cache:
                        leaves, refinements, state = verify_proxy(audit, plan, original_load[k], high[k], p)
                        proof_cache[key] = p, state
                        leaves_checked += leaves
                        reviewed += refinements
                    else:
                        check(proof_cache[key][0] == p, "exact repeated physical comparison")
                    outcomes[k] = proof_cache[key][1]
                    totals["variants"][w][f"{k}_{outcomes[k]}"] += 1
                    full_cases += 1
                joint = all(s == "certified_nonincrease" for s in outcomes.values())
                check(joint == v["jointly_certified"], "both boundaries required")
                if joint:
                    preferences.append((squares["gross"], w, charge))
                    totals["variants"][w]["jointly_certified"] += 1
            selected = min(preferences, key=lambda choice: choice[0]) if preferences else None
            old_move = sum(abs(x - y) for x, y in zip(old, actual_ev, strict=True)) / 2
            check(Q(case["inherited_moved_kWh"]) == old_move, "retained volume to reschedule")
            if selected is None:
                check(case["selected"] is None and case["selected_moved_kWh"] is None, "uncertified fixed family retained")
                counts["no_tested_certificate"] += 1
            else:
                _, winner, chosen = selected
                moved = sum(abs(x - y) for x, y in zip(chosen, actual_ev, strict=True)) / 2
                check(case["selected"] == winner and Q(case["selected_moved_kWh"]) == moved, "joint selection and tie rule")
                counts["selected_joint"] += 1
                if not prior_joint:
                    counts["additional_joint_certificate"] += 1
                totals["selected_by"][winner] += 1
                totals["matched_inherited_moved_kWh"] += old_move
                totals["selected_moved_kWh"] += moved
    check(tape.hexdigest() == prior["source_hour_tape_sha256"] == dispatch["source_hour_tape_sha256"],
          "independent matching input tape")
    check(stored(summaries) == out["summaries"] and len(proof_cache) == out["unique_thermal_comparisons"],
          "complete result and summaries")
    print(json.dumps({"status": "PASS", "quadratic_optima": objective_checks,
                      "feasible_blends": allocations, "thermal_role_comparisons": full_cases,
                      "independently_verified_unique_thermal_comparisons": len(proof_cache),
                      "independent_intervals": leaves_checked, "independent_refinements": reviewed}))


if __name__ == "__main__":
    main()
