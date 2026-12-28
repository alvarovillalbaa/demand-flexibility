"""Use maximal posterior windows and the accepted observed-forcing kernel."""
from fractions import Fraction as Q

import record

full = record.old.module('_noisy_forcing_original_kernel',record.old.PARENT/'kernel.py')
ResourceLimit = full.ResourceLimit


def heat_set(target,card,row,cap,step,channel,fraction):
    record.need(fraction >= 0,'nonnegative forcing-report error')
    if not target:
        return []
    H = Q(card['H_kw_K'])
    outdoor,gain = Q(row['outdoor_c']),Q(row['internal_kw'])
    wo,wg = 2*Q(row['outdoor_halfwidth_K']),2*Q(row['internal_halfwidth_kw'])
    lost = min(fraction,Q(1))
    if channel == record.OUTDOOR:
        window = lost*wo
        hidden = wg+H*window
        transformed = {**row,'outdoor_c':outdoor-window/2,'outdoor_halfwidth_K':(wo-window)/2,
                       'internal_kw':gain+wg/2+H*window,'internal_halfwidth_kw':Q(0)}
    else:
        record.need(channel == record.GAIN,'selected forcing signal')
        window = lost*wg
        hidden = H*wo+window
        transformed = {**row,'outdoor_c':outdoor-wo/2,'outdoor_halfwidth_K':Q(0),
                       'internal_kw':gain+window/2+H*wo,'internal_halfwidth_kw':(wg-window)/2}
    eroded = full.erode_shifts(target,Q(0),hidden)
    return full.predecessor_heat_coordinate(eroded,card,transformed,cap,step,False)[0]


class Engine:
    def __init__(self,card,bits):
        self.card,self.bits = card,bits
        self.coeff = full.coefficients(full.decay(bits),Q(card['H_kw_K']))
        self.domain = full.service(card,Q(1),0)[0]

    def restrict(self,states,epsilon,node,inner):
        return full.rounded(full.intersect(states,full.service(self.card,epsilon,node)),self.bits,inner)

    def state(self,following,row,cap,step,channel,fraction,inner,error):
        if not following:
            return []
        if channel is None:
            return full.state_predecessor(following,self.coeff,self.card,row,cap,step,False,inner,error,self.bits)[0]
        nlo,nhi = self.coeff['nu']
        mid = self.coeff['nu_mid']
        padding = (nhi-nlo)/2*max(map(abs,self.domain))+mid*error if inner else Q(0)
        scaled = full.scaled_target(following,self.coeff['gamma'],inner,padding)
        heat = heat_set(scaled,self.card,row,cap,step,channel,fraction)
        if inner:
            states = full.erode_shifts([(lo/mid,hi/mid) for lo,hi in heat],-error,error)
        else:
            states = full.union((min(lo/nlo,lo/nhi),max(hi/nlo,hi/nhi)) for lo,hi in heat)
        return full.rounded(full.intersect(states,[self.domain]),self.bits,inner)

    def select(self,following,row,cap,step,channel,fraction,state_report,state_error,forcing_report):
        cold,warm = [Q(row['outdoor_c'])+s*Q(row['outdoor_halfwidth_K']) for s in (-1,1)]
        glo,ghi = [Q(row['internal_kw'])+s*Q(row['internal_halfwidth_kw']) for s in (-1,1)]
        error = record.channel_error(row,fraction,channel)
        if channel == record.OUTDOOR:
            cold,warm = max(cold,forcing_report-error),min(warm,forcing_report+error)
        else:
            glo,ghi = max(glo,forcing_report-error),min(ghi,forcing_report+error)
        record.need(cold <= warm and glo <= ghi,'forcing report has empty posterior')
        record.need(step > 0 and state_error >= 0 and self.domain[0]-state_error <= state_report <=
                    self.domain[1]+state_error,'valid state report and heat quantum')
        H,target = Q(self.card['H_kw_K']),Q(self.card['checkpoint_temperature_c'])
        hold_lo,hold_hi = H*(target-warm)-ghi,H*(target-cold)-glo
        nlo,nhi = self.coeff['nu']
        mid = self.coeff['nu_mid']
        margin = (nhi-nlo)/2*max(map(abs,self.domain))+mid*state_error
        limit = (full.physical_heat_limit(self.card,cold,cap)/step).__floor__()
        z = mid*state_report
        for lo,hi in full.scaled_target(following,self.coeff['gamma'],True,margin):
            first = max(0,((lo+hold_hi-z)/step).__ceil__())
            last = min(limit,((hi+hold_lo-z)/step).__floor__())
            if first <= last:
                return first*step
        raise ValueError('no lattice action covers this report posterior')
