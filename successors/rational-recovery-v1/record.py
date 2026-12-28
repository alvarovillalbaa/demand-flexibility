"""Strict source-closed data intake;no frozen scientific driver imports."""
from fractions import Fraction as Q
import gzip
import hashlib
import io
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent;OWNER=HERE.parents[1];ROOT=OWNER.parent;VERSION='en05/rational-recovery/1.0.0'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def loads(raw):
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('duplicate JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('nonfinite JSON')))


def load(p):return loads(Path(p).read_bytes())
def pack(x):
    if isinstance(x,Q):return str(x)
    if isinstance(x,dict):return {k:pack(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [pack(v) for v in x]
    return x
def encoded(x):return (json.dumps(pack(x),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def canonical_sha(x):return hashlib.sha256(encoded(x)[:-1]).hexdigest()


def write(p,obj):
    b=encoded(obj)
    if len(b)>4194304:raise ValueError('4MiB report cap')
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)


def source():
    contract=load(OWNER/'successors/finite-thermal-policy-v1/source-contract.json');pins=contract['workspace_files_sha256'];assert len(pins)==25
    for n,h in pins.items():
        p=ROOT/n
        if Path(n).is_absolute() or '..' in Path(n).parts or p.is_symlink() or not p.resolve().is_relative_to(ROOT) or sha(p)!=h:raise ValueError('source path/hash:'+n)
    path=ROOT/contract['parent_study_path']
    with gzip.GzipFile(fileobj=io.BytesIO(path.read_bytes())) as f:raw=f.read(33554433)
    if len(raw)>33554432:raise ValueError('32MiB decoded source cap')
    parent=loads(raw);ind=load(ROOT/contract['parent_independent_path']);assert ind['status']=='passed' and ind['errors']==[] and ind['all_primary_decisions_resolved']
    assert parent['status']=='complete_with_certified_infeasible_cases' and len(parent['case_analyses'])==72
    cases=[];profiles={};card=None
    for r in parent['case_analyses']:
        assert canonical_sha(r)==contract['registered_case_sha256'][r['case_id']]
        result=r['result'];ctx=result['context'];assert r['status']==result['status'] and canonical_sha(ctx['card'])==contract['source_card_canonical_sha256']
        if card is None:card=ctx['card']
        else:assert card==ctx['card']
        name=r['parent_case_id'];forcing=ctx['forcing'];assert name==forcing['case_id'] and len(forcing['rows'])==192 and [p['index'] for p in forcing['rows']]==list(range(192))
        if name in profiles:assert profiles[name]==forcing
        else:profiles[name]=forcing
        cases.append({'case_id':r['case_id'],'profile_id':name,'mode':r['mode'],'epsilon_c':r['epsilon_c'],'parent_status':r['status'],'parent_cap_upper_kw':result['cap_upper_kw'],
            'parent_wrapper_sha256':canonical_sha(r),'physical_asset_id':r['physical_asset_id'],'control_variable':r['control_variable']})
    assert len(profiles)==6 and len({r['case_id'] for r in cases})==72 and sum(r['parent_status']=='full_cap_infeasible' for r in cases)==6
    assert card['initial_temperature_c']==card['checkpoint_temperature_c']=='20' and card['C_kwh_K']=='5' and card['H_kw_K']=='0.2' and card['dt_h']=='0.25'
    assert all(Q(a)<Q(b) for a,b in zip(card['cop_source_c'],card['cop_source_c'][1:])) and all(Q(a)<=Q(b) for a,b in zip(card['cop_at_supply'],card['cop_at_supply'][1:]))
    return {'card':card,'profiles':profiles,'cases':cases,'source_raw_files':25,'source_decoded_bytes':len(raw),'source_study_sha256':sha(path),'source_contract_sha256':sha(OWNER/'successors/finite-thermal-policy-v1/source-contract.json')}


def checked(pin):
    if sha(HERE/'freeze.json')!=pin:raise ValueError('external freeze')
    binding=load(HERE/'source-binding.json')
    for base,mapping in [(HERE,load(HERE/'freeze.json')['files_sha256']),(OWNER,binding['owner_files']),(ROOT,binding['workspace_files'])]:
        for n,h in mapping.items():
            p=base/n
            if Path(n).is_absolute() or '..' in Path(n).parts or p.is_symlink() or not p.resolve().is_relative_to(base) or sha(p)!=h:raise ValueError('frozen source/path:'+n)
    return load(HERE/'protocol.json')
