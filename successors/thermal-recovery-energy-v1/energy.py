"""Exact convex relaxations and upper witnesses with literal auxiliary power."""

from bisect import bisect_left
from fractions import Fraction as Q
from heapq import heappop, heappush
from itertools import pairwise

from recovery import heat_ceiling, power_of, stock_increment


def interpolate(vertices, x):
    offset = bisect_left(vertices, (x,))
    if offset < len(vertices) and vertices[offset][0] == x:
        return vertices[offset]
    a, b = vertices[offset-1:offset+1]
    weight = (x-a[0])/(b[0]-a[0])
    return tuple(u+(v-u)*weight for u, v in zip(a, b, strict=True))


def clip(vertices, low, high):
    low, high = max(low, vertices[0][0]), min(high, vertices[-1][0])
    if low > high:
        return []
    if low == high:
        return [interpolate(vertices, low)]
    return [interpolate(vertices, low), *(p for p in vertices if low < p[0] < high), interpolate(vertices, high)]


def cost_curve(row, device, cap, status):
    """Convex action graph with inventory increment in kWh thermal."""
    hi = heat_ceiling(row, cap, device)
    if cap < device.idle or hi < row.power_floor or (status == "1" and hi == 0):
        return []
    if status == "0" or hi == 0:
        return [(stock_increment(-row.heat, device), device.idle)] if row.power_floor == 0 else []
    lo = row.power_floor
    amounts = sorted({lo, hi} | ({row.heat} if lo < row.heat < hi else set()))
    vertices = []
    for q in amounts:
        point = (stock_increment(q-row.heat, device),
                 device.active+q/row.cop if q or status == "1" else device.idle)
        while len(vertices) >= 2:
            a,b = vertices[-2:]
            if (b[1]-a[1])*(point[0]-b[0]) < (point[1]-b[1])*(b[0]-a[0]):
                break
            vertices.pop()
        vertices.append(point)
    return vertices


def advance(states, actions, retention, capacity):
    """Minkowski sum of two convex cost graphs with reconstruction coordinates."""
    a, b = states[0], actions[0]
    out = [(retention*a[0]+b[0], a[1]+b[1], a[0], b[0])]
    steps = []
    for axis, points in enumerate((states, actions)):
        for u, v in pairwise(points):
            divisor = retention if axis == 0 else Q(1)
            dx, dy = v[0]-u[0], v[1]-u[1]
            steps.append((dy/(divisor*dx), axis, dx, dy))
    for _, axis, dx, dy in sorted(steps):
        state, cost, before, flow = out[-1]
        if axis == 0:
            out.append((state+retention*dx, cost+dy, before+dx, flow))
        else:
            out.append((state+dx, cost+dy, before, flow+dx))
    return clip(out, Q(0), capacity)


def relaxation(rows, store, cap, start, target, fixed):
    values = [(start, Q(0))]
    layers, actions = [], []
    for i, row in enumerate(rows):
        curve = cost_curve(row, store, cap, fixed.get(i))
        if not curve:
            return None
        points = advance(values, curve, store.retention, store.capacity)
        if not points:
            return None
        layers.append(points)
        actions.append(curve)
        values = [(x, y) for x, y, _, _ in points]
    if not values[0][0] <= target <= values[-1][0]:
        return None

    cost = interpolate(values, target)[1]
    heat, electrical, gaps = [], [], []
    stock = [target]
    for i in reversed(range(len(rows))):
        _, _, before, increment = interpolate(layers[i], stock[-1])
        h = rows[i].heat + (increment/store.charge_eff if increment >= 0 else increment*store.discharge_eff)
        p = power_of(h, rows[i], store)
        heat.append(h)
        electrical.append(p)
        stock.append(before)
        if i not in fixed:
            gaps.append((p-interpolate(actions[i], increment)[1], i))
    split = max(gaps, default=(Q(0), None))
    return cost, split, {"store_path_kWh_th": stock[::-1], "produced_heat_kW": heat[::-1],
                         "electrical_path_kW": electrical[::-1]}


def enclose(plan, rows, store, cap, start, target, seed):
    upper = sum(seed["electrical_path_kW"])
    witness = seed
    leaves, load, splits = {}, [], {}

    def visit(path, fixed):
        nonlocal upper, witness
        candidate = relaxation(rows, store, cap, start, target, fixed)
        if candidate is None:
            leaves[path] = None
            return
        lower, (gap, hour), trajectory = candidate
        energy = sum(trajectory["electrical_path_kW"])
        if energy < upper:
            upper, witness = energy, trajectory
        leaves[path] = lower
        heappush(load, (lower, path, fixed, gap, hour))

    visit("", {})
    target_width = Q(plan["target_energy_width_kWh"])
    for _ in range(plan["maximum_on_off_splits"]):
        if not load:
            raise ValueError("the archived feasible schedule requires a feasible leaf")
        if upper-load[0][0] <= target_width:
            break
        _, path, fixed, gap, hour = heappop(load)
        if gap <= 0 or hour is None:
            raise ValueError("a positive cost gap requires an undecided on/off mode")
        del leaves[path]
        splits[path] = hour
        for mode in "01":
            visit(path+mode, fixed | {hour: mode})
    lower = load[0][0]
    if not lower <= upper:
        raise ValueError("incorrect relaxation endpoint")
    return {"minimum_electrical_kWh": [lower, upper], "witness": witness, "splits": splits, "leaves": leaves,
            "target_met": upper-lower <= target_width}
