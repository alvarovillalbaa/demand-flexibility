"""Bound a candidate state jointly against the remaining recorded peak."""

from fractions import Fraction as Q
from itertools import combinations, pairwise


def minimum_step(pieces, forcing, rates):
    result = []
    for lo, hi, slope, intercept in pieces:
        root = (forcing - intercept) / slope
        intervals = [(lo, root), (root, hi)] if lo < root < hi else [(lo, hi)]
        for a, b in intervals:
            below = slope * (a + b) / 2 + intercept < forcing
            rate = rates[1] if below else rates[0]
            result.append((a, b, rate * slope, rate * intercept + (1 - rate) * forcing))
    return result


def floor_cells(rates, recorded_range, recorded, target):
    low, high = recorded_range
    tracks = [[(low, high, Q(1), Q(0))]]
    for heat in recorded[target:]:
        tracks.append(minimum_step(tracks[-1], heat, rates))
    endpoints = sorted({bound for pieces in tracks for lo, hi, _, _ in pieces for bound in (lo, hi)})
    spans = list(pairwise(endpoints)) or [(low, high)]
    for lo, hi in spans:
        at = (lo + hi) / 2
        lines = [next((m, c) for a, b, m, c in pieces if a <= at <= b) for pieces in tracks]
        cuts = {lo, hi}
        for (m, c), (n, d) in combinations(lines, 2):
            if m != n and lo < (d - c) / (m - n) < hi:
                cuts.add((d - c) / (m - n))
        for a, b in list(pairwise(sorted(cuts))) or [(lo, hi)]:
            mid = (a + b) / 2
            k = max(range(len(lines)), key=lambda index: lines[index][0] * mid + lines[index][1])
            yield a, b, target + k, lines[k]


def ceiling(vertices, lo, hi, line):
    slope, intercept = line
    candidates = []
    for (x, y), (u, v) in zip(vertices, vertices[1:] + vertices[:1], strict=True):
        if lo <= y <= hi:
            candidates.append(x - slope * y - intercept)
        for cut in (lo, hi):
            if min(y, v) < cut < max(y, v):
                t = (cut - y) / (v - y)
                candidates.append(x + (u - x) * t - slope * cut - intercept)
    return max(candidates)


def bound(vertices, rates, recorded, target):
    values = [y for _, y in vertices]
    cells = []
    for a, b, j, (m, c) in floor_cells(rates, (min(values), max(values)), recorded, target):
        cells.append({"recorded_state_kW2": [a, b], "recorded_hour": j,
                      "floor_at_faces_kW2": [m * a + c, m * b + c],
                      "upper_kW2": ceiling(vertices, a, b, (m, c))})
    return cells
