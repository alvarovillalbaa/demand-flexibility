"""Two-report heat predecessors on continuous rectangular posterior windows."""

from fractions import Fraction as Q

from joint_source import need, primary, independent

full = primary.full
base = independent.base


def widths(row, ratios):
    outdoor,gain = (2*Q(row[k]) for k in ('outdoor_halfwidth_K','internal_halfwidth_kw'))
    a,b = ratios
    need(0<=a<=1 and 0<=b<=1 and outdoor>=0 and gain>=0,'bounded report windows')
    return outdoor,gain,a*outdoor,b*gain


def mapped_heat(target,card,row,cap,step,ratios):
    wo,wg,ao,ag = widths(row,ratios)
    H = Q(card['H_kw_K'])
    converted = {**row,'outdoor_c':Q(row['outdoor_c'])-ao/2,'outdoor_halfwidth_K':(wo-ao)/2,
                 'internal_kw':Q(row['internal_kw'])+H*ao+ag/2,'internal_halfwidth_kw':(wg-ag)/2}
    robust = full.erode_shifts(target,Q(0),H*ao+ag)
    return full.predecessor_heat_coordinate(robust,card,converted,cap,step,False)[0]


class Primary(primary.Engine):
    def state(self,following,row,cap,step,channel,ratios,inner,error):
        if channel is None or not following:
            return super().state(following,row,cap,step,None,Q(0),inner,error)
        nlo,nhi = self.coeff['nu']
        mid = self.coeff['nu_mid']
        padding = (nhi-nlo)/2*max(map(abs,self.domain))+mid*error if inner else Q(0)
        scaled = full.scaled_target(following,self.coeff['gamma'],inner,padding)
        heat = mapped_heat(scaled,self.card,row,cap,step,ratios)
        if inner:
            raw = full.erode_shifts([(lo/mid,hi/mid) for lo,hi in heat],-error,error)
        else:
            raw = full.union((min(lo/nlo,lo/nhi),max(hi/nlo,hi/nhi)) for lo,hi in heat)
        return full.rounded(full.intersect(raw,[self.domain]),self.bits,inner)


class Independent(independent.Engine):
    def heat(self,targets,row,cap,step,channel,ratios):
        wo,wg,ao,ag = widths(row,ratios)
        cold = Q(row['outdoor_c'])-wo/2
        warm_report_start = cold+wo-ao
        gain_low = Q(row['internal_kw'])-wg/2
        gain_high = gain_low+wg
        reduced = base.erosion(targets,Q(0),self.H*ao+ag)
        if not reduced:
            return []
        # Each cold-edge interval has one lattice cap. The two-dimensional
        # report rectangle maps onto the complete interval of lower holds.
        region = {'outdoor_c':(cold+warm_report_start)/2,
                  'outdoor_halfwidth_K':(warm_report_start-cold)/2}
        result = None
        for left,right,index in self.regions(region,cap,step):
            minimum_hold = self.H*(self.target-right-ao)-gain_high
            maximum_hold = self.H*(self.target-left-ao)-gain_low-ag
            portion = base.erosion(base.actions(reduced,step,index),minimum_hold,maximum_hold)
            result = portion if result is None else base.meet(result,portion)
            if not result:
                return []
        return result


def projected_cold_edge(outdoor_hi,outdoor_width,heat_width,ratio,hold_offset):
    return outdoor_hi-outdoor_width*(ratio+min(1-ratio,hold_offset/heat_width))
