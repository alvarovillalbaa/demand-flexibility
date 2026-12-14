"""Exact pairwise supports and certified bounds on the daily peak gap."""

from fractions import Fraction as Q
from functools import cache
from itertools import groupby


def upper_lines(lines):
    """Keep the active lines of a full-real-axis convex upper envelope."""
    hull = []
    for slope, group in groupby(sorted(lines), key=lambda line: line[0]):
        _, intercept, word = max(group, key=lambda line: line[1])
        start = None
        while hull:
            a, c, _, previous_start = hull[-1]
            start = (c - intercept) / (slope - a)
            if previous_start is None or start > previous_start:
                break
            hull.pop()
        hull.append((slope, intercept, word, start if hull else None))
    return [line[:3] for line in hull]


def states(heat, opening, schedule):
    values = [opening]
    for x, a in zip(heat, schedule, strict=True):
        values.append(values[-1] * a + (1 - a) * x)
    return values


def peak_gap(base, alternative, hours, opening, schedule):
    schedule = tuple(schedule)
    x = states(base, opening, schedule)
    y = states(alternative, opening, schedule)
    i = max(hours, key=y.__getitem__)
    j = max(hours, key=x.__getitem__)
    return {"gap_kW2": y[i] - x[j], "hours_from_run_start": [i, j],
            "recorded_peak_kW2": x[j], "alternative_peak_kW2": y[i]}


def cell(base, alternative, hours, opening, limits):
    @cache
    def prefix(ca, cb):
        coefficient = ca + cb
        initial = opening[1] if coefficient > 0 else opening[0]
        history = [coefficient * initial]
        word = []
        for a, b in zip(alternative, base, strict=True):
            forcing = ca * a + cb * b
            index = int(history[-1] >= forcing)
            rate = limits[index]
            history.append(rate * history[-1] + (1 - rate) * forcing)
            word.append(str(index))
        return history, "".join(word), initial

    @cache
    def tail(first, last, alt_is_later):
        if first == last:
            return [(Q(1), Q(0), "")]
        forcing = alternative[last - 1] if alt_is_later else -base[last - 1]
        return upper_lines((a * slope, a * intercept + (1 - a) * forcing, word + str(k))
                           for slope, intercept, word in tail(first, last - 1, alt_is_later)
                           for k, a in enumerate(limits))

    def pair(i, j):
        first, last = min(i, j), max(i, j)
        alt_is_later = i >= j
        best = None
        for slope, intercept, suffix in tail(first, last, alt_is_later):
            weights = (slope, Q(-1)) if alt_is_later else (Q(1), -slope)
            values, past, initial = prefix(*weights)
            value = values[first] + intercept
            if best is None or value > best[0]:
                best = value, initial, past[:first] + suffix + "0" * (len(base) - last)
        return best

    constraints, witnesses = [], []
    for i in hours:
        j, (bound, initial, bits) = min(((j, pair(i, j)) for j in hours), key=lambda row: row[1][0])
        constraints.append({"alternative_hour": i, "recorded_hour": j, "pair_upper_kW2": bound})
        delta = peak_gap(base, alternative, hours, initial, (limits[int(b)] for b in bits))
        witnesses.append(delta | {"common_opening_kW2": initial, "endpoint_bits": bits})
    upper = max(row["pair_upper_kW2"] for row in constraints)
    lower = max(witnesses, key=lambda row: row["gap_kW2"])
    return {"opening_kW2": list(opening), "upper_kW2": upper, "lower_witness": lower, "comparators": constraints}


def verdict(lower, upper):
    if upper <= 0:
        return "certified_nonincrease"
    if lower > 0:
        return "refuted"
    return "unresolved"


def resolve(base, alternative, day_start, opening, limits, depth):
    hours = range(day_start, len(base) + 1)

    def cover(domain, remaining):
        row = cell(base, alternative, hours, domain, limits)
        lower = row["lower_witness"]["gap_kW2"]
        if verdict(lower, row["upper_kW2"]) != "unresolved" or not remaining or domain[0] == domain[1]:
            return [row]
        mid = sum(domain) / 2
        left = cover((domain[0], mid), remaining - 1)
        right = cover((mid, domain[1]), remaining - 1)
        return left + right

    cells = cover(opening, depth)
    lo = max(row["lower_witness"]["gap_kW2"] for row in cells)
    hi = max(row["upper_kW2"] for row in cells)
    return {"status": verdict(lo, hi), "worst_peak_gap_kW2": [lo, hi], "cells": cells}
