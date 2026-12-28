"""Find the exact lower bound on shortfall along a frozen charging prefix."""

from fractions import Fraction as Q
from itertools import pairwise


def rows_for(jobs, trace, event, caps, horizon):
    boundaries = {0, horizon, *event, *(x for j in jobs for x in (j.start, j.end)),
                  *(x for a, b, _ in trace for x in (a, b))}
    executed = iter(trace)
    current = next(executed, None)
    for a, b in pairwise(sorted(boundaries)):
        while current is not None and current[1] <= a:
            current = next(executed, None)
        powers = current[2] if current is not None and current[0] <= a else {}
        cap = caps[(a >= event[0]) + (a >= event[1])]
        live = sum(1 << i for i, j in enumerate(jobs) if j.start <= a < j.end)
        yield a, b, cap, live, powers


def measure(jobs, trace, event, rate, caps, horizon):
    cells = list(rows_for(jobs, trace, event, caps, horizon))
    paths = []
    for mask in range(1, 1 << len(jobs)):
        ids = [i for i in range(len(jobs)) if mask >> i & 1]
        capacities = [min(cap, rate * (mask & live).bit_count()) for _, _, cap, live, _ in cells]
        initial = sum(jobs[i].energy_ws for i in ids) - sum(
            p * (b - a) for p, (a, b, *_) in zip(capacities, cells, strict=True))
        slopes = [p - sum(powers.get(i, 0) for i in ids)
                  for p, (_, _, _, _, powers) in zip(capacities, cells, strict=True)]
        paths.append((max(jobs[i].start for i in ids), initial, slopes))

    first = visible = None
    baseline = max([0, *(start for _, start, _ in paths)])
    checkpoints = {t: Q(0) for t in (*event, horizon)}
    for last_arrival, gap, slopes in paths:
        for slope, (a, b, *_) in zip(slopes, cells, strict=True):
            end = gap + (b - a) * slope
            if end > baseline >= gap and slope > 0:
                t = a + Q(baseline - gap, slope)
                first = t if first is None else min(first, t)
                revealed = max(t, last_arrival)
                visible = revealed if visible is None else min(visible, revealed)
            if b in checkpoints:
                checkpoints[b] = max(checkpoints[b], end)
            gap = end

    return {"initial_ws": baseline, "event_start_ws": checkpoints[event[0]], "event_end_ws": checkpoints[event[1]],
            "terminal_ws": checkpoints[horizon], "first_growth_s": first, "first_arrived_only_growth_s": visible}
