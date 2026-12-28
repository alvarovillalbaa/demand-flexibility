"""Reserve modeled recovery power, with exact relaxation for known service."""

from collections import defaultdict
from fractions import Fraction as Q

from frontier import least, model
from online import execute, flow_schedule, residual_jobs


def planning_caps(jobs, now, peak, event, rate, caps, fraction, owner, network, size):
    if not jobs:
        return caps[0], peak, caps[2]
    if any(j.energy_ws > rate * (j.end - j.start) for j in jobs):
        return caps
    day = owner.Day(jobs, event, rate, network, size)
    _, pieces = model(day, event)
    needed = least(pieces, 2, (caps[0], caps[1], None))
    if needed is None or needed > caps[2]:
        return caps
    target = caps[2] if now >= event[1] else caps[2] * (1 - fraction)
    recovery = max(target, needed)
    minimum = least(pieces, 1, (caps[0], None, recovery))
    if minimum is None or minimum > caps[1]:
        raise ValueError("Exact recovery relaxation must retain known-service feasibility")
    return caps[0], max(peak, minimum), recovery


def guarded(jobs, event, rate, caps, fraction, owner, network, size):
    if fraction == 0:
        row = execute(jobs, event, rate, caps, "event_aware_replan", owner, network, size)
        return row | {"guard_decisions": []}
    ordered = sorted(jobs, key=lambda j: (j.start, j.end, j.energy_ws))
    arrivals = defaultdict(list)
    for key, job in enumerate(ordered):
        arrivals[job.start].append((key, job))
    ticks = sorted({event[1], *arrivals})
    revealed, remaining, trace, choices = {}, {}, [], []
    pending, peak = [], Q(0)

    def commit(stop):
        nonlocal peak
        for a, b, powers in pending:
            last = min(b, stop)
            if a < last:
                trace.append((a, last, powers))
                for key, p in powers.items():
                    remaining[key] -= p * (last - a)
                if event[0] <= a < event[1]:
                    peak = max(peak, sum(powers.values()))

    for now in ticks:
        commit(now)
        for k, job in arrivals.get(now, []):
            revealed[k], remaining[k] = job, job.energy_ws
        active = sorted(((k, job, remaining[k]) for k, job in revealed.items() if job.end > now and remaining[k] > 0),
                        key=lambda x: (x[1].end, x[0]))
        jobs_now = residual_jobs(active, now)
        planned = planning_caps(jobs_now, now, peak, event, rate, caps, fraction, owner, network, size)
        choices.append((now, tuple(active), peak, planned))
        pending = flow_schedule([(k, job) for (k, _, _), job in zip(active, jobs_now, strict=True)], event, rate, planned, network)
    commit(86400)
    return {"trace": trace, "guard_decisions": choices, "job_order": ordered,
            "energy_shortfall_ws": sum(remaining.values()), "event_peak_W": peak}


def choose(totals, fractions):
    return min(fractions, key=lambda f: (*totals[f], f))
