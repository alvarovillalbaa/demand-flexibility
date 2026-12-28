"""Partial forcing in the original heat-coordinate and decoder calculus."""
from fractions import Fraction as Q

import record

full = record.module('_feedback_kernel', record.PARENT/'kernel.py')
ResourceLimit = full.ResourceLimit


def heat_set(target, card, row, cap, step, channel):
    if channel is None:
        return full.predecessor_heat_coordinate(target, card, row, cap, step, False)[0]
    if channel == record.OUTDOOR:
        hidden = 2*Q(row['internal_halfwidth_kw'])
        visible_row = {**row, 'internal_kw': Q(row['internal_kw']) + hidden/2, 'internal_halfwidth_kw': Q(0)}
    else:
        assert channel == record.GAIN
        hidden = 2*Q(card['H_kw_K'])*Q(row['outdoor_halfwidth_K'])
        cold = Q(row['outdoor_c']) - Q(row['outdoor_halfwidth_K'])
        visible_row = {**row, 'outdoor_c': cold, 'outdoor_halfwidth_K': Q(0), 'internal_kw': Q(row['internal_kw'])+hidden}
    eroded = full.erode_shifts(target, Q(0), hidden)
    return full.predecessor_heat_coordinate(eroded, card, visible_row, cap, step, False)[0]


class Engine:
    def __init__(self, card, bits):
        self.card, self.bits = card, bits
        self.coeff = full.coefficients(full.decay(bits), Q(card['H_kw_K']))
        self.domain = full.service(card, Q(1), 0)[0]

    def state(self, following, row, cap, step, channel, inner, error):
        if channel is None:
            return full.state_predecessor(following, self.coeff, self.card, row, cap, step, False, inner, error, self.bits)[0]
        nlo, nhi = self.coeff['nu']
        mid = self.coeff['nu_mid']
        margin = (nhi-nlo)/2*max(map(abs, self.domain))+mid*error if inner else Q(0)
        scaled = full.scaled_target(following, self.coeff['gamma'], inner, margin)
        heat = heat_set(scaled, self.card, row, cap, step, channel)
        if inner:
            states = full.erode_shifts([(lo/mid, hi/mid) for lo, hi in heat], -error, error)
        else:
            states = full.union((min(lo/nlo, lo/nhi), max(hi/nlo, hi/nhi)) for lo, hi in heat)
        return full.rounded(full.intersect(states, [self.domain]), self.bits, inner)

    def restrict(self, states, epsilon, node, inner):
        return full.rounded(full.intersect(states, full.service(self.card, epsilon, node)), self.bits, inner)

    def maximum_index(self, outdoor, cap, step):
        return (full.physical_heat_limit(self.card, outdoor, cap)/step).__floor__()

    def select(self, following, row, cap, step, channel, report, error, value):
        """Hypothetical selector for one registered partially observed quarter."""
        cold = Q(row['outdoor_c']) - Q(row['outdoor_halfwidth_K'])
        warm = Q(row['outdoor_c']) + Q(row['outdoor_halfwidth_K'])
        g_lo = Q(row['internal_kw']) - Q(row['internal_halfwidth_kw'])
        g_hi = Q(row['internal_kw']) + Q(row['internal_halfwidth_kw'])
        if step <= 0 or error < 0 or not self.domain[0]-error <= report <= self.domain[1]+error:
            raise ValueError('invalid heat lattice or state report')
        if channel == record.OUTDOOR and cold <= value <= warm:
            action_outdoor, a, b, x, y = value, value, value, g_lo, g_hi
        elif channel == record.GAIN and g_lo <= value <= g_hi:
            action_outdoor, a, b, x, y = cold, cold, warm, value, value
        else:
            raise ValueError('revealed signal outside its declared interval')
        H, target = Q(self.card['H_kw_K']), Q(self.card['checkpoint_temperature_c'])
        low, high = H*(target-b)-y, H*(target-a)-x
        nlo, nhi = self.coeff['nu']
        mid = self.coeff['nu_mid']
        margin = (nhi-nlo)/2*max(map(abs, self.domain))+mid*error
        z = mid*report
        for lo, hi in full.scaled_target(following, self.coeff['gamma'], True, margin):
            start = max(0, ((lo+high-z)/step).__ceil__())
            end = min(self.maximum_index(action_outdoor, cap, step), ((hi+low-z)/step).__floor__())
            if start <= end:
                return start*step
        raise ValueError('no lattice action certifies the whole hidden interval')
