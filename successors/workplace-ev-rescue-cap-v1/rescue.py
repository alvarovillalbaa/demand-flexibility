"""Invert exact subset capacities after a frozen charging prefix."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise


def remaining_at(jobs, trace, cut):
    remaining = [Q(job.energy_ws) for job in jobs]
    for left, right, powers in trace:
        elapsed = min(right, cut) - left
        if elapsed <= 0:
            continue
        for i, power in powers.items():
            remaining[i] -= power * elapsed
    if any(e < 0 for e in remaining):
        raise ValueError("prefix preserved every charging obligation")
    return [job._replace(start=max(job.start, cut), energy_ws=energy)
            for job, energy in zip(jobs, remaining, strict=True) if energy]


def required_feeder(energy, durations, rate):
    """Return the exact cap for one subset, or None if its rates saturate."""
    live = sum(durations.values())
    previous = served = 0
    for count, seconds in sorted(durations.items()):
        capacity = count * rate
        up_to = served + (capacity - previous) * live
        if up_to >= energy:
            return previous + Q(energy - served, live)
        previous, served = capacity, up_to
        live -= seconds
    return None


def inverse(jobs, trace, cut, cap, rate):
    active = remaining_at(jobs, trace, cut)
    expired = any(j.end <= cut for j in active)
    if any(j.energy_ws > rate * max(0, j.end - j.start) for j in active):
        return None, expired
    if not active:
        return Q(0), False
    knots = sorted({x for j in active for x in (j.start, j.end)})
    slots = [(b - a, sum(1 << i for i, j in enumerate(active) if j.start <= a < j.end))
             for a, b in pairwise(knots)]
    limit = Q(0)
    for subset in range(1, 1 << len(active)):
        energy = sum(j.energy_ws for i, j in enumerate(active) if subset >> i & 1)
        durations = Counter()
        for seconds, connected in slots:
            count = (connected & subset).bit_count()
            if count:
                durations[count] += seconds
        need = required_feeder(energy, durations, rate)
        if need is None:
            raise ValueError("independent-rate feasible sessions must fit at unlimited feeder power")
        limit = max(limit, need)
    return max(Q(0), limit - cap), False
