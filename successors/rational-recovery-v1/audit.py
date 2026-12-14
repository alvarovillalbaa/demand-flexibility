"""Independent corner budgets,exponential-polynomial recurrence and bounds."""
import argparse
from collections import Counter
from fractions import Fraction as F
from itertools import product
import record


def cop(card,o):
    nodes=list(map(F,card['cop_source_c']));values=list(map(F,card['cop_at_supply']))
    assert nodes[0]<=o<=nodes[-1]
    i=next(i for i in range(len(nodes)-1) if o<=nodes[i+1]);a,b=nodes[i:i+2]
    return ((b-o)*values[i]+(o-a)*values[i+1])/(b-a)


def heat_budget(card,o,P):
    control,active=F(card['control_kw']),F(card['active_aux_kw']);hp,backup=F(card['hp_max_kw']),F(card['backup_max_kw']);c=cop(card,o)
    if P<control:return None
    B=P-control-active
    if B<=0:return F(0)
    return min(hp,c*B)+min(backup,max(F(0),B-hp/c))


def electric(card,o,q):
    limit=min(F(card['hp_max_kw'])+F(card['backup_max_kw']),F(card['flow_max_kg_s'])*F(card['water_cp_kj_kg_K'])*(F(card['supply_c'])-F(card['return_c'])))
    if not 0<=q<=limit:return None
    if q==0:return F(card['control_kw'])
    hp=min(q,F(card['hp_max_kw']));return F(card['control_kw'])+F(card['active_aux_kw'])+hp/cop(card,o)+(q-hp)


def quarters(card,forcing):
    rows=[];H=F(card['H_kw_K']);T=F(card['checkpoint_temperature_c'])
    for r in forcing['rows']:
        o,g,wo,wg=[F(r[k]) for k in ['outdoor_c','internal_kw','outdoor_halfwidth_K','internal_halfwidth_kw']];lo,hi=o-wo,o+wo;gl,gh=g-wg,g+wg
        corners=[(a,b,H*(T-a)-b) for a,b in product([lo,hi],[gl,gh])];qmin=min(q for a,b,q in corners);qmax=max(q for a,b,q in corners)
        possible=all(electric(card,a,q) is not None for a,b,q in corners);cold=electric(card,lo,qmax)
        if possible:assert cold==max(electric(card,a,q) for a,b,q in corners)
        rows.append({'profile_id':forcing['case_id'],'index':r['index'],'outdoor_low_c':lo,'outdoor_high_c':hi,'gain_low_kw':gl,'gain_high_kw':gh,
            'forcing_width_kw':max(H*a+b for a,b,q in corners)-min(H*a+b for a,b,q in corners),
            'required_heat_min_kw':qmin,'required_heat_max_kw':qmax,'heat_hold_possible':possible,'cold_corner_electric_kw':cold})
    return rows


def classify(case,rows,which,inp,card):
    cap=case['parent_cap_upper_kw'] if which=='capped' else inp['baseline_cap_kw'];eps=F(case['epsilon_c'])
    answer={'case_id':case['case_id'],'profile_id':case['profile_id'],'mode':case['mode'],'epsilon_c':case['epsilon_c'],'role':which,'parent_status':case['parent_status'],
        'event_cap_kw':cap,'information_conflict_indices':[],'physical_hold_failure_indices':[],'electric_cap_failure_indices':[],'first_obstruction':None,'status':None}
    if cap is None:return dict(answer,status='PARENT_ROLE_UNAVAILABLE')
    if eps>0:return dict(answer,status='NOT_APPLICABLE_POSITIVE_BAND')
    witnesses=[]
    for r in rows:
        j=r['index'];in_event=inp['event_indices'][0]<=j<inp['event_indices'][1];P=F(cap) if in_event else F(inp['baseline_cap_kw'])
        blind=case['mode']=='commit_all_heat' or case['mode']=='commit_event_heat' and in_event
        if blind and r['required_heat_max_kw']!=r['required_heat_min_kw']:
            answer['information_conflict_indices'].append(j);witnesses.append({'index':j,'type':'INFORMATION_CONFLICT','two_corner_required_heat_kw':[r['required_heat_max_kw'],r['required_heat_min_kw']]})
        if not r['heat_hold_possible']:
            answer['physical_hold_failure_indices'].append(j);witnesses.append({'index':j,'type':'PHYSICAL_HOLD_FAILURE','required_heat_interval_kw':[r['required_heat_min_kw'],r['required_heat_max_kw']]})
        power=r['cold_corner_electric_kw'];budget=heat_budget(card,r['outdoor_low_c'],P)
        if power is not None:
            bad=budget is None or r['required_heat_max_kw']>budget
            assert bad==(power>P)
            if bad:
                answer['electric_cap_failure_indices'].append(j);witnesses.append({'index':j,'type':'ELECTRIC_CAP_FAILURE','required_kw':power,'allowed_kw':P,'excess_kw':power-P})
    return dict(answer,first_obstruction=witnesses[0] if witnesses else None,status='IMPOSSIBLE_RATIONAL_EXACT_RECOVERY' if witnesses else 'EXACT_HOLD_ADMITTED')


def normal(trial,rate):
    values={F(0):F(0)}
    for duration,offset in zip(trial['durations_h'],trial['equilibrium_offsets_K'],strict=True):
        shift=-rate*F(duration);r=F(offset);new={F(0):r}
        for exponent,coefficient in values.items():new[exponent+shift]=new.get(exponent+shift,F(0))+coefficient
        new[shift]=new.get(shift,F(0))-r;values=new
    terms=[{'exponent':e,'coefficient':c} for e,c in sorted(values.items())];zero=all(c==0 for c in values.values())
    assert zero==all(F(r)==0 for r in trial['equilibrium_offsets_K'])
    return {'id':trial['id'],'durations_h':trial['durations_h'],'equilibrium_offsets_K':trial['equilibrium_offsets_K'],'exponential_terms':terms,
        'nonzero_coefficients':sum(c!=0 for c in values.values()),'exact_recovery_by_independence':zero,'quantitative_error_lower_bound_claimed':False}


def surrogate_control(actual,a0):
    a0=F(a0);x=F(1,100);term=F(1);upper=term
    for k in range(1,101):term*=-x/k;upper+=term
    lower=upper-term*x/101;assert lower<upper
    lo,hi=map(F,actual['true_decay_interval']);assert lo<=lower<=upper<=hi
    assert 1+a0-2*upper>0
    elo,ehi=(1-lower)*(lower-a0),(1-upper)*(upper-a0);stored_lo,stored_hi=map(F,actual['true_endpoint_error_K'])
    assert stored_lo<=elo<=ehi<=stored_hi and (stored_lo>0 or stored_hi<0)
    assert F(actual['surrogate_decay'])==a0 and actual['surrogate_endpoint_error_exact']=='0' and not actual['analytic_exact_recovery']
    assert actual['symbolic_real_final_offset_can_cancel'] and actual['physical_decoder_implementation_claimed'] is False


def verify(study,pin):
    p=record.checked(pin);inp=record.load(record.HERE/'inputs.json');src=record.source();card=src['card'];profiles=[];roles=[];thresholds=[]
    for name,forcing in src['profiles'].items():
        rows=quarters(card,forcing);profiles+=rows;event=[r for r in rows if inp['event_indices'][0]<=r['index']<inp['event_indices'][1]]
        powers=[r['cold_corner_electric_kw'] for r in event];value=None if any(v is None for v in powers) else max(powers)
        thresholds.append({'profile_id':name,'event_hold_power_threshold_kw':value,'maximizing_event_indices':[] if value is None else [r['index'] for r in event if r['cold_corner_electric_kw']==value],
            'all_quarters_heat_hold_possible':all(r['heat_hold_possible'] for r in rows)})
        for case in [r for r in src['cases'] if r['profile_id']==name]:
            for which in inp['roles']:roles.append(classify(case,rows,which,inp,card))
    trials=[normal(t,F(card['H_kw_K'])/F(card['C_kwh_K'])) for t in inp['normal_form_trials']]
    counts={'source_contracts':72,'source_profiles':6,'profile_quarters':len(profiles),'contract_roles':len(roles),'role_statuses':dict(Counter(r['status'] for r in roles)),
        'exact_zero_contracts':sum(F(c['epsilon_c'])==0 for c in src['cases']),'source_full_cap_negatives_preserved':sum(c['parent_status']=='full_cap_infeasible' for c in src['cases']),
        'normal_form_trials':len(trials),'exact_recovery_identity_trials':sum(t['exact_recovery_by_independence'] for t in trials),'surrogate_controls':2}
    expected={'version':record.VERSION,'status':'PASS','freeze_sha256':pin,'source_binding_sha256':record.sha(record.HERE/'source-binding.json'),'counts':counts,
        'source_study_sha256':src['source_study_sha256'],'source_contract_sha256':src['source_contract_sha256'],'source_raw_files':25,'source_decoded_bytes':src['source_decoded_bytes'],
        'source_cases':src['cases'],'hold_profile_quarters':profiles,'contract_roles':roles,'profile_thresholds':thresholds,'normal_form_trials':trials,
        'forcing_domain':'rational_realizations_in_published_rectangles','controller_class':'finite_rational_held_useful_heat','large_policy_capture':'NOT_EXECUTED_pending_storage_reserve',
        'new_measurements':0,'physical_validation':False,'finite_policy_executed':False,'positive_band_feasibility_classified':False,'energy_savings_established':False,'operating_authority':'none'}
    observed={k:v for k,v in study.items() if k!='surrogate_controls'};assert observed==record.pack(expected),'complete independent hold-class reconstruction'
    assert len(study['surrogate_controls'])==2
    for actual,a0 in zip(study['surrogate_controls'],inp['surrogate_decay_controls'],strict=True):surrogate_control(actual,a0)
    assert len(profiles)==1152 and len(roles)==144 and len(trials)==12 and counts['exact_zero_contracts']==18 and counts['source_full_cap_negatives_preserved']==6
    return {'version':record.VERSION,'status':'PASS','freeze_sha256':pin,'study_sha256':record.sha(record.HERE/'results/study.json'),'counts':counts,
        'independent_corner_heat_checks':4*len(profiles),'role_quarter_budget_checks':sum(r['status'] not in ['PARENT_ROLE_UNAVAILABLE','NOT_APPLICABLE_POSITIVE_BAND'] for r in roles)*192,
        'exponential_normal_forms_rebuilt':12,'independently_bounded_surrogate_controls':2,'primary_model_or_study_imported':False,
        'shared_source_IO_written_theorem_and_card':True,'local_Isabelle_or_formal_application_proof':False,'physical_validation':False,'finite_policy_executed':False}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['capture','replay']);p.add_argument('--freeze-sha256',required=True);p.add_argument('--study-sha256',required=True);p.add_argument('--audit-sha256');a=p.parse_args()
    assert record.sha(record.HERE/'results/study.json')==a.study_sha256;obj=verify(record.load(record.HERE/'results/study.json'),a.freeze_sha256);path=record.HERE/'results/audit.json'
    if a.mode=='capture':record.write(path,obj)
    elif record.sha(path)!=a.audit_sha256 or path.read_bytes()!=record.encoded(obj):raise ValueError('exact audit replay')
    print({'status':'PASS','mode':a.mode,'sha256':record.sha(path),'counts':obj['counts']})
