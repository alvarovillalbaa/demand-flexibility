"""Exact daily thermal guard and finite mixture selection."""

from fractions import Fraction as Q

from envelopes import upper


def baseline_room(power, retention, opening):
    low, high = opening
    slope, intercept = Q(1), Q(0)
    lines = [(slope, intercept)]
    for p in power:
        slope *= retention
        intercept = retention * intercept + (1-retention) * p*p
        lines.append((slope, intercept))
    envelope = upper(lines)
    points = {low, high, *(x for x, _, _ in envelope if x is not None and low < x < high)}
    peaks = {x: max(m*x + b for _, m, b in envelope) for x in points}
    slack = [min(peak - m*x - b for x, peak in peaks.items()) for m, b in lines[1:]]
    slack[-1] = Q(0)
    return slack, (slope*low + intercept, slope*high + intercept)


def constraints(recorded, delta, retention, incoming, slack):
    carry, linear, square = incoming, Q(0), Q(0)
    rows = []
    for p, v, cap in zip(recorded, delta, slack, strict=True):
        carry *= retention
        linear = retention * linear + (1-retention) * 2*p*v
        square = retention * square + (1-retention) * v*v
        rows.append((carry - cap, linear, square))
    return rows


def value(coefficients, fraction):
    c, b, a = coefficients
    return c + fraction*(b + a*fraction)


def limit(rows, grid):
    def feasible(n):
        x = Q(n, grid)
        return all(value(r, x) <= 0 for r in rows)

    lo, hi = 0, grid
    while lo < hi:
        middle = (lo + hi + 1) // 2
        if feasible(middle):
            lo = middle
        else:
            hi = middle - 1
    return lo


def event_peak(recorded, delta, event, fraction):
    return max(recorded[h] + fraction * delta[h] for h in event)


def optimum(recorded, delta, event, upper_fraction, grid):
    lo, hi = 0, upper_fraction
    while lo < hi:
        m = (lo + hi) // 2
        if event_peak(recorded, delta, event, Q(m, grid)) <= event_peak(recorded, delta, event, Q(m+1, grid)):
            hi = m
        else:
            lo = m+1
    return lo
