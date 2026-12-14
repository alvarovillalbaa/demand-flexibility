"""Independent complete-report refusals and unit/payload-bound derived artifacts."""
import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
OWNER=Path(__file__).resolve().parents[1];STAGE=OWNER/'successors/rational-recovery-v1';OUT=OWNER/'docs/results/2026/11-19'
sys.path.insert(0,str(STAGE));sys.path.insert(0,str(OWNER.parent/'research-contracts/src'));import record;import audit
FREEZE='fbe84a28ac633c9957a65111267ee6b1892e87eb1a3a58b75c49a3a435bb691f'


def negative(check=False):
    original=record.load(STAGE/'results/study.json');audit.verify(original,FREEZE)
    mutations=[('missing-source-case',lambda d:d['source_cases'].pop()),('missing-quarter',lambda d:d['hold_profile_quarters'].pop()),
        ('missing-role',lambda d:d['contract_roles'].pop()),('changed-source-cap',lambda d:d['source_cases'][0].update(parent_cap_upper_kw='13')),
        ('false-admission',lambda d:next(r for r in d['contract_roles'] if r['status']=='IMPOSSIBLE_RATIONAL_EXACT_RECOVERY').update(status='EXACT_HOLD_ADMITTED')),
        ('positive-band-promotion',lambda d:next(r for r in d['contract_roles'] if r['status']=='NOT_APPLICABLE_POSITIVE_BAND').update(status='EXACT_HOLD_ADMITTED')),
        ('information-erasure',lambda d:next(r for r in d['contract_roles'] if r['information_conflict_indices']).update(information_conflict_indices=[])),
        ('cooling-obstruction-erasure',lambda d:next(r for r in d['hold_profile_quarters'] if not r['heat_hold_possible']).update(heat_hold_possible=True)),
        ('exponential-coefficient',lambda d:d['normal_form_trials'][1]['exponential_terms'][0].update(coefficient='0')),
        ('false-surrogate-exactness',lambda d:d['surrogate_controls'][0].update(analytic_exact_recovery=True)),
        ('forged-surrogate-error',lambda d:d['surrogate_controls'][0].update(true_endpoint_error_K=['0','0'])),
        ('policy-execution-promotion',lambda d:d.update(finite_policy_executed=True))]
    checks=[]
    for label,mutate in mutations:
        fake=copy.deepcopy(original);mutate(fake)
        try:audit.verify(fake,FREEZE)
        except (AssertionError,ValueError,KeyError) as e:checks.append({'case':label,'rejected':True,'exception_type':type(e).__name__})
        else:raise AssertionError('forgery accepted:'+label)
    result={'status':'PASS','complete_report_corruptions_refused':len(checks),'checks':checks,'checker_sha256':record.sha(Path(__file__)),'study_sha256':record.sha(STAGE/'results/study.json')}
    path=OUT/'rational-recovery-negative-reports.json'
    if check:assert path.read_bytes()==record.encoded(result)
    else:record.write(path,result)
    print({'status':'PASS','complete_report_corruptions_refused':len(checks)})


def contracts(check=False):
    from research_contracts import validate,verify_payloads
    record.checked(FREEZE);receipt=OUT/'rational-recovery-fnd.json';created=record.load(receipt)['created_at'] if check else datetime.now(timezone.utc).isoformat()
    prefix='successors/rational-recovery-v1/';specs=[('freeze',prefix+'freeze.json'),('source-binding',prefix+'source-binding.json'),('study',prefix+'results/study.json'),('audit',prefix+'results/audit.json'),('analysis','docs/results/2026/11-19/rational-recovery-analysis.json')]
    units={'thermal_capacity':'kWh/K','loss_coefficient':'kW/K','heat':'kW','electric_power':'kW','temperature':'degC','temperature_difference':'K','time':'h','loss_rate':'1/h','exponential_argument':'1','COP':'1','mass_flow':'kg/s','water_heat_capacity':'kJ/(kg*K)'}
    checks=[];artifacts=[]
    def errors(obj):
        found=validate(obj,'artifact',root=OWNER)+verify_payloads(obj,root=OWNER)
        if obj['units']!=units:found+=[{'code':'rational_recovery_units','path':'units'}]
        return found
    for label,payload in specs:
        obj={'schema_version':'0.1.0','artifact_id':'EN-05:rational-recovery:1.0.0:'+label,'project_id':'EN-05','artifact_type':'ThermalRationalRecoveryEvidence',
            'producer_version':'sha256:'+FREEZE,'payload_schema':'en05/rational-recovery/'+label+'/1.0.0','payload_path':payload,'payload_sha256':record.sha(OWNER/payload),'units':units,'evidence_class':'derived',
            'provenance':{'created_at':created,'producer_revision':'sha256:'+FREEZE,'source_refs':['urn:sha256:'+FREEZE],'parent_artifact_ids':[]},
            'limitations':['Conditional constant-coefficient RC theorem for finite rational held heat,forcing and strictly positive rational hold times. Lindemann-Weierstrass is a shared mathematical premise;no local formal proof build verifies this application.',
                'All72source contracts and144roles remain;positive bands are not classified and missing original caps remain unavailable. No source real-control certificate is replaced. Rational nonuniform timing is covered;symbolic real commands and nonheld controls are excluded.',
                'Positive exact-hold certificates cover rational realizations of the published rectangles only,with the stated information timing and heating/electric card. Negative heat is an obstruction,not clipped.',
                'The pending576slot finite-policy capture remains unexecuted under its storage prerequisite. This study supplies no policy delivery,paired energy/saving,practical error lower bound,physical calibration,hardware decoder or operating authority.']}
        assert not errors(obj),errors(obj);path=OUT/('rational-recovery-'+label+'.artifact.json')
        if check:assert path.read_bytes()==record.encoded(obj)
        else:record.write(path,obj)
        artifacts.append({'path':path.name,'sha256':record.sha(path)})
        for kind in ['hash','producer','units']:
            fake=copy.deepcopy(obj)
            if kind=='hash':fake['payload_sha256']='0'*64
            elif kind=='producer':fake['producer_version']='main'
            else:fake['units']['loss_rate']='h'
            found=errors(fake);assert found;checks.append({'artifact':label,'tamper':kind,'rejected':True,'structured_errors':found})
    result={'status':'PASS','created_at':created,'artifacts':artifacts,'structured_tamper_refusals':len(checks),'checks':checks,
        'new_observation_dataset_claimed':False,'physical_validation':False,'finite_policy_executed':False,'FND_source_changed':False}
    if check:assert receipt.read_bytes()==record.encoded(result)
    else:record.write(receipt,result)
    print({'status':'PASS','artifacts':len(artifacts),'structured_tamper_refusals':len(checks)})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['negative','contracts']);p.add_argument('--check',action='store_true');a=p.parse_args();globals()[a.mode](a.check)
