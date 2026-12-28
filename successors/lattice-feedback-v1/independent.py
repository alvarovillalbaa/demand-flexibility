"""Independent set arithmetic and direct electrical-action checks.

No primary numerical or study module is imported. The written set recursion,
rational primitives and source model are shared, rather than a formal proof.
"""
from bisect import bisect_left
from fractions import Fraction as Q
from functools import lru_cache


class ResourceLimit(ArithmeticError):
    pass


def canonical(pieces):
    events = {}
    for left, right in pieces:
        left, right = Q(left), Q(right)
        if left > right:
            continue
        events.setdefault(left, [0, 0])[0] += 1
        events.setdefault(right, [0, 0])[1] += 1
    result, depth, start = [], 0, None
    for point, (opened, closed) in sorted(events.items()):
        if depth == 0 and opened:
            start = point
        depth += opened-closed
        assert depth >= 0
        if depth == 0:
            result.append((start, point))
    assert depth == 0
    if len(result) > 65536:
        raise ResourceLimit('kernel component limit')
    return result


def meet(left, right):
    ends = [pair[1] for pair in right]
    result = []
    for lo, hi in left:
        at = bisect_left(ends, lo)
        while at < len(right) and right[at][0] <= hi:
            result.append((max(lo, right[at][0]), min(hi, right[at][1])))
            at += 1
    return canonical(result)


def contained(left, right):
    ends = [pair[1] for pair in right]
    for lo, hi in left:
        at = bisect_left(ends, hi)
        if at == len(right) or not right[at][0] <= lo <= hi <= right[at][1]:
            return False
    return True


def member(pieces, value):
    return contained([(value, value)], pieces)


def erosion(pieces, shift_lo, shift_hi):
    assert shift_lo <= shift_hi
    width = shift_hi-shift_lo
    return canonical((lo+shift_hi, hi+shift_lo) for lo, hi in pieces if hi-lo >= width)


def actions(pieces, quantum, last, limit=1000000):
    assert quantum > 0 and type(last) is int and last >= 0
    raw, emitted = [], 0
    for lo, hi in pieces:
        if hi-lo >= quantum:
            emitted += 1
            raw.append((lo-last*quantum, hi))
        else:
            emitted += last+1
            if emitted > limit:
                raise ResourceLimit('translated interval limit')
            raw += [(lo-index*quantum, hi-index*quantum) for index in range(last+1)]
    return canonical(raw)


def grid(pieces, bits, inner):
    scale = 2**bits
    if inner:
        return canonical((Q(-((-lo*scale).__floor__()), scale), Q((hi*scale).__floor__(), scale)) for lo, hi in pieces)
    return canonical((Q((lo*scale).__floor__(), scale), Q(-((-hi*scale).__floor__()), scale)) for lo, hi in pieces)


def signed_decay(bits=192):
    term = total = Q(1)
    for index in range(1, 129):
        term = -term/(100*index)
        total += term
    lower = total-term/(100*129)
    scale = 2**bits
    return Q((lower*scale).__floor__(), scale), Q(-((-total*scale).__floor__()), scale)


def coefficients(alpha, H, midpoint=None):
    assert 0 < alpha[0] <= alpha[1] < 1 and H > 0
    gamma = ((1-alpha[1])/H, (1-alpha[0])/H)
    nu = (alpha[0]*H/(1-alpha[0]), alpha[1]*H/(1-alpha[1]))
    return {'decay': tuple(alpha), 'gamma': gamma, 'nu': nu,
            'nu_mid': sum(nu)/2 if midpoint is None else midpoint}


def scale_target(pieces, gamma, inner, padding):
    rows = []
    for lo, hi in pieces:
        first, second = [lo/gamma[0], lo/gamma[1]], [hi/gamma[0], hi/gamma[1]]
        rows.append((max(first)+padding, min(second)-padding) if inner else (min(first), max(second)))
    return canonical(rows)


class Engine:
    def __init__(self, card):
        self.card = card
        self.x = tuple(map(Q, card['cop_source_c']))
        self.y = tuple(map(Q, card['cop_at_supply']))
        assert all(a < b for a, b in zip(self.x, self.x[1:]))
        assert min(self.y) > 0 and all(a <= b for a, b in zip(self.y, self.y[1:]))
        self.control, self.active = Q(card['control_kw']), Q(card['active_aux_kw'])
        self.hp, self.backup = Q(card['hp_max_kw']), Q(card['backup_max_kw'])
        self.maximum_heat = min(self.hp+self.backup,
                                Q(card['flow_max_kg_s'])*Q(card['water_cp_kj_kg_K'])*(Q(card['supply_c'])-Q(card['return_c'])))
        self.H, self.target = Q(card['H_kw_K']), Q(card['checkpoint_temperature_c'])
        self.domain = (Q(card['temperature_min_c'])-self.target, Q(card['temperature_max_c'])-self.target)

    @lru_cache(maxsize=32768)
    def cop(self, outdoor):
        assert self.x[0] <= outdoor <= self.x[-1]
        at = max(0, bisect_left(self.x, outdoor)-1)
        assert at+1 < len(self.x)
        t = (outdoor-self.x[at])/(self.x[at+1]-self.x[at])
        return (1-t)*self.y[at]+t*self.y[at+1]

    def power(self, outdoor, heat):
        assert heat >= 0
        if heat == 0:
            return self.control
        pump = min(heat, self.hp)
        return self.control+self.active+pump/self.cop(outdoor)+(heat-pump)

    @lru_cache(maxsize=32768)
    def maximum_index(self, outdoor, cap, quantum):
        assert cap >= self.control and quantum > 0
        lo, hi = 0, (self.maximum_heat/quantum).__floor__()+1
        while lo+1 < hi:
            middle = (lo+hi)//2
            if self.power(outdoor, middle*quantum) <= cap:
                lo = middle
            else:
                hi = middle
        return lo

    def threshold(self, heat, cap):
        budget = cap-self.control-self.active-max(Q(0), heat-self.hp)
        assert 0 < heat <= self.maximum_heat and budget > 0
        required = min(heat, self.hp)/budget
        if required <= self.y[0]:
            return self.x[0]
        for index in range(len(self.x)-1):
            y0, y1 = self.y[index:index+2]
            if y0 < y1 and y0 <= required <= y1:
                root = self.x[index]+(required-y0)*(self.x[index+1]-self.x[index])/(y1-y0)
                assert self.power(root, heat) == cap
                return root
        raise AssertionError('source action threshold not in COP domain')

    def regions(self, row, cap, quantum):
        middle, half = Q(row['outdoor_c']), Q(row['outdoor_halfwidth_K'])
        left, right = middle-half, middle+half
        if left == right:
            return [(left, right, self.maximum_index(left, cap, quantum))]
        first, last = [self.maximum_index(o, cap, quantum) for o in [left, right]]
        cuts = {left, right}
        for index in range(first+1, last+1):
            point = self.threshold(index*quantum, cap)
            assert left <= point <= right
            cuts.add(point)
        values = sorted(cuts)
        return [(a, b, self.maximum_index((a+b)/2, cap, quantum)) for a, b in zip(values, values[1:])]

    def hold_bounds(self, row, left, right):
        gain, half = Q(row['internal_kw']), Q(row['internal_halfwidth_kw'])
        return self.H*(self.target-right)-(gain+half), self.H*(self.target-left)-(gain-half)

    def heat_predecessor(self, pieces, row, cap, quantum, common):
        if not pieces:
            return [], {'connected_shortcut': False, 'outdoor_regions': 0}
        o, w = Q(row['outdoor_c']), Q(row['outdoor_halfwidth_K'])
        low, high = self.hold_bounds(row, o-w, o+w)
        cold = self.maximum_index(o-w, cap, quantum)
        if common:
            return actions(erosion(pieces, low, high), quantum, cold), {
                'connected_shortcut': False, 'outdoor_regions': 1}
        expanded = actions(pieces, quantum, cold)
        if len(expanded) == 1:
            return erosion(expanded, low, high), {'connected_shortcut': True, 'outdoor_regions': 1}
        regions = self.regions(row, cap, quantum)
        accepted = None
        for left, right, last in regions:
            bounds = self.hold_bounds(row, left, right)
            region_set = erosion(actions(pieces, quantum, last), *bounds)
            accepted = region_set if accepted is None else meet(accepted, region_set)
            if not accepted:
                break
        return accepted, {'connected_shortcut': False, 'outdoor_regions': len(regions)}

    def service(self, epsilon, node):
        if node in self.card['checkpoint_indices']:
            return [(max(self.domain[0], -epsilon), min(self.domain[1], epsilon))]
        return [self.domain]

    def predecessor(self, following, coeff, row, cap, quantum, common, inner, error, bits):
        n = coeff['nu_mid']
        max_state = max(map(abs, self.domain))
        padding = (max(abs(value-n) for value in coeff['nu'])*max_state+n*error) if inner else Q(0)
        scaled = scale_target(following, coeff['gamma'], inner, padding)
        heat, stats = self.heat_predecessor(scaled, row, cap, quantum, common)
        if inner:
            raw = erosion([(lo/n, hi/n) for lo, hi in heat], -error, error)
        else:
            raw = canonical((min(lo/value for value in coeff['nu']), max(hi/value for value in coeff['nu'])) for lo, hi in heat)
        return grid(meet(raw, [self.domain]), bits, inner), stats


def common_at(mode, quarter):
    assert mode in ['observe_current', 'commit_event_heat', 'commit_all_heat']
    return mode == 'commit_all_heat' or mode == 'commit_event_heat' and quarter in range(72, 80)
