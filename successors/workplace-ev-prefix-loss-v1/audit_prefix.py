"""Check exact crossings from direct integrals at and around the first loss."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, pairwise
from pathlib import Path

from run_prefix import admit, bind, encode, evaluate, parent, recorded, require
from audit_guard import independent_selector
from audit_online import energies, independent_grouping, reference


def crossing_direct(jobs, trace, event, rate, caps, horizon):
    previous = 0
    for left, right, watts in trace:
        require(previous <= left < right <= horizon and not any(left < t < right for t in event),
                "executed trace partition")
        phase = 0 if right <= event[0] else 2 if left >= event[1] else 1
        require(sum(watts.values()) <= caps[phase] and all(
            0 < power <= rate and jobs[i].start <= left < right <= jobs[i].end for i, power in watts.items()),
            "trace obeys cap, session window and individual limit")
        previous = right
    require(all(d <= j.energy_ws for d, j in zip(energies(trace, len(jobs), horizon), jobs, strict=True)),
            "trace energy stays within obligations")
    geometry = {0, horizon, *event, *(x for j in jobs for x in (j.start, j.end))}
    timeline = sorted(geometry | {x for a, b, _ in trace for x in (a, b)})
    subsets = [ids for n in range(1, len(jobs) + 1) for ids in combinations(range(len(jobs)), n)]
    releases = [max(jobs[i].start for i in ids) for ids in subsets]

    @lru_cache(None)
    def deficits(t):
        delivered = energies(trace, len(jobs), t)
        result = []
        for ids in subsets:
            remaining = sum(jobs[i].energy_ws - delivered[i] for i in ids)
            for a, b in pairwise(sorted(geometry | {t})):
                if a >= t:
                    phase = 0 if b <= event[0] else 2 if a >= event[1] else 1
                    possible = rate * sum(jobs[i].start <= a < jobs[i].end for i in ids)
                    remaining -= min(possible, caps[phase]) * (b - a)
            result.append(remaining)
        return result

    level = max([0, *deficits(0)])
    terminal = max([0, *deficits(horizon)])

    def find(visible):
        if terminal == level:
            return None
        lo, hi = 0, len(timeline) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            t = timeline[mid]
            exceeds = any(d > level and (not visible or s <= t)
                          for d, s in zip(deficits(t), releases, strict=True))
            if exceeds:
                hi = mid
            else:
                lo = mid
        left, right = timeline[lo], timeline[hi]
        candidates = []
        for a, b, release in zip(deficits(left), deficits(right), releases, strict=True):
            if b > level and (not visible or release <= right):
                crossing = left if a >= level else left + (right - left) * Q(level - a, b - a)
                candidates.append(max(crossing, release) if visible else crossing)
        return min(candidates)

    endpoints = [max([0, *deficits(t)]) for t in event]
    return {"initial_ws": level, "event_start_ws": endpoints[0], "event_end_ws": endpoints[1],
            "terminal_ws": terminal, "first_growth_s": find(False), "first_arrived_only_growth_s": find(True)}


def audit(plan, old, upstream, source, prior, uniform, notice, network, accepted, arrival, recovered,
          result, path, pin):
    groups = parent.parent.grouped_roster(path, upstream, source, prior, notice, accepted)
    independent_grouping(path, source, upstream, prior, groups)
    counts = Counter()

    def check(jobs, trace, event, rate, caps, horizon):
        row = crossing_direct(jobs, trace, event, rate, caps, horizon)
        counts["trace_ledgers"] += 1
        counts["initial_event_terminal_bounds"] += 4
        counts["positive_growth_roots"] += 2 * (row["first_growth_s"] is not None)
        return row

    expected = evaluate(plan, old, upstream, uniform, network, groups, arrival, recovered, pin, check,
                        earlier_cap=reference, select=independent_selector)
    require(encode(result) == encode(expected), "independent aggregate prefix-loss result")
    return {"status": "PASS", "independent_archival_rows": 3395, **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    *inputs, freeze = bind()
    result = recorded(admit(freeze, args.freeze_sha256), args.study_sha256)
    report = audit(*inputs, result, args.csv, args.freeze_sha256)
    print(encode(report | {"study_sha256": args.study_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
