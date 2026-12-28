"""Lossless complete role/checkpoint/refutation exports;no savings inference."""
import argparse
from collections import Counter
import csv
from fractions import Fraction as F
import hashlib
import io
from pathlib import Path
import sys
OWNER=Path(__file__).resolve().parents[1];STAGE=OWNER/'successors/lattice-hold-v1';OUT=OWNER/'docs/results/2026/11-21'
sys.path.insert(0,str(STAGE));import record
FREEZE='06334673160a2bd33ed4f898b8b3edfbf9d9b64c2a1054b595cea5719cce1f88'
STUDY='b69e740c7caeb068ec816349bd8c4f5135e7f371f450e9fc4a69c290fbe18add'
AUDIT='719b2ea4c14f1cdcfa16dcba7e899abb2f170bb912a8622ca5e5403a7ed1c1dc'


def analyze():
    p=record.checked(FREEZE)
    assert record.sha(STAGE/'results/study.json')==STUDY and record.sha(STAGE/'results/audit.json')==AUDIT
    d=record.load(STAGE/'results/study.json');a=record.load(STAGE/'results/audit.json')
    assert a['status']=='PASS' and a['counts']==d['counts'] and a['study_sha256']==STUDY
    roles=[];checkpoints=[];witnesses=[]
    for r in d['roles']:
        identity={k:r[k] for k in ['case_id','profile_id','mode','epsilon_c','role','heat_quantum_kw']}
        roles.append({**identity,**{k:r[k] for k in ['event_cap_kw','parent_status','status','quarters','tape_sha256']},
            **{s:r['node_status_counts'].get(s,0) for s in ['CERTIFIED_POLICY','REFUTED_POLICY','UNRESOLVED_ARITHMETIC']}})
        for c in r['checkpoint_boxes']:
            checkpoints.append({**identity,'node':c['node'],'minimum_lo_K':c['minimum_deviation_K'][0],'minimum_hi_K':c['minimum_deviation_K'][1],
                'maximum_lo_K':c['maximum_deviation_K'][0],'maximum_hi_K':c['maximum_deviation_K'][1],
                'service_lower_K':c['service_bounds_K'][0],'service_upper_K':c['service_bounds_K'][1],'status':c['status']})
        for field in ['first_refutation','first_unresolved']:
            c=r[field]
            if c is not None:
                witnesses.append({**identity,'kind':field,'quarter':c['quarter'],'committed':c['committed'],'fixed_command_kw':c['fixed_command_kw'],
                    'heat_ceiling_kw':c['heat_ceiling_kw'],'lattice_max_index':c['lattice_max_index'],
                    'heat_error_lower_kw':c['heat_error_range_kw'][0],'heat_error_upper_kw':c['heat_error_range_kw'][1],
                    'minimum_lo_K':c['minimum_deviation_K'][0],'minimum_hi_K':c['minimum_deviation_K'][1],
                    'maximum_lo_K':c['maximum_deviation_K'][0],'maximum_hi_K':c['maximum_deviation_K'][1],
                    'service_lower_K':c['service_bounds_K'][0],'service_upper_K':c['service_bounds_K'][1],'status':c['status']})
    strata=[]
    statuses=['CERTIFIED_POLICY','REFUTED_POLICY','UNRESOLVED_ARITHMETIC','PARENT_ROLE_UNAVAILABLE']
    for quantum in p['heat_quanta_kw']:
        for role in p['roles']:
            for mode in ['observe_current','commit_event_heat','commit_all_heat']:
                for epsilon in ['0','0.0199','0.02','0.05']:
                    subset=[r for r in roles if (r['heat_quantum_kw'],r['role'],r['mode'],r['epsilon_c'])==(quantum,role,mode,epsilon)]
                    assert len(subset)==6
                    strata.append({'heat_quantum_kw':quantum,'role':role,'mode':mode,'epsilon_c':epsilon,'queries':6,**{s:sum(r['status']==s for r in subset) for s in statuses}})
    transitions=[]
    for old,new in zip(p['heat_quanta_kw'],p['heat_quanta_kw'][1:]):
        pairs={}
        for c in d['source_cases']:
            for role in p['roles']:
                status=[next(r['status'] for r in roles if (r['case_id'],r['role'],r['heat_quantum_kw'])==(c['case_id'],role,q)) for q in [old,new]]
                key=' -> '.join(status);pairs[key]=pairs.get(key,0)+1
        assert sum(pairs.values())==144
        transitions.append({'finer_kw':old,'coarser_kw':new,'status_transitions':pairs})
    tables={'lattice-hold-roles.csv':roles,'lattice-hold-checkpoints.csv':checkpoints,'lattice-hold-witnesses.csv':witnesses,'lattice-hold-strata.csv':strata}
    raw={}
    for name,rows in tables.items():
        f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);raw[name]=f.getvalue().encode()
    result={'status':'PASS','version':record.VERSION,'scientific_pins':{'freeze':FREEZE,'study':STUDY,'audit':AUDIT},'counts':d['counts'],
        'by_quantum_and_role':{q:{role:dict(Counter(r['status'] for r in roles if r['heat_quantum_kw']==q and r['role']==role)) for role in p['roles']} for q in p['heat_quanta_kw']},
        'resolution_status_transitions':transitions,'CSV_rows':{k:len(v) for k,v in tables.items()},'CSV_cells':{k:sum(len(r) for r in v) for k,v in tables.items()},
        'CSV_sha256':{k:hashlib.sha256(v).hexdigest() for k,v in raw.items()},'limits':d['limits'],
        'certified_exact_zero_roles':sum(r['status']=='CERTIFIED_POLICY' and F(r['epsilon_c'])==0 for r in roles),
        'certified_positive_band_roles':sum(r['status']=='CERTIFIED_POLICY' and F(r['epsilon_c'])>0 for r in roles),
        'physical_validation':False,'energy_savings_established':False}
    return result,raw


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--check',action='store_true');args=parser.parse_args();result,raw=analyze()
    for name,data in raw.items():
        if args.check:assert (OUT/name).read_bytes()==data
        else:
            with (OUT/name).open('xb') as f:f.write(data)
    path=OUT/'lattice-hold-analysis.json'
    if args.check:assert path.read_bytes()==record.encoded(result)
    else:record.write(path,result)
    print({'status':'PASS','CSV_rows':result['CSV_rows'],'by_quantum_and_role':result['by_quantum_and_role']})
