"""Check chronological meter paths and peak extrema with forward envelopes."""

import argparse
from collections import Counter
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import ceil, floor

from run_carry import HERE, POLICIES, bind, check_freeze, encode, load, need, sha


def active_breaks(lines, limit):
    x = Q(0)
    m, b = max(lines, key=lambda line: (line[1], line[0]))
    while True:
        candidates = [((b - v) / (k - m), k, v) for k, v in lines if k > m]
        if not candidates:
            return
        following = min(candidates, key=lambda row: (row[0], -row[1]))
        point, m, b = following
        need(point > x, "advancing active endpoint")
        if point >= limit:
            return
        yield point
        x = point


def peak_change(before, after, warmest):
    points = {Q(0), warmest, *active_breaks(before, warmest), *active_breaks(after, warmest)}
    values = [(max(a*x+b for a, b in after) - max(a*x+b for a, b in before), x) for x in points]
    lo, hi = min(v for v, _ in values), max(v for v, _ in values)
    initial = min(x for v, x in values if v == hi)
    cold = next(v for v, x in values if x == 0)
    return lo, hi, cold, initial, len(points) - len({0, warmest})


def raw_inputs(bound, plan):
    chain, initial, residual = bound
    tool, _, _, _, packed, _, _ = chain
    _, seed, source, file, dispatch = packed
    truth = tool.module("verify_ev", tool.EV)
    observed = truth.original(seed, file)
    digest = sha256()
    first, last = source.limit_dates(seed)
    extension = str(plan["additional_availability_h"])
    replacements = {r["day"]: r["schedule_kWh"] for r in residual["rows"]
                    if r["extension"] == extension and r["status"] == "jointly_certified"}
    result = []
    checked = 0
    for i, (old, optimized) in enumerate(zip(dispatch["days"], initial["days"], strict=True)):
        midnight = first + timedelta(days=i)
        day = midnight.date().isoformat()
        need(midnight < last and old["day"] == optimized["day"] == day, "calendar date")
        tape, quality = [], Counter()
        for h in range(24):
            t = midnight + timedelta(hours=h)
            state, row = truth.observed(observed, t)
            tape.append(row)
            quality[state] += 1
            digest.update(encode([t.isoformat(), state, row]))
        role = ("unavailable" if None in tape else "boundary_censored" if tape[0][3] or tape[-1][3]
                else "analyzed" if any(v[3] for v in tape) else "no_charge")
        need(role == old["status"] == optimized["status"] and quality == old["quality"], "independently reconstructed meter quality")
        meta = {"day": day, "status": role}
        if role == "unavailable":
            result.append((meta, None))
            continue
        recorded = [r[3] for r in tape]
        gross_background = [i - e + p - charging for i, e, p, charging in tape]
        net_background = [i - e - charging for i, e, p, charging in tape]
        tag = "recorded"
        inherited = chosen = recorded
        if role == "analyzed":
            spec = optimized["extensions"][extension]
            pick = spec["selected"]
            inherited = list(map(Q, old["extensions"][extension]["post_guarded"]["schedule_kWh"]))
            if pick == "inherited":
                tag, chosen = pick, inherited
            elif pick is not None:
                tag, chosen = pick, list(map(Q, spec["variants"][pick]["schedule_kWh"]))
            elif day in replacements:
                tag, chosen = "residual", list(map(Q, replacements[day]))
            jobs = truth.jobs(recorded, plan["additional_availability_h"])
            caps = list(map(Q, spec["electrical_ceiling_kW"]))
            pairs = [inherited] if tag == "recorded" else [inherited, chosen]
            for applied in pairs:
                need(len(applied) == 24 and sum(applied) == sum(recorded), "exact daily AC energy")
                selected = set()
                for slots, energy, rate in jobs:
                    need(not selected.intersection(slots), "disjoint jobs")
                    selected.update(slots)
                    need(sum(applied[h] for h in slots) == energy and all(0 <= applied[h] <= rate for h in slots), "service and charger rate")
                for h, value in enumerate(applied):
                    need((h in selected or not value) and gross_background[h] + value <= caps[h],
                         "same hourly peak ceilings and support")
                checked += 1
        meta |= {"selected_periodic": tag, "changed": {POLICIES[0]: inherited != recorded, POLICIES[1]: chosen != recorded}}
        powers = {boundary: [tuple((v + u) ** 2 for v, u in zip(background, q, strict=True))
                             for q in (recorded, inherited, chosen)]
                  for boundary, background in (("gross", gross_background), ("grid_net", net_background))}
        result.append((meta, powers))
    need(len(result) == (last-first).days and digest.hexdigest() == dispatch["source_hour_tape_sha256"], "full independent meter tape")
    return result, digest.hexdigest(), checked


def split(days):
    run = []
    for data in days:
        if data[1] is not None:
            run.append(data)
        elif run:
            yield run
            run = []
    if run:
        yield run


def independent_result(result, plan, bound):
    data, meter_hash, schedule_count = raw_inputs(bound, plan)
    saved = result["days"]
    need(meter_hash == result["source_hour_tape_sha256"] and len(data) == len(saved), "same complete day roster")
    ref = {}
    for (metadata, powers), found in zip(data, saved, strict=True):
        need(all(found[key] == val for key, val in metadata.items()) and (powers is None) == ("by_retention" not in found),
             "exact calendar admission and inherited allocation")
        if powers is not None:
            ref[metadata["day"]] = found["by_retention"]
            need(set(ref[metadata["day"]]) == set(plan["retention_per_hour"]), "fixed retention anchors")
    need(result["status_counts"] == Counter(row["status"] for row, _ in data), "complete calendar tallies")
    scale = plan["reporting_scale_per_kW2"]
    response = Counter({"interior_breakpoints_checked": 0, "policy_day_comparisons": 0})
    runs = []
    for group in split(data):
        bounds = {}
        for boundary in ("gross", "grid_net"):
            upper = max(x for _, loads in group for path in loads[boundary] for x in path)
            bounds[boundary] = upper
            for tag in plan["retention_per_hour"]:
                a = Q(tag)
                carry = [Q(0)] * 3
                step = 0
                slopes = [a**i for i in range(len(group)*24+1)]
                for day, power in group:
                    trajectories = [[(slopes[step], y)] for y in carry]
                    for h, squared in enumerate(zip(*power[boundary], strict=True), start=1):
                        for i, x in enumerate(squared):
                            y = carry[i]
                            carry[i] = a*y + (1-a)*x
                            trajectories[i].append((slopes[step+h], carry[i]))
                    step += 24
                    current = ref[day["day"]][tag][boundary]
                    for j, policy in enumerate(POLICIES, start=1):
                        low, high, cold, at, checked = peak_change(trajectories[0], trajectories[j], upper)
                        if high > 0:
                            status = "increase_for_all" if low > 0 else "increase_for_some"
                        else:
                            status = "equal" if low == high == 0 else "nonincrease"
                        expected = {"class": status, "delta_range_scaled": [floor(low*scale), ceil(high*scale)],
                                    "cold_delta_scaled": [floor(cold*scale), ceil(cold*scale)],
                                    "maximizing_initial_scaled": [floor(at*scale), ceil(at*scale)]}
                        need(current[policy] == expected, "independent carried-over peak range")
                        response["interior_breakpoints_checked"] += checked
                        response["policy_day_comparisons"] += 1
        runs.append({"first_day": group[0][0]["day"], "last_day": group[-1][0]["day"], "days": len(group), "opening_upper_kW2": bounds})
    need(json.loads(encode(runs)) == result["runs"], "independent run boundaries and initial domain")
    response["independently_checked_schedules"] = schedule_count
    response["complete_runs"] = len(runs)
    return response


def verify_totals(result, plan):
    complete = [r for r in result["days"] if r["status"] != "unavailable"]
    need(set(result["summaries"]) == set(plan["retention_per_hour"]), "summary anchors")
    for retention, table in result["summaries"].items():
        for boundary, by_policy in table.items():
            for p, summary in by_policy.items():
                triples = [(d["day"], d["by_retention"][retention][boundary][p], d) for d in complete]
                tags = {"all_complete": lambda d: True, "analyzed_charging": lambda d: d["status"] == "analyzed",
                        "changed_here": lambda d: d["changed"][p], "unchanged_here": lambda d: not d["changed"][p]}
                for k, pred in tags.items():
                    need(summary[k] == Counter(c["class"] for _, c, d in triples if pred(d)), "complete day totals")
                best_day, best, _ = max(triples, key=lambda x: x[1]["delta_range_scaled"][1])
                need(summary["worst_reported_upper_bound"] == {"day": best_day, "upper_delta_scaled": best["delta_range_scaled"][1]},
                     "worst rounded carry increase")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256", required=True)
    args = cli.parse_args()
    plan = load(HERE / "protocol.json")
    pin = args.freeze_sha256
    check_freeze(plan, pin)
    source = bind(plan)
    path = HERE / "results/study.json"
    result = load(path)
    need(load(path.with_name("first-attempt.json")) == {"exclusive": True, "freeze_sha256": pin}
         and (result["study"], result["freeze_sha256"]) == (plan["study"], pin), "pinned first capture")
    verification = independent_result(result, plan, source)
    verify_totals(result, plan)
    print(json.dumps({"status": "PASS", "study_sha256": sha(path), **verification}))


if __name__ == "__main__":
    main()
