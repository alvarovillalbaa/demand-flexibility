"""Exact hold-class feasibility and algebraic exponential normal forms."""
from fractions import Fraction as Q


def cop(card,o):
    x=list(map(Q,card['cop_source_c']));y=list(map(Q,card['cop_at_supply']))
    if not x[0]<=o<=x[-1]:raise ValueError('COP extrapolation')
    i=next(i for i in range(len(x)-1) if o<=x[i+1]);return y[i]+(y[i+1]-y[i])*(o-x[i])/(x[i+1]-x[i])


def electricity(card,o,q):
    c=cop(card,o);hp,backup=Q(card['hp_max_kw']),Q(card['backup_max_kw'])
    flow_limit=Q(card['flow_max_kg_s'])*Q(card['water_cp_kj_kg_K'])*(Q(card['supply_c'])-Q(card['return_c']))
    if not 0<=q<=min(hp+backup,flow_limit):return None
    if q==0:return Q(card['control_kw'])
    return Q(card['control_kw'])+Q(card['active_aux_kw'])+min(q,hp)/c+max(Q(0),q-hp)


def hold_profile(card,forcing):
    rows=[];H=Q(card['H_kw_K']);target=Q(card['checkpoint_temperature_c'])
    hpmax=Q(card['hp_max_kw'])+Q(card['backup_max_kw']);flowmax=Q(card['flow_max_kg_s'])*Q(card['water_cp_kj_kg_K'])*(Q(card['supply_c'])-Q(card['return_c']))
    for r in forcing['rows']:
        o,wo,g,wg=[Q(r[k]) for k in ['outdoor_c','outdoor_halfwidth_K','internal_kw','internal_halfwidth_kw']]
        if min(wo,wg)<0:raise ValueError('nonnegative forcing radii')
        lo,hi=o-wo,o+wo;gl,gh=g-wg,g+wg;cop(card,lo);cop(card,hi)
        qmin=H*(target-hi)-gh;qmax=H*(target-lo)-gl
        rows.append({'profile_id':forcing['case_id'],'index':r['index'],'outdoor_low_c':lo,'outdoor_high_c':hi,'gain_low_kw':gl,'gain_high_kw':gh,
            'forcing_width_kw':H*(hi-lo)+(gh-gl),'required_heat_min_kw':qmin,'required_heat_max_kw':qmax,
            'heat_hold_possible':qmin>=0 and qmax<=min(hpmax,flowmax),'cold_corner_electric_kw':electricity(card,lo,qmax)})
    return rows


def role(case,rows,which,inp):
    cap=case['parent_cap_upper_kw'] if which=='capped' else inp['baseline_cap_kw'];epsilon=Q(case['epsilon_c'])
    answer={'case_id':case['case_id'],'profile_id':case['profile_id'],'mode':case['mode'],'epsilon_c':case['epsilon_c'],'role':which,'parent_status':case['parent_status'],
        'event_cap_kw':cap,'information_conflict_indices':[],'physical_hold_failure_indices':[],'electric_cap_failure_indices':[],'first_obstruction':None,'status':None}
    if cap is None:return dict(answer,status='PARENT_ROLE_UNAVAILABLE')
    if epsilon>0:return dict(answer,status='NOT_APPLICABLE_POSITIVE_BAND')
    if epsilon<0 or case['mode'] not in ['observe_current','commit_event_heat','commit_all_heat']:raise ValueError('source service/mode')
    event0,event1=inp['event_indices'];witnesses=[]
    for r in rows:
        j=r['index'];P=Q(cap) if event0<=j<event1 else Q(inp['baseline_cap_kw'])
        committed=case['mode']=='commit_all_heat' or case['mode']=='commit_event_heat' and event0<=j<event1
        if committed and r['forcing_width_kw']>0:
            answer['information_conflict_indices'].append(j);witnesses.append({'index':j,'type':'INFORMATION_CONFLICT','two_corner_required_heat_kw':[r['required_heat_max_kw'],r['required_heat_min_kw']]})
        if not r['heat_hold_possible']:
            answer['physical_hold_failure_indices'].append(j);witnesses.append({'index':j,'type':'PHYSICAL_HOLD_FAILURE','required_heat_interval_kw':[r['required_heat_min_kw'],r['required_heat_max_kw']]})
        power=r['cold_corner_electric_kw']
        if power is not None and power>P:
            answer['electric_cap_failure_indices'].append(j);witnesses.append({'index':j,'type':'ELECTRIC_CAP_FAILURE','required_kw':power,'allowed_kw':P,'excess_kw':power-P})
    answer['first_obstruction']=witnesses[0] if witnesses else None
    answer['status']='IMPOSSIBLE_RATIONAL_EXACT_RECOVERY' if witnesses else 'EXACT_HOLD_ADMITTED'
    return answer


def normal_form(trial,rate):
    durations=list(map(Q,trial['durations_h']));r=list(map(Q,trial['equilibrium_offsets_K']));rate=Q(rate)
    if not durations or len(durations)!=len(r) or min(durations)<=0 or rate<=0:raise ValueError('positive rational durations/loss')
    total=sum(durations);terms=[{'exponent':-rate*total,'coefficient':-r[0]}];remaining=total
    for j in range(len(r)-1):
        remaining-=durations[j];terms.append({'exponent':-rate*remaining,'coefficient':r[j]-r[j+1]})
    terms.append({'exponent':Q(0),'coefficient':r[-1]})
    assert len({t['exponent'] for t in terms})==len(terms)
    zero=all(t['coefficient']==0 for t in terms);assert zero==all(x==0 for x in r)
    return {'id':trial['id'],'durations_h':trial['durations_h'],'equilibrium_offsets_K':trial['equilibrium_offsets_K'],'exponential_terms':terms,
        'nonzero_coefficients':sum(t['coefficient']!=0 for t in terms),'exact_recovery_by_independence':zero,'quantitative_error_lower_bound_claimed':False}


def surrogate(a0):
    a0=Q(a0);x=Q(1,100);term=Q(1);lower=term
    for k in range(1,61):term*=x/k;lower+=term
    tail=term*x/61/(1-x/62);a_lo,a_hi=1/(lower+tail),1/lower
    if 1+a0-2*a_hi<=0:raise ValueError('monotone error polynomial interval')
    bounds=[(1-a_lo)*(a_lo-a0),(1-a_hi)*(a_hi-a0)]
    assert bounds[0]>0 or bounds[1]<0
    return {'surrogate_decay':a0,'true_decay_interval':[a_lo,a_hi],'surrogate_endpoint_error_exact':Q(0),'true_endpoint_error_K':bounds,
        'analytic_exact_recovery':False,'symbolic_real_final_offset_can_cancel':True,'physical_decoder_implementation_claimed':False}
