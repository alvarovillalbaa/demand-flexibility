"""Exact upper envelopes for daily peaks over a shared initial state."""

from fractions import Fraction as Q
from math import ceil, floor


def upper(lines):
    # Keep the largest intercept on each slope and visit slopes in ascending order.
    ordered = {m: b for m, b in sorted(lines)}
    hull = []
    for m, b in ordered.items():
        while hull:
            start, slope, intercept = hull[-1]
            at = Q(intercept - b, m - slope)
            if start is None or at > start:
                break
            hull.pop()
        hull.append((at if hull else None, m, b))
    return hull


def delta_range(recorded, shifted, warmest):
    left, right = upper(recorded), upper(shifted)
    points = {Q(0), Q(warmest)}
    points.update(s for edge in (left, right) for s, _, _ in edge if s is not None and 0 < s < warmest)
    changes = {x: max(m*x+b for _, m, b in right) - max(m*x+b for _, m, b in left) for x in points}
    top = max(changes.values())
    return min(changes.values()), top, changes[Q(0)], min(x for x, y in changes.items() if y == top)


def classify(lo, hi):
    if lo == hi == 0:
        return "equal"
    if hi <= 0:
        return "nonincrease"
    return "increase_for_all" if lo > 0 else "increase_for_some"


def pack(lo, hi, cold, hottest_at, denominator, unit, scale):
    def bin_pair(x):
        x = x * scale / denominator
        return floor(x), ceil(x)
    return {"class": classify(lo, hi), "delta_range_scaled": (bin_pair(lo)[0], bin_pair(hi)[1]),
            "cold_delta_scaled": bin_pair(cold), "maximizing_initial_scaled": (
                floor(hottest_at * scale / unit), ceil(hottest_at * scale / unit))}


class State:
    """Propagate integer numerators with a shared power-of-q denominator."""

    def __init__(self, retention, paths):
        self.p, self.q = retention.numerator, retention.denominator
        self.slope = self.denominator = 1
        self.driven = dict.fromkeys(paths, 0)

    def day(self, squared):
        steps = len(next(iter(squared.values())))
        rows = {path: [(self.slope * self.q**steps, b * self.q**steps)] for path, b in self.driven.items()}
        for h in range(steps):
            for path, signal in squared.items():
                self.driven[path] = self.p * self.driven[path] + (self.q-self.p) * signal[h] * self.denominator
            self.slope *= self.p
            self.denominator *= self.q
            lift = self.q**(steps-1-h)
            for path, b in self.driven.items():
                rows[path].append((self.slope * lift, b * lift))
        return rows
