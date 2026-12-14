"""Audit causal prefixes, exact ledgers and independent subset comparators."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
import sys

from run_online import PARENT, admit, bind, digest, encode, evaluate, grouped_roster, recorded, require
from online import execute
sys.path.insert(0, str(PARENT))
from audit_reserve import basis, event_minimum, inverse


def independent_grouping(path, source, upstream, prior, group):
    require(digest(path) == source["original_csv"]["sha256"], "independent publisher CSV pin")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        keys = [header.index(k) for k in ("sessionId", "locationId", "created", "ended", "kwhTotal")]
        data = [tuple(row[k] for k in keys) for row in reader]
    counts = Counter(identity for identity, *_ in data)
    site_days = defaultdict(list)
    event = upstream["event_seconds"]
    for identity, site, start, end, kwh in data:
        if not identity or not site or counts[identity] != 1:
            continue
        try:
            a, b = datetime.fromisoformat(start), datetime.fromisoformat(end)
            energy = Q(kwh) * 3600000
        except (ValueError, ZeroDivisionError):
            continue
        if a.date() != b.date() or not a < b or any(x.tzinfo or x.microsecond for x in (a, b)):
            continue
        origin, final = (x.hour * 3600 + x.minute * 60 + x.second for x in (a, b))
        if 0 < energy <= min(upstream["rates_W"]) * (final - origin) and energy.denominator == 1:
            site_days[site, a.date()].append((origin, final, int(energy)))
    expected = defaultdict(list)
    for (site, day), jobs in sorted(site_days.items()):
        if any(a < event[1] and b > event[0] for a, b, _ in jobs):
            expected[site].append((day, jobs))
    actual = {s: [(d, [tuple(j) for j in rows]) for d, rows in cards] for s, cards in group.items()}
    require(len(data) == prior["cohort"]["source_rows"] == 3395 and actual == expected,
            "independent chronological site roster matches every archived obligation")


def oracle(jobs, rate, event, caps):
    if not jobs:
        return Q(0)
    g = basis([tuple(j) for j in jobs], 0, rate, event)
    minimum = event_minimum(g, caps[0], caps[2]) if g is not None else None
    return minimum if minimum is not None and minimum <= caps[1] else None


def reference(jobs, rate, event):
    g = basis([tuple(j) for j in jobs], 0, rate, event)
    return ceil(max(inverse(e, before + during + after) for e, (before, during, after) in g))


def energies(trace, n, stop):
    total = [Q(0)] * n
    for a, b, powers in trace:
        if a < stop:
            for key, power in powers.items():
                total[key] += power * (min(b, stop) - a)
    return total


def prefix(trace, stop):
    return [(a, min(b, stop), powers) for a, b, powers in trace if a < stop]


def audit(plan, upstream, source, prior, uniform, notice, network, accepted, result, path, pin):
    groups = grouped_roster(path, upstream, source, prior, notice, accepted)
    independent_grouping(path, source, upstream, prior, groups)
    counts = Counter()
    size = upstream["audit_max_jobs"]

    def verify(jobs, event, caps, policy, row, rate, needed):
        require(needed == oracle(jobs, rate, event, caps), "independent exact full-roster comparator")
        counts["independent_oracle_checks"] += 1
        order, trace = row["job_order"], row["trace"]
        previous = 0
        peak = Q(0)
        for left, right, powers in trace:
            require(previous <= left < right <= 86400 and all(not left < t < right for t in event),
                    "time-ordered executed intervals at cap boundaries")
            phase = 0 if right <= event[0] else 2 if left >= event[1] else 1
            aggregate = sum(powers.values())
            require(aggregate <= caps[phase] and all(0 < p <= rate and order[k].start <= left < right <= order[k].end
                                                    for k, p in powers.items()), "literal executed window, rate and site limits")
            if phase == 1:
                peak = max(peak, aggregate)
            previous = right
        totals = energies(trace, len(order), 86400)
        require(all(x <= j.energy_ws for x, j in zip(totals, order, strict=True))
                and sum(j.energy_ws - x for x, j in zip(totals, order, strict=True)) == row["energy_shortfall_ws"]
                and peak == row["event_peak_W"], "literal energy and event peak ledger")
        counts["audited_policy_day_ledgers"] += 1

        for now in sorted({j.start for j in order})[1:]:
            clipped = execute([j for j in order if j.start < now], event, rate, caps, policy, uniform, network, size)
            require(prefix(clipped["trace"], now) == prefix(trace, now), "executed prefix independent of future arrivals")
            counts["arrival_prefix_checks"] += 1

        decisions = row["decisions"]
        if policy == "event_aware_replan":
            require([d[0] for d in decisions] == sorted({j.start for j in order}), "one decision per revealed arrival batch")
        else:
            require(not decisions, "eager comparator makes no forecast decisions")
        for now, active, previous_peak, need, chosen in decisions:
            delivered = energies(trace, len(order), now)
            expected = {k: j.energy_ws - delivered[k] for k, j in enumerate(order)
                        if j.start <= now < j.end and delivered[k] < j.energy_ws}
            require({key: energy for key, _, energy in active} == expected
                    and all(j == order[k] for k, j, _ in active), "arrival-time input contains only known unmet live requests")
            known = [j._replace(start=now, energy_ws=energy) for _, j, energy in active]
            exact = oracle(known, rate, event, caps)
            completed_peak = max((sum(p.values()) for a, b, p in prefix(trace, now) if event[0] <= a < event[1]), default=Q(0))
            require(need == exact and previous_peak == completed_peak
                    and chosen == (caps[1] if exact is None else max(exact, completed_peak)),
                    "independent minimum residual cap on the revealed information")
            counts["revealed_request_cap_checks"] += 1

    audited = evaluate(plan, upstream, uniform, notice, network, groups, pin, verify=verify, reference_override=reference)
    require(encode(audited) == encode(result), "independent retrospective aggregate and historical cap reconciliation")
    return {"status": "PASS", "audited_input_rows": 3395, "evaluated_site_days": result["evaluated_site_days"], **counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    *inputs, freeze = bind()
    marker = admit(freeze, args.freeze_sha256)
    result = recorded(marker, args.study_sha256)
    checked = audit(*inputs, result, args.csv, args.freeze_sha256)
    print(encode(checked | {"study_sha256": args.study_sha256}).decode(), end="")
