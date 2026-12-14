"""Common early deadlines and exact service status under fixed site caps."""

from fractions import Fraction as Q
from math import ceil

from frontier import flow, least, model


def advance(jobs, seconds, rate):
    modified = [job._replace(end=job.end - seconds) for job in jobs]
    return modified if all(0 < job.energy_ws <= rate * (job.end - job.start) for job in modified) else None


def headroom(reference, factor):
    extra = ceil(reference * Q(factor))
    return {"symmetric_reference": (reference, reference), "before_only": (extra, reference),
            "after_only": (reference, extra), "both_sides": (extra, extra)}


def minimum_event(day, event, caps):
    pre, post = caps
    phases, subsets = model(day, event)
    value = least(subsets, 1, (pre, None, post))
    if value is None:
        if flow(day, phases, (pre, day.high, post)):
            raise ValueError("Missing feeder infeasibility certificate")
    elif not flow(day, phases, (pre, value, post)):
        raise ValueError("Missing full service witness at the exact event cap")
    return value


def reserve_at_most(eligible, maximum):
    if not eligible(0):
        return None
    if eligible(maximum):
        return maximum
    lo, hi = 0, maximum
    while hi - lo > 1:
        probe = (lo + hi) // 2
        if eligible(probe):
            lo = probe
        else:
            hi = probe
    return lo
