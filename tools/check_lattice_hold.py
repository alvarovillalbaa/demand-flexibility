"""Actual full-report corruption rejection and derived-only FND01 artifacts."""
import argparse
import copy
from datetime import datetime,timezone
from pathlib import Path
import sys
OWNER=Path(__file__).resolve().parents[1];STAGE=OWNER/'successors/lattice-hold-v1';OUT=OWNER/'docs/results/2026/11-21'
sys.path.insert(0,str(STAGE));sys.path.insert(0,str(OWNER.parent/'research-contracts/src'))
import record
import audit
from analyze_lattice_hold import FREEZE,STUDY,AUDIT


def negative(check=False):
    original=record.load(STAGE/'results/study.json')
    assert audit.verify(original,FREEZE,STUDY)==record.load(STAGE/'results/audit.json')
    mutations=[('missing-source',lambda d:d['source_cases'].pop()),('missing-role',lambda d:d['roles'].pop()),
        ('source-cap-forgery',lambda d:d['source_cases'][0].update(parent_cap_upper_kw='13')),
        ('quantum-forgery',lambda d:d['roles'][0].update(heat_quantum_kw='1/10000')),
        ('zero-decay-forgery',lambda d:d.update(decay_bounds=['0','0'])),
        ('tape-erasure',lambda d:d['roles'][0].update(tape_sha256='0'*64)),
        ('missing-checkpoint',lambda d:d['roles'][0]['checkpoint_boxes'].pop()),
        ('false-policy-certificate',lambda d:d['roles'][0].update(status='CERTIFIED_POLICY')),
        ('refutation-erased',lambda d:d['roles'][0].update(first_refutation=None)),
        ('service-band-inflation',lambda d:d['roles'][0]['checkpoint_boxes'][0].update(service_bounds_K=['-1','1'])),
        ('current-forcing-leak',lambda d:d.update(information='Observe every forcing before any command')),
        ('finite-capture-promotion',lambda d:d['limits'].update(finite_policy_capture_executed=True)),
        ('savings-promotion',lambda d:d['limits'].update(energy_savings_established=True)),
        ('denominator-forgery',lambda d:d['counts'].update(quarter_certificates=105983))]
    checks=[]
    for name,mutate in mutations:
        fake=copy.deepcopy(original);mutate(fake)
        try:audit.verify(fake,FREEZE,STUDY)
        except (ValueError,KeyError,TypeError,IndexError,AssertionError) as e:
            checks.append({'case':name,'rejected':True,'structured_errors':[{'code':'lattice_hold_refused','message':str(e)}]})
        else:raise AssertionError('full report corruption admitted:'+name)
    result={'status':'PASS','complete_report_refusals':len(checks),'checks':checks,'checker_sha256':record.sha(Path(__file__)),'study_sha256':STUDY,'audit_sha256':AUDIT}
    path=OUT/'lattice-hold-negative.json'
    if check:assert path.read_bytes()==record.encoded(result)
    else:record.write(path,result)
    print({'status':'PASS','complete_report_refusals':len(checks)})


def contracts(check=False):
    from research_contracts import validate,verify_payloads
    record.checked(FREEZE);receipt=OUT/'lattice-hold-fnd.json';created=record.load(receipt)['created_at'] if check else datetime.now(timezone.utc).isoformat()
    prefix='successors/lattice-hold-v1/';specs=[('freeze',prefix+'freeze.json'),('source-binding',prefix+'source-binding.json'),('study',prefix+'results/study.json'),('audit',prefix+'results/audit.json'),('analysis','docs/results/2026/11-21/lattice-hold-analysis.json')]
    units={'thermal_capacity':'kWh/K','loss_coefficient':'kW/K','heat_quantum':'kW','useful_heat':'kW','electric_power':'kW','temperature_difference':'K','time':'h','COP':'1'}
    def errors(obj):
        e=validate(obj,'artifact',root=OWNER)+verify_payloads(obj,root=OWNER)
        if obj['units']!=units:e+=[{'code':'lattice_hold_units','path':'units'}]
        return e
    checks=[];artifacts=[]
    for label,payload in specs:
        obj={'schema_version':'0.1.0','artifact_id':'EN-05:lattice-hold:1.0.0:'+label,'project_id':'EN-05','artifact_type':'ConditionalThermalLatticeReachability',
            'producer_version':'sha256:'+FREEZE,'payload_schema':'en05/lattice-hold/'+label+'/1.0.0','payload_path':payload,'payload_sha256':record.sha(OWNER/payload),'units':dict(units),'evidence_class':'derived',
            'provenance':{'created_at':created,'producer_revision':'sha256:'+FREEZE,'source_refs':['urn:sha256:'+FREEZE],'parent_artifact_ids':[]},
            'limitations':['Hypothetical constant-coefficient one-zone RC card and independent held forcing rectangles. Exact current forcing only under the retained information order;no physical sensing,quantization,cycling or actuator calibration.',
                'One explicitly defined memoryless clipped lattice-hold policy,not an optimal controller or cap search. A refutation applies to this policy and does not overturn parent real-control existence certificates.',
                'All72source contracts/two roles/four heat quanta retained,including unavailable caps and exact-zero failures. Positive certificates cover all paths of the authored model;no independent measured confirmation.',
                'Full192quarter reachability streams are reconstructed and hashed,not stored as sampled execution or energy ledgers. The prepared finite-policy capture remains unexecuted under its original storage prerequisite.',
                'Separate arithmetic shares the source data reader,theory and RC derivation. No formal verification,energy saving,EN03whole-site delivery,physical qualification,hardware operation or operating authority.']}
        assert not errors(obj),errors(obj);path=OUT/('lattice-hold-'+label+'.artifact.json')
        if check:assert path.read_bytes()==record.encoded(obj)
        else:record.write(path,obj)
        artifacts.append({'path':path.name,'sha256':record.sha(path)})
        for kind in ['hash','producer','units']:
            fake=copy.deepcopy(obj)
            if kind=='hash':fake['payload_sha256']='0'*64
            elif kind=='producer':fake['producer_version']='main'
            else:fake['units']['heat_quantum']='kWh'
            found=errors(fake);assert found;checks.append({'artifact':label,'tamper':kind,'rejected':True,'structured_errors':found})
    result={'status':'PASS','created_at':created,'artifacts':artifacts,'tamper_refusals':len(checks),'checks':checks,'physical_validation':False,'new_dataset_issued':False,'FND_source_changed':False}
    if check:assert receipt.read_bytes()==record.encoded(result)
    else:record.write(receipt,result)
    print({'status':'PASS','artifacts':len(artifacts),'tamper_refusals':len(checks)})


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['negative','contracts']);parser.add_argument('--check',action='store_true');args=parser.parse_args();globals()[args.mode](args.check)
