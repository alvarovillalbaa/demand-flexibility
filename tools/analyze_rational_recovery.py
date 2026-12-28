"""Complete exact role/profile tables; rounding is outward for display only."""
import argparse
import csv
from fractions import Fraction as Q
import hashlib
import io
from pathlib import Path
import sys
OWNER=Path(__file__).resolve().parents[1];STAGE=OWNER/'successors/rational-recovery-v1';OUT=OWNER/'docs/results/2026/11-19'
sys.path.insert(0,str(STAGE));import record
FREEZE='fbe84a28ac633c9957a65111267ee6b1892e87eb1a3a58b75c49a3a435bb691f'
STUDY='148b6ecbc1ca3fafb5d95709df59c77cf3abdaa1fea411faa2dfeba9aff5dffb'
AUDIT='340aab972430b33e8358c56584b98b544cc599873a3eac3eb757789ab7870b19'


def display(pair,places=12):
    lo,hi=map(Q,pair);s=10**places;a=lo.numerator*s//lo.denominator;b=-((-hi.numerator*s)//hi.denominator)
    def fmt(n):return ('-' if n<0 else '')+str(abs(n)//s)+'.'+str(abs(n)%s).zfill(places)
    return [fmt(a),fmt(b)]


def csv_bytes(rows):
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);return f.getvalue().encode()


def analyze():
    record.checked(FREEZE);assert record.sha(STAGE/'results/study.json')==STUDY and record.sha(STAGE/'results/audit.json')==AUDIT
    s=record.load(STAGE/'results/study.json');roles=[];terms=[];zero=[]
    for r in s['contract_roles']:
        roles.append({**{k:'' if r[k] is None else r[k] for k in ['case_id','profile_id','mode','epsilon_c','role','parent_status','event_cap_kw','status']},
            **{k:';'.join(map(str,r[k])) for k in ['information_conflict_indices','physical_hold_failure_indices','electric_cap_failure_indices']},
            'first_obstruction_json':'' if r['first_obstruction'] is None else record.encoded(r['first_obstruction']).decode().strip()})
    for c in s['source_cases']:
        if Q(c['epsilon_c'])==0:
            selected=[r for r in s['contract_roles'] if r['case_id']==c['case_id']]
            zero.append({'case_id':c['case_id'],'profile_id':c['profile_id'],'mode':c['mode'],
                'capped':next(r['status'] for r in selected if r['role']=='capped'),'baseline_13kw':next(r['status'] for r in selected if r['role']=='baseline_13kw')})
    for r in s['normal_form_trials']:
        for j,t in enumerate(r['exponential_terms']):
            terms.append({'trial_id':r['id'],'term_index':j,'exponent_dimensionless':t['exponent'],'coefficient_K':t['coefficient'],'exact_recovery_by_independence':r['exact_recovery_by_independence']})
    profiles=[{k:'' if v is None else v for k,v in r.items()} for r in s['hold_profile_quarters']]
    cases=[{k:'' if v is None else v for k,v in r.items()} for r in s['source_cases']]
    thresholds=[]
    for r in s['profile_thresholds']:
        v=r['event_hold_power_threshold_kw'];thresholds.append(dict(r,event_threshold_out12=display([v,v]) if v is not None else None))
    controls=[{'surrogate_decay':r['surrogate_decay'],'true_endpoint_error_out12_K':display(r['true_endpoint_error_K'])} for r in s['surrogate_controls']]
    tables={'rational-recovery-contracts.csv':cases,'rational-recovery-roles.csv':roles,'rational-recovery-quarters.csv':profiles,'rational-recovery-normal-forms.csv':terms}
    payloads={n:csv_bytes(v) for n,v in tables.items()}
    negative=[r for r in s['hold_profile_quarters'] if Q(r['required_heat_min_kw'])<0]
    result={'version':record.VERSION,'status':'PASS','pins':{'freeze':FREEZE,'study':STUDY,'audit':AUDIT},'counts':s['counts'],
        'exact_zero_contract_rows':zero,'profile_thresholds':thresholds,'surrogate_controls':controls,
        'negative_heat_quarters':[{'profile_id':r['profile_id'],'index':r['index'],'required_heat_min_kw':r['required_heat_min_kw']} for r in negative],
        'CSV':{n:{'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'rows':len(tables[n])} for n,b in payloads.items()},
        'literal_rational_controller_class_only':True,'positive_band_feasibility_classified':False,'new_measurements':0,'physical_validation':False,'finite_policy_executed':False,'energy_savings_established':False,'operating_authority':'none'}
    return result,tables,payloads


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args();obj,tables,payloads=analyze();payloads['rational-recovery-analysis.json']=record.encoded(obj)
    for n,b in payloads.items():
        if a.check:assert (OUT/n).read_bytes()==b,n
        else:
            with (OUT/n).open('xb') as f:f.write(b)
    print({'status':'PASS','CSV_rows':sum(len(v) for v in tables.values()),'CSV_cells':sum(len(r) for rows in tables.values() for r in rows),'CSV_bytes':sum(len(b) for n,b in payloads.items() if n.endswith('.csv'))})
