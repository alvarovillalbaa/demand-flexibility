"""Finite lattice residual extrema and directed scalar RC reachability."""
from fractions import Fraction as F
import hashlib
import record


def cop(card,o):
    xs=list(map(F,card['cop_source_c']));ys=list(map(F,card['cop_at_supply']))
    if not xs[0]<=o<=xs[-1]:raise ValueError('COP domain')
    for i in range(len(xs)-1):
        if o<=xs[i+1]:return ys[i]+(o-xs[i])*(ys[i+1]-ys[i])/(xs[i+1]-xs[i])
    raise ValueError('COP interval')


def heat_ceiling(card,outdoor,cap):
    cap=F(cap);standby=F(card['control_kw']);aux=F(card['active_aux_kw'])
    if cap<standby:raise ValueError('standby cap unsupported')
    budget=cap-standby-aux
    if budget<=0:return F(0)
    c=cop(card,outdoor);hp=F(card['hp_max_kw']);backup=F(card['backup_max_kw'])
    thermal=budget*c if budget<=hp/c else hp+budget-hp/c
    flow=F(card['flow_max_kg_s'])*F(card['water_cp_kj_kg_K'])*(F(card['supply_c'])-F(card['return_c']))
    return min(thermal,hp+backup,flow)


def quantize(x,step,m):
    if step<=0 or type(m) is not int or m<0:raise ValueError('heat lattice domain')
    return step*min(m,max(0,(x/step+F(1,2)).__floor__()))


def residual(a,b,step,m,committed):
    if a>b:raise ValueError('ordered hold interval')
    if committed:
        q=quantize((a+b)/2,step,m)
        return (q-b,q-a),q
    ra=quantize(a,step,m)-a;rb=quantize(b,step,m)-b
    lo,hi=min(ra,rb),max(ra,rb)
    first=max(0,(a/step-F(1,2)).__floor__()+1)
    last=min(m-1,(b/step-F(1,2)).__floor__())
    if first<=last:lo=min(lo,-step/2)
    first=max(0,(a/step-F(1,2)).__ceil__())
    if first<=last:hi=max(hi,step/2)
    return (lo,hi),None


def decay():
    x=F(1,100);total=term=F(1)
    for n in range(1,65):term*=x/n;total+=term
    tail=term*x/65/(1-x/66);s=1<<128
    return F((s/(total+tail)).__floor__(),s),F((s/total).__ceil__(),s)


def evolve(endpoint,r,a,bits=128):
    values=[d*x+(1-d)*r for x in endpoint for d in a];s=1<<bits
    return F((min(values)*s).__floor__(),s),F((max(values)*s).__ceil__(),s)


def gate(lo,hi,bounds):
    l,u=bounds
    if lo[0]>=l and hi[1]<=u:return 'CERTIFIED_POLICY'
    if lo[1]<l or hi[0]>u:return 'REFUTED_POLICY'
    return 'UNRESOLVED_ARITHMETIC'


def role(case,forcing,card,which,quantum,a):
    step=F(quantum);cap=case['parent_cap_upper_kw'] if which=='capped' else '13'
    result={'case_id':case['case_id'],'profile_id':case['profile_id'],'mode':case['mode'],'epsilon_c':case['epsilon_c'],
        'parent_status':case['parent_status'],'role':which,'heat_quantum_kw':quantum,'event_cap_kw':cap,
        'quarters':0,'tape_sha256':None,'checkpoint_boxes':[],'first_refutation':None,'first_unresolved':None,
        'node_status_counts':{},'status':'PARENT_ROLE_UNAVAILABLE'}
    if cap is None:return result
    low=high=(F(0),F(0));h=hashlib.sha256();counts={s:0 for s in ['CERTIFIED_POLICY','REFUTED_POLICY','UNRESOLVED_ARITHMETIC']}
    H=F(card['H_kw_K']);target=F(card['checkpoint_temperature_c']);eps=F(case['epsilon_c'])
    for r in forcing['rows']:
        j=r['index'];P=F(cap) if 72<=j<80 else F(13)
        o,w,g,z=[F(r[k]) for k in ['outdoor_c','outdoor_halfwidth_K','internal_kw','internal_halfwidth_kw']]
        qmin=H*(target-o-w)-g-z;qmax=H*(target-o+w)-g+z
        ceiling=heat_ceiling(card,o-w,P);m=(ceiling/step).__floor__()
        committed=case['mode']=='commit_all_heat' or case['mode']=='commit_event_heat' and 72<=j<80
        error,fixed=residual(qmin,qmax,step,m,committed)
        low=evolve(low,error[0]/H,a);high=evolve(high,error[1]/H,a)
        bounds=[F(card['temperature_min_c'])-target,F(card['temperature_max_c'])-target]
        if j+1 in card['checkpoint_indices']:bounds=[max(bounds[0],-eps),min(bounds[1],eps)]
        status=gate(low,high,bounds);counts[status]+=1
        row={'quarter':j,'cap_kw':P,'heat_ceiling_kw':ceiling,'lattice_max_index':m,'committed':committed,
             'hold_heat_range_kw':[qmin,qmax],'fixed_command_kw':fixed,'heat_error_range_kw':error,
             'minimum_deviation_K':low,'maximum_deviation_K':high,'service_bounds_K':bounds,'status':status}
        h.update(record.encoded(row))
        if status=='REFUTED_POLICY' and result['first_refutation'] is None:result['first_refutation']=row
        if status=='UNRESOLVED_ARITHMETIC' and result['first_unresolved'] is None:result['first_unresolved']=row
        if j+1 in card['checkpoint_indices']:result['checkpoint_boxes'].append({'node':j+1,'minimum_deviation_K':low,'maximum_deviation_K':high,'service_bounds_K':bounds,'status':status})
    result.update(quarters=192,tape_sha256=h.hexdigest(),node_status_counts=counts,
        status='REFUTED_POLICY' if counts['REFUTED_POLICY'] else 'UNRESOLVED_ARITHMETIC' if counts['UNRESOLVED_ARITHMETIC'] else 'CERTIFIED_POLICY')
    return result
