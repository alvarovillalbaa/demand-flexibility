"""All source contracts/roles/quanta; bounded reachability,not sampled execution."""
import argparse
from collections import Counter
import time
import model
import record


def run(p,pin):
    began=time.monotonic();src=record.source();a=model.decay();rows=[]
    for c in src['cases']:
        for role in p['roles']:
            for step in p['heat_quanta_kw']:
                rows.append(model.role(c,src['profiles'][c['profile_id']],src['card'],role,step,a))
        if time.monotonic()-began>p['phase_wall_seconds']:raise ValueError('primary phase cap')
    assert len(rows)==p['role_queries']==576
    counts={'source_contracts':72,'source_profiles':6,'role_queries':len(rows),'available_queries':sum(r['quarters']>0 for r in rows),
        'quarter_certificates':sum(r['quarters'] for r in rows),'statuses':dict(Counter(r['status'] for r in rows)),
        'positive_band_statuses':dict(Counter(r['status'] for r in rows if model.F(r['epsilon_c'])>0)),
        'by_quantum':{s:dict(Counter(r['status'] for r in rows if r['heat_quantum_kw']==s)) for s in p['heat_quanta_kw']}}
    return {'status':'PASS','version':record.VERSION,'freeze_sha256':pin,'source_study_sha256':src['source_study_sha256'],
        'source_contract_sha256':src['source_contract_sha256'],'source_cases':src['cases'],'decay_bounds':a,
        'roles':rows,'counts':counts,'policy':p['policy'],'information':p['information'],'forcing_domain':p['forcing_domain'],
        'limits':p['limits'],'pending_finite_policy_capture':'NOT_EXECUTED_storage_gate_unchanged'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','replay']);parser.add_argument('--freeze-sha256',required=True);parser.add_argument('--study-sha256');args=parser.parse_args()
    p=record.checked(args.freeze_sha256);path=record.STAGE/'results/study.json'
    result=run(p,args.freeze_sha256)
    if args.action=='capture':record.write(path,result)
    elif record.sha(path)!=args.study_sha256 or path.read_bytes()!=record.encoded(result):raise ValueError('strict study replay')
    print({'status':'PASS','study_sha256':record.sha(path),'counts':result['counts']})
