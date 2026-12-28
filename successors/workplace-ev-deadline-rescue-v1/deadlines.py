"""Exact minimum common deadline restoration for residual charging work."""

from fractions import Fraction as Q
from itertools import combinations, pairwise


def knots(jobs, maximum):
    """Only meetings of a fixed start and a moving end change slot order."""
    return sorted({Q(0), Q(maximum), *(a.start - b.end for a in jobs for b in jobs if 0 < a.start - b.end < maximum)})


def capacity(jobs, restored, cap, rate):
    bounds = sorted({t for j in jobs for t in (j.start, j.end + restored)})
    return sum((b - a) * min(cap, rate * sum(j.start <= a < j.end + restored for j in jobs))
               for a, b in pairwise(bounds))


def inverse_time(jobs, feeder, rate, maximum):
    """Return the first feasible restoration, or None if the range is insufficient."""
    needed = Q(0)
    cap = feeder if feeder is not None else len(jobs) * rate
    for n in range(1, len(jobs) + 1):
        for group in combinations(jobs, n):
            energy = sum(j.energy_ws for j in group)
            support = knots(group, maximum)
            low = capacity(group, support[0], cap, rate)
            if low >= energy:
                continue
            for a, b in pairwise(support):
                high = capacity(group, b, cap, rate)
                if high >= energy:
                    needed = max(needed, a + (b - a) * (energy - low) / (high - low))
                    break
                low = high
            else:
                return None
    return needed
