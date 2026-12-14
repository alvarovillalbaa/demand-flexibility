"""Exact feasible evening and post-event peaks under a whole-day cap."""

from fractions import Fraction as Q
from itertools import pairwise

from scheduling import minimum_cap, summarize_load
from source import require


def room(background, rate, cap):
    return min(rate, max(Q(0), cap - background))


def capacity(slots, rate, cap):
    return sum(room(background, rate, cap) for background in slots)


def partition(background, jobs, event):
    return [
        (
            job,
            tuple(background[i] for i in range(job.first, min(job.deadline, event[0]))),
            tuple(background[i] for i in range(job.first, job.deadline) if i in event),
            tuple(background[i] for i in range(max(job.first, event[-1] + 1), job.deadline)),
        )
        for job in jobs
    ]


def feasible(services, day_cap, event_cap, post_cap):
    return all(
        capacity(pre, job.rate, day_cap)
        + capacity(inside, job.rate, event_cap)
        + capacity(after, job.rate, post_cap) >= job.energy
        for job, pre, inside, after in services
    )


def intervals(lower, upper, extra_points, services, phase):
    points = {lower, upper, *extra_points}
    for service in services:
        job = service[0]
        for background in service[phase]:
            points.update(k for k in (background, background + job.rate) if lower < k < upper)
    return list(pairwise(sorted(points))) or [(lower, upper)]


def affine(slots, rate, lo, hi):
    left = capacity(slots, rate, lo)
    slope = (capacity(slots, rate, hi) - left) / (hi - lo) if hi > lo else Q(0)
    return slope, left - slope * lo


def clip(vertices, a, b, c):
    """Keep vertices and edge intersections satisfying a*x + b*y + c >= 0."""
    kept = []
    for left, right in zip(vertices, vertices[1:] + vertices[:1], strict=True):
        lx, ly = left
        rx, ry = right
        f_left = a * lx + b * ly + c
        f_right = a * rx + b * ry + c
        if f_left >= 0:
            kept.append(left)
        if f_left * f_right < 0:
            step = f_left / (f_left - f_right)
            kept.append((lx + step * (rx - lx), ly + step * (ry - ly)))
    return list(dict.fromkeys(kept))


def cells(services, day_cap, event_domain, post_domain, recorded_post):
    event_intervals = intervals(*event_domain, (), services, 2)
    post_intervals = intervals(*post_domain, (recorded_post,), services, 3)
    polygons = []
    for left, right in event_intervals:
        for bottom, top in post_intervals:
            vertices = list(dict.fromkeys([
                (left, bottom), (right, bottom), (right, top), (left, top)
            ]))
            for job, pre, inside, after in services:
                a, event_offset = affine(inside, job.rate, left, right)
                b, post_offset = affine(after, job.rate, bottom, top)
                c = event_offset + post_offset + capacity(pre, job.rate, day_cap) - job.energy
                vertices = clip(vertices, a, b, c)
                if not vertices:
                    break
            if vertices:
                require(all(feasible(services, day_cap, x, y) for x, y in vertices),
                        'direct headroom checks every cell vertex')
                polygons.append(vertices)
    return polygons, len(event_intervals) * len(post_intervals)


def scalar_optimum(services, day_cap, event_floor, post_floor, post_limit):
    """Independently invert one cap at a time using the inherited exact solver."""
    event_cap = event_floor
    for job, pre, inside, after in services:
        unmet = job.energy - capacity(pre, job.rate, day_cap) - capacity(after, job.rate, post_limit)
        event_cap = max(event_cap, minimum_cap(inside, [job.rate] * len(inside), unmet))
    post_cap = post_floor
    for job, pre, inside, after in services:
        unmet = job.energy - capacity(pre, job.rate, day_cap) - capacity(inside, job.rate, event_cap)
        post_cap = max(post_cap, minimum_cap(after, [job.rate] * len(after), unmet))
    require(post_cap <= post_limit, 'scalar optimum respects the post-event limit')
    return event_cap, post_cap


def witness(background, ev, jobs, event, day_cap, peaks):
    event_cap, post_cap = peaks
    schedule = [Q(0)] * len(ev)
    for job in jobs:
        slots = range(job.first, job.deadline)
        headroom = {}
        for i in slots:
            cap = day_cap if i < event[0] else event_cap if i in event else post_cap
            headroom[i] = room(background[i], job.rate, cap)
            schedule[i] = min(ev[i], headroom[i])
        remaining = job.energy - sum(schedule[i] for i in slots)
        require(remaining >= 0, 'retained session input is at most its energy')
        for i in slots:
            added = min(remaining, headroom[i] - schedule[i])
            schedule[i] += added
            remaining -= added
        require(remaining == 0, 'witness assigns every original session kWh')
    require(sum(ev) == sum(schedule), 'conserved daily EV AC input')
    metrics = summarize_load([b + u for b, u in zip(background, schedule, strict=True)], event)
    require(metrics['day_peak_kW'] <= day_cap
            and (metrics['event_peak_kW'], metrics['post_peak_kW']) == peaks,
            'witness attains both certified peaks under the day cap')
    return {'metrics': metrics, 'schedule_kWh': schedule}


def solve(background, ev, jobs, event, baseline):
    require(tuple(event) == tuple(range(event[0], event[-1] + 1))
            and 0 <= event[0] <= event[-1] < len(ev) - 1, 'contiguous event followed by post-event hours')
    require(all(a.deadline <= b.first for a, b in pairwise(jobs)), 'disjoint session capacity')
    day_cap = baseline['day_peak_kW']
    recorded_event = baseline['event_peak_kW']
    recorded_post = baseline['post_peak_kW']
    event_floor = max(background[i] for i in event)
    post_floor = max(background[event[-1] + 1:])
    services = partition(background, jobs, event)
    require(max(background) <= day_cap and feasible(services, day_cap, recorded_event, recorded_post),
            'recorded peaks admit the original service')
    event_domain = (event_floor, recorded_event)
    post_domain = (post_floor, day_cap)
    polygons, cells_tested = cells(services, day_cap, event_domain, post_domain, recorded_post)
    vertices = {point for polygon in polygons for point in polygon}
    event_first = min(vertices)
    post_guarded = min(point for point in vertices if point[1] <= recorded_post)
    for peaks, post_limit in ((event_first, day_cap), (post_guarded, recorded_post)):
        require(peaks == scalar_optimum(services, day_cap, event_floor, post_floor, post_limit),
                'cell geometry and scalar inversion agree on exactly attained peaks')
    return {
        'event_domain_kW': event_domain,
        'post_domain_kW': post_domain,
        'cells_tested': cells_tested,
        'feasible_cells_kW': polygons,
        'event_first': witness(background, ev, jobs, event, day_cap, event_first),
        'post_guarded': witness(background, ev, jobs, event, day_cap, post_guarded),
    }
