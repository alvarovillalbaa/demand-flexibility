"""Certify charging peaks with site-wide and per-session limits."""

from collections import Counter


class Day:
    def __init__(self, jobs, event, rate, network, audit_max_jobs):
        self.jobs = tuple(jobs)
        self.rate = rate
        self.network = network
        self.total = sum(j.energy_ws for j in jobs)
        self.high = len(jobs) * rate
        knots = sorted(set(event) | {t for j in jobs for t in (j.start, j.end)})
        self.slices = tuple(zip(knots, knots[1:]))
        self.lengths = tuple(b - a for a, b in self.slices)
        self.event = tuple(event[0] <= a and b <= event[1] for a, b in self.slices)
        self.active = tuple(tuple(j for j, (a, b) in enumerate(self.slices)
                                  if i.start <= a and b <= i.end) for i in jobs)
        self.counts = Counter()
        self.subsets = self.job_subsets() if len(jobs) <= audit_max_jobs else None
        if not self.total or any(not 0 < j.energy_ws <= rate * (j.end - j.start) for j in jobs):
            raise ValueError("positive obligations within individual headroom")

    def job_subsets(self):
        masks = [sum(1 << i for i, active in enumerate(self.active) if j in active)
                 for j in range(len(self.slices))]
        return [(sum(job.energy_ws for i, job in enumerate(self.jobs) if mask & (1 << i)),
                 tuple((mask & a).bit_count() * self.rate for a in masks))
                for mask in range(1, 1 << len(self.jobs))]

    def feasible(self, event_cap, outside_cap, certify=False):
        if min(event_cap, outside_cap) < 0:
            raise ValueError("nonnegative feeder capacities")
        powers = tuple(event_cap if active else outside_cap for active in self.event)
        caps = [p * d for p, d in zip(powers, self.lengths, strict=True)]
        offset = len(self.jobs) + 1
        sink = offset + len(caps)
        graph = self.network(sink + 1)
        for j, cap in enumerate(caps):
            graph.add(offset + j, sink, cap)
        edges = []
        for i, (job, active) in enumerate(zip(self.jobs, self.active, strict=True), 1):
            graph.add(0, i, job.energy_ws)
            arcs = []
            for j in active:
                capacity = self.rate * self.lengths[j]
                arcs.append((j, capacity, graph.add(i, offset + j, capacity)))
            edges.append(arcs)
        received, cut = graph.maximize(0, sink, self.total)
        ok = received == self.total
        if certify:
            if ok:
                self.witness(edges, caps)
                self.counts["verified_witnesses"] += 1
            else:
                self.overload([j for j in range(len(caps)) if offset + j in cut], caps)
                self.counts["verified_strict_cuts"] += 1
            if self.subsets is not None:
                other = all(needed <= sum(min(p, q) * d for p, q, d in zip(powers, max_rates, self.lengths, strict=True))
                            for needed, max_rates in self.subsets)
                if other != ok:
                    raise ValueError("independent job-subset feasibility mismatch")
                self.counts["exhaustive_job_subset_certificates"] += 1
            else:
                self.counts["above_job_subset_audit_limit"] += 1
        return ok

    def witness(self, edges, caps):
        total = [0] * len(caps)
        for row, arcs in zip(self.jobs, edges, strict=True):
            delivered = 0
            for j, maximum, arc in arcs:
                q = maximum - arc[2]
                if not 0 <= q <= maximum:
                    raise ValueError("session rate witness")
                total[j] += q
                delivered += q
            if delivered != row.energy_ws:
                raise ValueError("complete session service witness")
        if any(x > y for x, y in zip(total, caps, strict=True)):
            raise ValueError("shared site cap witness")

    def overload(self, inside, caps):
        forced = 0
        for job in self.jobs:
            seconds = sum(max(0, min(job.end, self.slices[j][1]) - max(job.start, self.slices[j][0]))
                          for j in inside)
            forced += max(0, job.energy_ws - (job.end - job.start - seconds) * self.rate)
        if forced <= sum(caps[j] for j in inside):
            raise ValueError("strict overloaded slice subset")

    def least(self, placement, upper):
        low = -1
        high = upper
        if not self.feasible(*placement(high)):
            if not self.feasible(*placement(high), certify=True):
                return None
            raise ValueError("inconsistent infeasibility")
        while high - low > 1:
            v = (low + high) // 2
            if self.feasible(*placement(v)):
                high = v
            else:
                low = v
        if not self.feasible(*placement(high), certify=True):
            raise ValueError("feasible bound absent")
        if high > 0 and self.feasible(*placement(high - 1), certify=True):
            raise ValueError("lower integer-watt obstruction absent")
        return high


def tradeoff(day, headroom):
    ref = day.least(lambda v: (v, v), day.high)
    free = day.least(lambda v: (v, day.high), ref)
    same = day.least(lambda v: (v, ref), ref)
    extra = (ref * headroom.numerator + headroom.denominator - 1) // headroom.denominator
    more = day.least(lambda v: (v, extra), ref)
    outside = day.least(lambda v: (0, v), day.high)
    if not (0 <= free <= more <= same <= ref) or (outside is None) != (free > 0):
        raise ValueError("ordered event requirements and independent zero certificates")
    if outside is not None and ((outside <= ref) != (same == 0) or (outside <= extra) != (more == 0)):
        raise ValueError("direct and inverse zero-event comparisons agree")
    return {"reference_W": ref, "free_outside_event_W": free, "reference_outside_event_W": same,
            "headroom_outside_event_W": more, "required_outside_for_zero_W": outside}
