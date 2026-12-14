"""Exact causal execution under site charging caps."""

from fractions import Fraction as Q
from itertools import groupby, pairwise

from frontier import bucket, least, model


def residual_jobs(active, now):
    return [job._replace(start=now, energy_ws=energy) for _, job, energy in active]


def required_peak(jobs, event, rate, caps, owner, network, size):
    if not jobs:
        return Q(0)
    if any(job.energy_ws > rate * (job.end - job.start) for job in jobs):
        return None
    day = owner.Day(jobs, event, rate, network, size)
    _, subsets = model(day, event)
    needed = least(subsets, 1, (caps[0], None, caps[2]))
    return needed if needed is not None and needed <= caps[1] else None


def flow_schedule(jobs, event, rate, caps, network):
    knots = sorted({*event, *(x for _, job in jobs for x in (job.start, job.end))})
    slices = list(pairwise(knots))
    first, sink = len(jobs) + 1, len(jobs) + 1 + len(slices)
    graph = network(sink + 1)
    arcs = [[] for _ in slices]
    for j, (a, b) in enumerate(slices):
        graph.add(first + j, sink, caps[bucket((a, b), event)] * (b - a))
    for i, (key, job) in enumerate(jobs, 1):
        graph.add(0, i, job.energy_ws)
        for j, (a, b) in enumerate(slices):
            if job.start <= a < b <= job.end:
                arcs[j].append((key, graph.add(i, first + j, rate * (b - a))))
    graph.maximize(0, sink, sum(job.energy_ws for _, job in jobs))
    return [(a, b, {k: Q(rate) - arc[2] / Q(b - a) for k, arc in row if arc[2] < rate * (b - a)})
            for (a, b), row in zip(slices, arcs, strict=True) if any(arc[2] < rate * (b - a) for _, arc in row)]


def eager_schedule(active, event, rate, caps, now):
    remaining = {k: e for k, _, e in active}
    result = []
    while True:
        open_jobs = [(k, job) for k, job, _ in active if remaining[k] > 0 and job.end > now]
        if not open_jobs:
            return result
        end = min([job.end for _, job in open_jobs] + [x for x in event if x > now])
        budget = caps[bucket((now, end), event)]
        rates = {}
        for key, _ in open_jobs:
            power = min(rate, budget)
            if power:
                rates[key] = power
                budget -= power
        if rates:
            end = min(end, *(now + remaining[k] / Q(p) for k, p in rates.items()))
            result.append((now, end, rates))
            for k, p in rates.items():
                remaining[k] -= p * (end - now)
        now = end


def execute(jobs, event, rate, caps, policy, owner, network, size):
    remaining, revealed, trace, decisions = {}, {}, [], []
    pending, peak = [], Q(0)

    def commit(stop):
        nonlocal peak
        for a, b, powers in pending:
            end = min(b, stop)
            if end <= a:
                continue
            trace.append((a, end, powers))
            for key, power in powers.items():
                remaining[key] -= power * (end - a)
            if event[0] <= a < event[1]:
                peak = max(peak, sum(powers.values()))

    ordered = sorted(jobs, key=lambda job: (job.start, job.end, job.energy_ws))
    for now, batch in groupby(enumerate(ordered), key=lambda pair: pair[1].start):
        commit(now)
        for k, job in batch:
            revealed[k], remaining[k] = job, job.energy_ws
        active = [(k, job, remaining[k]) for k, job in revealed.items() if job.end > now and remaining[k] > 0]
        active.sort(key=lambda item: (item[1].end, item[0]))
        if policy == "eager_earliest_deadline":
            pending = eager_schedule(active, event, rate, caps, now)
        else:
            jobs_now = residual_jobs(active, now)
            needed = required_peak(jobs_now, event, rate, caps, owner, network, size)
            cap = caps[1] if needed is None else max(needed, peak)
            pending = flow_schedule([(k, job) for (k, _, _), job in zip(active, jobs_now, strict=True)],
                                    event, rate, (caps[0], cap, caps[2]), network)
            decisions.append((now, tuple(active), peak, needed, cap))
    commit(86400)
    return {"trace": trace, "decisions": decisions, "job_order": ordered,
            "energy_shortfall_ws": sum(remaining.values()), "event_peak_W": peak}
