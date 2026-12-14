"""Complete structural role classification;never executes the pending policy."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import time
import record
import model


def run(p,inp,pin):
    began=time.monotonic();src=record.source();card=src['card'];profiles=[];roles=[];thresholds=[]
    for name,forcing in src['profiles'].items():
        rows=model.hold_profile(card,forcing);profiles+=rows
        event=[r for r in rows if inp['event_indices'][0]<=r['index']<inp['event_indices'][1]]
        powers=[r['cold_corner_electric_kw'] for r in event];value=None if any(v is None for v in powers) else max(powers)
        thresholds.append({'profile_id':name,'event_hold_power_threshold_kw':value,'maximizing_event_indices':[] if value is None else [r['index'] for r in event if r['cold_corner_electric_kw']==value],
            'all_quarters_heat_hold_possible':all(r['heat_hold_possible'] for r in rows)})
        for case in [r for r in src['cases'] if r['profile_id']==name]:
            for which in inp['roles']:roles.append(model.role(case,rows,which,inp))
        if time.monotonic()-began>p['phase_wall_seconds']:raise ValueError('phase wall cap')
    rate=Q(card['H_kw_K'])/Q(card['C_kwh_K']);trials=[model.normal_form(t,rate) for t in inp['normal_form_trials']];controls=[model.surrogate(a) for a in inp['surrogate_decay_controls']]
    counts={'source_contracts':len(src['cases']),'source_profiles':len(src['profiles']),'profile_quarters':len(profiles),'contract_roles':len(roles),
        'role_statuses':dict(Counter(r['status'] for r in roles)),'exact_zero_contracts':sum(Q(c['epsilon_c'])==0 for c in src['cases']),
        'source_full_cap_negatives_preserved':sum(c['parent_status']=='full_cap_infeasible' for c in src['cases']),'normal_form_trials':len(trials),
        'exact_recovery_identity_trials':sum(t['exact_recovery_by_independence'] for t in trials),'surrogate_controls':len(controls)}
    assert counts['source_contracts']==p['source_contracts'] and counts['contract_roles']==p['contract_roles'] and len(profiles)==p['source_profile_quarters'] and len(trials)==p['normal_form_trials']
    return {'version':record.VERSION,'status':'PASS','freeze_sha256':pin,'source_binding_sha256':record.sha(record.HERE/'source-binding.json'),'counts':counts,
        'source_study_sha256':src['source_study_sha256'],'source_contract_sha256':src['source_contract_sha256'],'source_raw_files':25,'source_decoded_bytes':src['source_decoded_bytes'],
        'source_cases':src['cases'],'hold_profile_quarters':profiles,'contract_roles':roles,'profile_thresholds':thresholds,'normal_form_trials':trials,'surrogate_controls':controls,
        'forcing_domain':'rational_realizations_in_published_rectangles','controller_class':'finite_rational_held_useful_heat','large_policy_capture':'NOT_EXECUTED_pending_storage_reserve',
        'new_measurements':0,'physical_validation':False,'finite_policy_executed':False,'positive_band_feasibility_classified':False,'energy_savings_established':False,'operating_authority':'none'}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['capture','replay']);p.add_argument('--freeze-sha256',required=True);p.add_argument('--study-sha256');a=p.parse_args()
    protocol=record.checked(a.freeze_sha256);path=record.HERE/'results/study.json'
    if a.mode=='capture' and path.exists():raise ValueError('preserve first capture')
    if a.mode=='replay' and record.sha(path)!=a.study_sha256:raise ValueError('external study pin')
    obj=run(protocol,record.load(record.HERE/'inputs.json'),a.freeze_sha256)
    if a.mode=='capture':record.write(path,obj)
    elif path.read_bytes()!=record.encoded(obj):raise ValueError('exact study replay')
    print({'status':'PASS','mode':a.mode,'sha256':record.sha(path),'counts':obj['counts']})
