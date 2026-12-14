"""Direct hidden-width erosion and audited electrical threshold geometry."""
from fractions import Fraction as Q

import record

old = record.module('_feedback_independent', record.PARENT/'independent.py')
ResourceLimit = old.ResourceLimit


class Engine(old.Engine):
    def __init__(self, card, bits):
        super().__init__(card)
        signed = old.signed_decay()
        scale = 1 << bits
        decay = Q((signed[0]*scale).__floor__(), scale), Q((signed[1]*scale).__ceil__(), scale)
        self.coeff, self.bits = old.coefficients(decay, self.H), bits

    def partial(self, pieces, row, cap, step, channel):
        cold = Q(row['outdoor_c']) - Q(row['outdoor_halfwidth_K'])
        warm = Q(row['outdoor_c']) + Q(row['outdoor_halfwidth_K'])
        g_hi = Q(row['internal_kw']) + Q(row['internal_halfwidth_kw'])
        base = self.H*(self.target-warm)-g_hi
        width_o, width_g = self.H*(warm-cold), 2*Q(row['internal_halfwidth_kw'])
        cold_actions = self.maximum_index(cold, cap, step)
        if channel == record.GAIN:
            common_actions = old.actions(old.erosion(pieces, 0, width_o), step, cold_actions)
            return old.erosion(common_actions, base, base+width_g)
        assert channel == record.OUTDOOR
        eroded = old.erosion(pieces, 0, width_g)
        expanded = old.actions(eroded, step, cold_actions)
        if len(expanded) <= 1:
            return old.erosion(expanded, base, base+width_o)
        accepted = None
        for left, right, count in self.regions(row, cap, step):
            trial = old.erosion(old.actions(eroded, step, count), self.H*(self.target-right)-g_hi,
                                self.H*(self.target-left)-g_hi)
            accepted = trial if accepted is None else old.meet(accepted, trial)
            if not accepted:
                break
        return accepted

    def state(self, following, row, cap, step, channel, inner, error):
        if channel is None:
            return self.predecessor(following, self.coeff, row, cap, step, False, inner, error, self.bits)[0]
        mid = self.coeff['nu_mid']
        spread = max(abs(n-mid) for n in self.coeff['nu'])
        padding = spread*max(map(abs, self.domain)) + mid*error if inner else Q(0)
        pieces = old.scale_target(following, self.coeff['gamma'], inner, padding)
        heat = self.partial(pieces, row, cap, step, channel)
        if inner:
            states = old.erosion([(lo/mid, hi/mid) for lo, hi in heat], -error, error)
        else:
            states = old.canonical((min(lo/n for n in self.coeff['nu']), max(hi/n for n in self.coeff['nu']))
                                   for lo, hi in heat)
        return old.grid(old.meet(states, [self.domain]), self.bits, inner)

    def restrict(self, states, epsilon, node, inner):
        return old.grid(old.meet(states, self.service(epsilon, node)), self.bits, inner)
