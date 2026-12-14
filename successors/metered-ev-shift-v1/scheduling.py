"""Continuous exact minimax charging on disjoint service windows."""

from collections import defaultdict
from fractions import Fraction as Q
from itertools import groupby
from typing import NamedTuple

from source import require


class Session(NamedTuple):
    first: int
    last: int
    deadline: int
    energy: Q
    rate: Q


def windows(ev, extra):
    runs = [list(indices) for positive,indices in groupby(range(len(ev)),key=lambda i: ev[i]>0) if positive]
    jobs = []
    for i, core in enumerate(runs):
        first,last = core[0],core[-1]
        future = runs[i+1][0] if i+1<len(runs) else len(ev)
        jobs.append(Session(first,last,min(last+1+extra,future),
                            sum(ev[k] for k in core),max(ev[k] for k in core)))
    return jobs


def minimum_cap(background, powers, energy):
    """Find the earliest point where summed available headroom reaches energy."""
    if energy <= 0:
        return Q(0)
    events = defaultdict(int)
    for value,power in zip(background,powers,strict=True):
        if power>0:
            events[value] += 1
            events[value+power] -= 1
    require(events and sum(powers)>=energy, 'retained schedule supplies enough headroom')
    before = min(events)
    total = Q(0)
    slope = 0
    for point,change in sorted(events.items()):
        next_total = total+slope*(point-before)
        if next_total>=energy:
            require(slope>0, 'positive left slope at first feasible cap')
            return before+(energy-total)/slope
        total,before = next_total,point
        slope += change
    raise ValueError('unattainable energy in declared window')


def summarize_load(load, event):
    post = load[max(event)+1:]
    return {'event_peak_kW': max(load[t] for t in event), 'day_peak_kW': max(load),
            'post_peak_kW': max(post), 'post_energy_kWh': sum(post)}


def solve(background, ev, jobs, event, evening):
    event_cap = None
    if evening:
        event_cap = max(background[i] for i in event)
        for first,_,deadline,energy,rate in jobs:
            slots = range(first,deadline)
            inside = [background[k] for k in slots if k in event]
            remaining = energy-(len(slots)-len(inside))*rate
            event_cap = max(event_cap,minimum_cap(inside,[rate]*len(inside),remaining))
    den = []
    day_cap = max(background)
    for first,_,deadline,energy,rate in jobs:
        basis = background[first:deadline]
        powers = [min(rate,max(Q(0),event_cap-background[i]))
                  if evening and i in event else rate for i in range(first,deadline)]
        den.append(powers)
        day_cap = max(day_cap,minimum_cap(basis,powers,energy))
    schedule = [Q(0)]*len(ev)
    for (first,_,deadline,energy,_),powers in zip(jobs,den,strict=True):
        slots = range(first,deadline)
        headroom = {i:min(v,max(Q(0),day_cap-background[i])) for i,v in zip(slots,powers,strict=True)}
        for i in slots:
            schedule[i] = min(ev[i],headroom[i])
        remaining = energy-sum(schedule[i] for i in slots)
        for i in slots:
            added = min(remaining,headroom[i]-schedule[i])
            schedule[i] += added
            remaining -= added
        require(remaining == 0, 'every original session kWh assigned')
    metrics = summarize_load([b+u for b,u in zip(background,schedule,strict=True)],event)
    require(metrics['day_peak_kW'] == day_cap and (not evening or metrics['event_peak_kW']==event_cap),
            'attaining peak witness')
    metrics['shifted_ev_kWh'] = sum(max(Q(0),old-new) for old,new in zip(ev,schedule,strict=True))
    return {'metrics':metrics,'schedule_kWh':schedule}
