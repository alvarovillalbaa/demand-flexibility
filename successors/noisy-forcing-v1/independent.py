"""Direct heat-interval sweep with independent lattice and COP arithmetic."""
from fractions import Fraction as Q

import record

base = record.old.module('_noisy_forcing_independent_kernel',record.old.PARENT/'independent.py')
ResourceLimit = base.ResourceLimit


class Engine(base.Engine):
    def __init__(self,card,bits):
        super().__init__(card)
        precision = 1<<bits
        lo,hi = base.signed_decay()
        decay = (Q((lo*precision).__floor__(),precision),Q((hi*precision).__ceil__(),precision))
        self.coeff,self.bits = base.coefficients(decay,self.H),bits

    def heat(self,targets,row,cap,step,signal,fraction):
        record.need(fraction >= 0 and signal in (record.OUTDOOR,record.GAIN),'valid independent observation')
        oh = Q(row['outdoor_halfwidth_K'])
        gh = Q(row['internal_halfwidth_kw'])
        low,high = Q(row['outdoor_c'])-oh,Q(row['outdoor_c'])+oh
        gain_upper = Q(row['internal_kw'])+gh
        bottom = self.H*(self.target-high)-gain_upper
        heat_outdoor,heat_gain = self.H*(high-low),2*gh
        reported_heat = heat_outdoor if signal == record.OUTDOOR else heat_gain
        window = min(reported_heat,reported_heat*fraction)
        sweep = reported_heat-window
        hidden = heat_outdoor+heat_gain-sweep
        reduced = base.erosion(targets,Q(0),hidden)
        cold_choices = self.maximum_index(low,cap,step)
        cold = base.actions(reduced,step,cold_choices)
        if signal == record.GAIN or len(cold) <= 1:
            return base.erosion(cold,bottom,bottom+sweep)
        furthest = high-window/self.H
        region = {'outdoor_c':(low+furthest)/2,'outdoor_halfwidth_K':(furthest-low)/2}
        result = None
        for a,b,last in self.regions(region,cap,step):
            lo = self.H*(self.target-b)-gain_upper-window
            hi = self.H*(self.target-a)-gain_upper-window
            current = base.erosion(base.actions(reduced,step,last),lo,hi)
            result = current if result is None else base.meet(result,current)
            if not result:
                return []
        return result

    def restrict(self,states,epsilon,node,inner):
        return base.grid(base.meet(states,self.service(epsilon,node)),self.bits,inner)

    def state(self,following,row,cap,step,channel,fraction,inner,error):
        if not following:
            return []
        if channel is None:
            return self.predecessor(following,self.coeff,row,cap,step,False,inner,error,self.bits)[0]
        n = self.coeff['nu_mid']
        spread = max(abs(v-n) for v in self.coeff['nu'])
        padding = spread*max(map(abs,self.domain))+n*error if inner else Q(0)
        target = base.scale_target(following,self.coeff['gamma'],inner,padding)
        heat = self.heat(target,row,cap,step,channel,fraction)
        if inner:
            raw = base.erosion([(a/n,b/n) for a,b in heat],-error,error)
        else:
            raw = base.canonical((min(a/x for x in self.coeff['nu']),max(b/x for x in self.coeff['nu'])) for a,b in heat)
        return base.grid(base.meet(raw,[self.domain]),self.bits,inner)
