"""Integral flow witnesses for minimum event power."""

from collections import deque
from typing import NamedTuple


class Obligation(NamedTuple):
    start: int
    end: int
    energy_ws: int


def require(ok, label):
    if not ok:
        raise ValueError(label)


def split(session, event, rate):
    a, b = event
    s, t, energy = session
    left, right = max(s, a), min(t, b)
    require(s < t and left < right and 0 < energy <= (t - s) * rate, "feasible in-event session")
    pre, during, post = left - s, right - left, t - right
    first = max(0, energy - pre * rate)
    last = min(energy, (during + post) * rate)
    out = []
    for remaining in (first, last):
        required = max(0, remaining - post * rate)
        precharge = energy - remaining
        after = remaining - required
        require(0 <= precharge <= pre * rate and 0 <= required <= during * rate
                and 0 <= after <= post * rate and precharge + required + after == energy,
                "equal service under either feasible precharge extreme")
        out.append(Obligation(left, right, required))
    return out


class Network:
    def __init__(self, n):
        self.edges = [[] for _ in range(n)]

    def add(self, left, right, capacity):
        arc = [right, len(self.edges[right]), capacity]
        reverse = [left, len(self.edges[left]), 0]
        self.edges[left].append(arc)
        self.edges[right].append(reverse)
        return arc

    def maximize(self, source, sink, required):
        # Level graphs and current-edge cursors keep each augmentation local.
        delivered = 0
        while delivered < required:
            level = {source: 0}
            queue = deque([source])
            while queue:
                parent = queue.popleft()
                for child, _, spare in self.edges[parent]:
                    if spare and child not in level:
                        level[child] = level[parent] + 1
                        queue.append(child)
            if sink not in level:
                return delivered, level.keys()
            cursor = [0] * len(self.edges)

            def send(node, need):
                if node == sink:
                    return need
                arcs = self.edges[node]
                while cursor[node] < len(arcs):
                    arc = arcs[cursor[node]]
                    child, reverse, spare = arc
                    if spare and level.get(child) == level[node] + 1:
                        delta = send(child, min(need, spare))
                        if delta:
                            arc[2] -= delta
                            self.edges[child][reverse][2] += delta
                            return delta
                    cursor[node] += 1
                return 0

            while delivered < required:
                delta = send(source, required - delivered)
                if not delta:
                    break
                delivered += delta
        return delivered, ()


def flow(jobs, slices, rate, limit, target, certify=False):
    offset = len(jobs) + 1
    sink = offset + len(slices)
    graph = Network(sink + 1)
    caps = [(b - a) * limit for a, b in slices]
    for j, cap in enumerate(caps):
        graph.add(offset + j, sink, cap)
    job_arcs = []
    for i, job in enumerate(jobs, 1):
        graph.add(0, i, job.energy_ws)
        arcs = []
        for j, (a, b) in enumerate(slices):
            if job.start <= a < b <= job.end:
                initial = rate * (b - a)
                arcs.append((j, initial, graph.add(i, offset + j, initial)))
        job_arcs.append(arcs)
    delivered, reachable = graph.maximize(0, sink, target)
    if certify and delivered == target:
        totals = [0] * len(slices)
        for job, arcs in zip(jobs, job_arcs, strict=True):
            allocations = [(j, initial - arc[2]) for j, initial, arc in arcs]
            require(all(0 <= initial - arc[2] <= initial for _, initial, arc in arcs)
                    and sum(q for _, q in allocations) == job.energy_ws, "feasible per-session event witness")
            for j, q in allocations:
                totals[j] += q
        require(all(q <= cap for q, cap in zip(totals, caps, strict=True)), "event plateau witness")
    elif certify:
        inside = [(a, b) for j, (a, b) in enumerate(slices) if offset + j in reachable]
        covered = sum(b - a for a, b in inside)
        must = sum(max(0, job.energy_ws - rate * (
            job.end - job.start - sum(max(0, min(job.end, b) - max(job.start, a)) for a, b in inside)))
                   for job in jobs)
        require(must > covered * limit, "independent overloaded subset cut")
    return delivered == target


def peak(rows, event, rate):
    jobs = [row for row in rows if row.energy_ws]
    if not jobs:
        return 0, 0
    total = sum(row.energy_ws for row in jobs)
    knots = sorted({*event, *(t for row in jobs for t in (row.start, row.end))})
    slices = tuple(zip(knots, knots[1:]))
    before, after = event
    low, high = (total - 1) // (after - before), len(jobs) * rate
    while high - low > 1:
        middle = (low + high) // 2
        if flow(jobs, slices, rate, middle, total):
            high = middle
        else:
            low = middle
    require(flow(jobs, slices, rate, high, total, certify=True)
            and not flow(jobs, slices, rate, high - 1, total, certify=True),
            "integer-watt bracket around continuous minimum")
    return total, high
