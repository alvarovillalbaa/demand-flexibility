"""Independently parse the CSV and invert exact subset slice bounds."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from fractions import Fraction as Q
from functools import cache
from itertools import combinations, pairwise
from math import ceil
from pathlib import Path

from run_reserve import admit, bind, digest, encode, recorded, require


def reconstruct(path, source, upstream, prior):
    require(digest(path) == source["original_csv"]["sha256"], "independent original CSV pin")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        indices = [header.index(k) for k in ("sessionId", "created", "ended", "kwhTotal", "locationId")]
        raw = [tuple(row[j] for j in indices) for row in reader]
    identities = Counter(row[0] for row in raw)
    days, overlaps, dispositions = defaultdict(list), set(), Counter()
    lo, hi = upstream["event_seconds"]
    rate = min(upstream["rates_W"])
    for identity, left, right, raw_energy, site in raw:
        if not identity or identities[identity] != 1:
            dispositions["missing_or_duplicate_session_identity"] += 1
            continue
        try:
            a, b = datetime.fromisoformat(left), datetime.fromisoformat(right)
            energy = Q(raw_energy) * 3600000
            if not site or energy < 0 or energy.denominator != 1 or any(x.tzinfo or x.microsecond for x in (a, b)):
                raise ValueError("invalid source field")
            start, end = [(x.hour * 60 + x.minute) * 60 + x.second for x in (a, b)]
        except (ValueError, ZeroDivisionError):
            dispositions["invalid_field"] += 1
            continue
        if a >= b:
            tag = "nonpositive_duration"
        elif a.date() != b.date():
            tag = "cross_date"
        elif not energy:
            tag = "zero_energy"
        elif energy > rate * (end - start):
            tag = "needs_more_than_common_cap"
        else:
            key = site, a.date()
            days[key].append((start, end, int(energy)))
            if start < hi and end > lo:
                overlaps.add(key)
                tag = "common_cap_event_overlap"
            else:
                tag = "common_cap_no_event_overlap"
        dispositions[tag] += 1
    matched = [days[k] for k in overlaps]
    require(len(raw) == prior["cohort"]["source_rows"] == 3395 and len(matched) == 414 and sum(map(len, matched)) == 1021
            and dict(dispositions) == prior["cohort"]["source_dispositions"], "independent screened roster")
    return matched


def basis(rows, seconds, rate, event):
    jobs = [(a, b - seconds, energy) for a, b, energy in rows]
    if any(energy > rate * (b - a) for a, b, energy in jobs):
        return None
    knots = sorted(set(event).union(*(set((a, b)) for a, b, _ in jobs)))
    slices = [(a, b, 0 if b <= event[0] else 2 if a >= event[1] else 1) for a, b in pairwise(knots)]
    subsets = []
    for n in range(1, len(jobs) + 1):
        for group in combinations(jobs, n):
            phases = [[] for _ in range(3)]
            for a, b, p in slices:
                power = rate * sum(start <= a and end >= b for start, end, _ in group)
                if power:
                    phases[p].append((power, b - a))
            subsets.append((sum(r[2] for r in group), phases))
    return subsets


def inverse(missing, windows):
    if missing <= 0:
        return Q(0)
    length = sum(d for _, d in windows)
    last = 0
    for cap, span in sorted(windows):
        gained = length * (cap - last)
        if missing <= gained:
            return last + Q(missing, length)
        missing -= gained
        length -= span
        last = cap
    return None


def event_minimum(subsets, pre, post):
    threshold = Q(0)
    for energy, (before, during, after) in subsets:
        remaining = energy - sum(min(w, pre) * t for w, t in before) - sum(min(w, post) * t for w, t in after)
        bound = inverse(remaining, during)
        if bound is None:
            return None
        threshold = max(threshold, bound)
    return threshold


def summarize(values):
    if not values:
        return None
    ordered = sorted(values)
    n = len(values)
    return {"rows": n, "zero": values.count(0), "p50_W": ordered[(n + 1) // 2 - 1],
            "p90_W": ordered[(9*n + 9) // 10 - 1], "maximum_W": ordered[-1]}


def audit(plan, upstream, source, prior, uniform, notice, network, accepted, result, path, pin):
    rows = reconstruct(path, source, upstream, prior)
    event, limit = upstream["event_seconds"], plan["reserve_search_ceiling_s"]
    require(result["study"] == plan["study"] and result["freeze_sha256"] == pin and result["cohort"] == prior["cohort"]
            and set(result["by_rate"]) == set(map(str, upstream["rates_W"])), "same registered study and cohort")
    delays = plan["deadline_advances_s"]
    status, checked = Counter(), Counter()
    for rate in upstream["rates_W"]:
        metrics = {}
        for day in rows:
            @cache
            def graph(delay):
                return basis(day, delay, rate, event)

            ref = ceil(max(inverse(energy, phases[0] + phases[1] + phases[2]) for energy, phases in graph(0)))
            cap = ceil(ref * Q(upstream["outside_headroom"]))
            for arm, (pre, post) in {"symmetric_reference": (ref, ref), "before_only": (cap, ref),
                                     "after_only": (ref, cap), "both_sides": (cap, cap)}.items():
                record = metrics.setdefault(arm, ({s: [Counter(), []] for s in delays}, []))
                for s in delays:
                    counts, values = record[0][s]
                    data = graph(s)
                    if data is None:
                        counts["individual_rate_infeasible"] += 1
                    else:
                        value = event_minimum(data, pre, post)
                        checked["exact_event_minimum_checks"] += 1
                        if value is None:
                            counts["shared_cap_infeasible"] += 1
                        else:
                            counts["zero_event" if value == 0 else "positive_event"] += 1
                            values.append(value)

                def feasible(delay):
                    arrays = graph(delay)
                    if arrays is None:
                        return False
                    return all(sum(min(p, pre)*t for p, t in first) + sum(min(p, post)*t for p, t in last) >= energy
                               for energy, (first, _, last) in arrays)

                if feasible(0):
                    a, b = 0, limit + 1
                    while a + 1 < b:
                        m = (a+b)//2
                        if feasible(m):
                            a = m
                        else:
                            b = m
                    checked["whole_second_reserve_threshold_checks"] += 1
                    record[1].append(a)
        observed = result["by_rate"][str(rate)]["caps"]
        require(set(observed) == set(metrics), "registered outside cap placements")
        statuses = ("zero_event", "positive_event", "individual_rate_infeasible", "shared_cap_infeasible")
        for arm, (entries, reserves) in metrics.items():
            expected = {}
            for seconds, (count, values) in entries.items():
                status.update(count)
                expected[str(seconds)] = {"status_counts": {k: count[k] for k in statuses}, "feasible_event_caps_W": summarize(values)}
            ordered = sorted(reserves)
            required = {"days": len(ordered), "right_censored_at_one_hour": ordered.count(limit),
                        "quantiles_s": {f"{n}/{d}": ordered[(len(ordered)*n + d-1)//d - 1] if ordered else None
                                        for n, d in plan["reserve_quantiles"]}}
            require(encode(observed[arm]["by_deadline_advance_s"]) == encode(expected), "independent exact deadline outcome aggregates")
            require(observed[arm]["original_zero_event_reserve"] == required, "independent reserve thresholds and censoring")
    return {"status": "PASS", "audited_source_rows": 3395, "audited_site_days": len(rows), "status_totals": dict(status), **checked}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    *inputs, freeze = bind()
    marker = admit(freeze, args.freeze_sha256)
    study = recorded(marker, args.study_sha256)
    report = audit(*inputs, study, args.csv, args.freeze_sha256)
    print(encode(report | {"study_sha256": args.study_sha256}).decode(), end="")
