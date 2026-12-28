"""Exact three-period service constraints and a two-cap zero-event frontier."""

from collections import Counter
from fractions import Fraction as Q
from typing import NamedTuple


class Subset(NamedTuple):
    energy_ws: int
    phases: tuple


def phase_lines(slices):
    lengths = Counter()
    for power, seconds in slices:
        if power:
            lengths[power] += seconds
    slope, intercept = sum(lengths.values()), 0
    out = [(slope, intercept)]
    for power, seconds in sorted(lengths.items()):
        slope -= seconds
        intercept += power * seconds
        out.append((slope, intercept))
    return tuple(out)


def bucket(slice_, event):
    a, b = slice_
    return 0 if b <= event[0] else 2 if a >= event[1] else 1


def model(day, event):
    periods = tuple(bucket(x, event) for x in day.slices)
    subsets = []
    for need, rates in day.subsets:
        phases = [[] for _ in range(3)]
        for idx, power, seconds in zip(periods, rates, day.lengths, strict=True):
            phases[idx].append((power, seconds))
        subsets.append(Subset(need, tuple(phase_lines(slices) for slices in phases)))
    return periods, subsets


def available(lines, cap):
    return min(a * cap + b for a, b in lines)


def least(subsets, axis, caps):
    lower = Q(0)
    for subset in subsets:
        rest = sum(available(lines, caps[i]) for i, lines in enumerate(subset.phases) if i != axis)
        need = subset.energy_ws - rest
        for slope, intercept in subset.phases[axis]:
            missing = need - intercept
            if missing > 0:
                if not slope:
                    return None
                lower = max(lower, Q(missing, slope))
    return lower


def zero_constraints(subsets):
    cuts = {}
    for subset in subsets:
        pre, _, post = subset.phases
        for a, first in pre:
            for b, last in post:
                need = subset.energy_ws - first - last
                if need > 0:
                    cuts[a, b] = max(need, cuts.get((a, b), 0))
    return cuts


def hull(lines):
    parallel = {}
    for m, b in lines:
        parallel[m] = max(parallel.get(m, b), b)
    result = []
    for m, b in sorted(parallel.items()):
        start = None
        while result:
            slope, offset, left = result[-1]
            start = (offset - b) / (m - slope)
            if left is None or start > left:
                break
            result.pop()
        result.append((m, b, start if result else None))
    return result


def frontier(cuts, high):
    if cuts.get((0, 0), 0) > 0:
        return None
    floor = max((Q(d, a) for (a, b), d in cuts.items() if not b), default=Q(0))
    if floor > high:
        raise ValueError("admitted all-session cap cannot be exceeded")
    lines = [(Q(0), Q(0)), *((Q(-a, b), Q(d, b)) for (a, b), d in cuts.items() if b)]
    segments = hull(lines)
    knots = sorted({floor, Q(high), *(x for _, _, x in segments if x is not None and floor < x < high)})
    points = []
    location = 0
    for p in knots:
        while location + 1 < len(segments) and segments[location + 1][2] <= p:
            location += 1
        m, b, _ = segments[location]
        q = m * p + b
        check = max(slope * p + offset for slope, offset in lines)
        if check != q or not 0 <= q <= high or any(a * p + b * q < d for (a, b), d in cuts.items()):
            raise ValueError("binding and feasible zero-frontier vertex")
        points.append((p, q))
    for left, right in zip(points, points[1:]):
        x, y = left
        next_x, next_y = right
        # A common active affine line and endpoint dominance certify the whole segment.
        if not any(m * x + b == y and m * next_x + b == next_y for m, b in lines):
            raise ValueError("no common binding cut across a reported segment")
    return tuple(points)


def flow(day, periods, caps):
    slice_caps = [caps[i] * d for i, d in zip(periods, day.lengths, strict=True)]
    first = len(day.jobs) + 1
    sink = first + len(slice_caps)
    graph = day.network(sink + 1)
    for j, cap in enumerate(slice_caps):
        graph.add(first + j, sink, cap)
    ledger = []
    for i, (job, active) in enumerate(zip(day.jobs, day.active, strict=True), 1):
        graph.add(0, i, job.energy_ws)
        row = []
        for j in active:
            upper = day.rate * day.lengths[j]
            row.append((j, upper, graph.add(i, first + j, upper)))
        ledger.append(row)
    actual, reached = graph.maximize(0, sink, day.total)
    if actual == day.total:
        day.witness(ledger, slice_caps)
        return True
    day.overload([j for j in range(len(slice_caps)) if first + j in reached], slice_caps)
    return False
