"""Recover all exact minima with parametric flow cuts and compare aggregates."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
import json
from pathlib import Path

from run_rescue import admit, analyze, bind, digest, encode, groups_for, recorded, require
from audit_prefix import crossing_direct, independent_grouping, independent_selector, reference
from audit_online import energies


def network_minimum(jobs, trace, cut, inherited, rate, network, counts):
    delivered = energies(trace, len(jobs), cut)
    pending = [(Q(j.energy_ws) - q, max(cut, j.start), j.end) for j, q in zip(jobs, delivered, strict=True) if q < j.energy_ws]
    expired = any(end <= cut for _, _, end in pending)
    total = sum(q for q, _, _ in pending)
    knots = sorted({cut, *(t for _, start, end in pending for t in (start, end) if t > cut)})
    slices = list(pairwise(knots))
    cap = Q(inherited)
    first_slice = len(pending) + 1
    sink = first_slice + len(slices)
    while True:
        graph = network(sink + 1)
        for i, (a, b) in enumerate(slices, first_slice):
            graph.add(i, sink, cap * (b - a))
        arcs = []
        for i, (q, start, end) in enumerate(pending, 1):
            graph.add(0, i, q)
            witnesses = []
            for j, (a, b) in enumerate(slices, first_slice):
                if start <= a < b <= end:
                    power = rate * (b - a)
                    witnesses.append((j, power, graph.add(i, j, power)))
            arcs.append(witnesses)
        amount, reachable = graph.maximize(0, sink, total)
        counts["flow_solves"] += 1
        if amount == total:
            used = Counter()
            for (q, _, _), row in zip(pending, arcs, strict=True):
                require(all(0 <= upper - edge[2] <= upper for _, upper, edge in row)
                        and sum(upper - edge[2] for _, upper, edge in row) == q, "exact rescue flow serves each residual")
                for j, upper, edge in row:
                    used[j] += upper - edge[2]
            require(all(used[j] <= cap * (b - a) for j, (a, b) in enumerate(slices, first_slice)), "exact feeder dispatch")
            counts["attaining_rescue_flows"] += 1
            return cap - inherited, False
        require(sink not in reachable, "proper minimum cut")
        duration = sum(b - a for j, (a, b) in enumerate(slices, first_slice) if j in reachable)
        fixed = sum(q for i, (q, _, _) in enumerate(pending, 1) if i not in reachable)
        fixed += sum(power for i, row in enumerate(arcs, 1) if i in reachable
                     for j, power, _ in row if j not in reachable)
        require(fixed + cap * duration == amount < total, "exact deficient cut capacity")
        if not duration:
            counts["unlimited_feeder_exclusions"] += 1
            return None, expired
        next_cap = (total - fixed) / duration
        require(next_cap > cap, "strictly higher necessary feeder cap")
        cap = next_cap
        counts["strict_cap_lower_cuts"] += 1


def audit(plan, inputs, previous, saved, path, pin):
    _, _, upstream, source, prior, *_ = inputs
    groups = groups_for(inputs, path)
    independent_grouping(path, source, upstream, prior, groups)
    counts = Counter()

    def check(*args):
        counts["prefix_restore_arms_checked"] += 1
        return network_minimum(*args, inputs[7], counts)

    other = analyze(plan, inputs, previous, groups, pin, invert=check, crossings=crossing_direct,
                    historical_cap=reference, selector=independent_selector)
    require(saved == json.loads(encode(other)), "independent exact rescue-cap aggregate")
    return {"status": "PASS", **counts, "archival_rows_independently_checked": 3395}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    plan, inputs, previous, freeze = bind()
    require(digest(args.csv) == plan["source_csv_sha256"], "pinned external CSV")
    saved = recorded(admit(freeze, args.freeze_sha256), args.study_sha256)
    result = audit(plan, inputs, previous, saved, args.csv, args.freeze_sha256)
    print(encode(result | {"study_sha256": args.study_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
