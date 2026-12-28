"""Exact minimizer of squared background-plus-charge under box constraints."""

from fractions import Fraction as Q


def allocate(background, limits, required):
    if not background or len(background) != len(limits) or min(limits) < 0 or not 0 <= required <= sum(limits):
        raise ValueError("compatible quadratic energy and headroom")
    if required == 0:
        return [Q(0)] * len(background)
    if required == sum(limits):
        return list(limits)

    def supply(level):
        return [min(cap, max(Q(0), level - b)) for b, cap in zip(background, limits, strict=True)]

    endpoints = sorted(set(background) | {b + cap for b, cap in zip(background, limits, strict=True)})
    previous, energy = endpoints[0], Q(0)
    for point in endpoints[1:]:
        capacity = sum(supply(point))
        if energy < required <= capacity:
            level = previous + (point - previous) * (required - energy) / (capacity - energy)
            solved = supply(level)
            if sum(solved) != required:
                raise ValueError("exact level inversion")
            return solved
        previous, energy = point, capacity
    raise ValueError("positive energy root within registered breakpoints")
