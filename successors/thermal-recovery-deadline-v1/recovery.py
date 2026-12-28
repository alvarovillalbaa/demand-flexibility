"""Exact continuous store and electrical-cap bounds at a fixed service target."""

from fractions import Fraction as Q
from typing import NamedTuple


class Hour(NamedTuple):
    heat: Q
    cop: Q
    power_floor: Q
    power_ceiling: Q


class Store(NamedTuple):
    retention: Q
    charge_eff: Q
    discharge_eff: Q
    capacity: Q
    idle: Q
    active: Q


def stock_increment(delta, store):
    return delta * store.charge_eff if delta >= 0 else delta / store.discharge_eff


def heat_ceiling(hour, cap, store):
    return min(hour.power_ceiling, max(Q(0), (cap - store.active) * hour.cop))


def power_of(heat, hour, store):
    return store.active + heat / hour.cop if heat else store.idle


def reachable(feed, hours, origin_caps, store, opening, target):
    layers = [(opening, opening)]
    last_full = 0
    for i, (hour, base) in enumerate(zip(hours, origin_caps, strict=True)):
        floor = stock_increment(hour.power_floor - hour.heat, store)
        ceiling = stock_increment(heat_ceiling(hour, base + feed, store) - hour.heat, store)
        lo, hi = layers[-1]
        lo = max(Q(0), store.retention * lo + floor)
        hi = store.retention * hi + ceiling
        needed = target if i + 1 == len(hours) else Q(0)
        if hi < needed:
            return None, (last_full, i + 1, needed)
        if hi >= store.capacity:
            last_full, hi = i + 1, store.capacity
        layers.append((lo, hi))
    if layers[-1][0] > target:
        raise ValueError("minimum reachable stock remains above the target")
    return layers, None


def interval_slack(cap, hours, bases, store, opening, witness):
    start, end, required = witness
    balance = opening if start == 0 else store.capacity
    for row, base in zip(hours[start:end], bases[start:end], strict=True):
        max_heat = heat_ceiling(row, cap + base, store)
        balance = store.retention * balance + stock_increment(max_heat - row.heat, store)
    return balance - required


def recover(layers, cap, hours, bases, store, target):
    state = [target]
    actions = []
    for (lo, hi), row, base in zip(reversed(layers[:-1]), reversed(hours), reversed(bases), strict=True):
        maximum = stock_increment(heat_ceiling(row, cap + base, store) - row.heat, store)
        minimum = stock_increment(row.power_floor - row.heat, store)
        desired = state[-1]
        previous = max(lo, (desired - maximum) / store.retention)
        if not previous <= min(hi, (desired - minimum) / store.retention):
            raise ValueError("exact stock predecessor does not intersect reachable set")
        change = desired - store.retention * previous
        delta = change / store.charge_eff if change >= 0 else change * store.discharge_eff
        actions.append(row.heat + delta)
        state.append(previous)
    return list(reversed(state)), list(reversed(actions))


def minimum(hours, bases, store, opening, target):
    lower = [power_of(hour.power_floor, hour, store) - base for hour, base in zip(hours, bases, strict=True)]
    floor = max(Q(0), *lower)
    high = max(floor, *(power_of(h.power_ceiling, h, store) - p for h, p in zip(hours, bases, strict=True)))
    layers, obstruction = reachable(floor, hours, bases, store, opening, target)
    cap = floor
    certificate = {"kind": "nonnegative"} if floor == 0 else {"kind": "local_power", "hour": lower.index(floor)}
    if obstruction is not None:
        knots = {floor, high}
        for row, base in zip(hours, bases, strict=True):
            for heat in (0, row.heat, row.power_ceiling):
                knee = store.active + heat / row.cop - base
                if floor < knee < high:
                    knots.add(knee)
        grid = sorted(knots)
        a, b = 0, len(grid) - 1
        if reachable(high, hours, bases, store, opening, target)[1] is not None:
            raise ValueError("full plant heat cannot recover the target")
        while b - a > 1:
            mid = (a + b) // 2
            if reachable(grid[mid], hours, bases, store, opening, target)[1] is None:
                b = mid
            else:
                a = mid
        cap, right = grid[a], grid[b]
        while True:
            layers, obstruction = reachable(cap, hours, bases, store, opening, target)
            if obstruction is None:
                break
            below = interval_slack(cap, hours, bases, store, opening, obstruction)
            above = interval_slack(right, hours, bases, store, opening, obstruction)
            if not below < 0 <= above:
                raise ValueError("necessary stock cut has a root in the affine bracket")
            cap += (right - cap) * (-below) / (above - below)
            start, end, required = obstruction
            certificate = {"kind": "stock_interval", "start": start, "end": end, "required_kWh_th": required}
    state, heat = recover(layers, cap, hours, bases, store, target)
    return {"minimum_kW": cap, "certificate": certificate, "store_path_kWh_th": state, "produced_heat_kW": heat,
            "electrical_path_kW": [power_of(q, h, store) for q, h in zip(heat, hours, strict=True)]}
