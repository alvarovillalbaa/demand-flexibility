"""Strict records and shared pinned data-only source intake."""
import hashlib
import importlib.util
import json
from fractions import Fraction as F
from pathlib import Path

STAGE=Path(__file__).resolve().parent;OWNER=STAGE.parents[1];ROOT=OWNER.parent
VERSION='en05/lattice-hold/1.0.0'


def load(path):
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('duplicate JSON key')
            d[k]=v
        return d
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))


def pack(x):
    if isinstance(x,F):return str(x)
    if isinstance(x,dict):return {k:pack(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [pack(v) for v in x]
    return x


def encoded(x):return (json.dumps(pack(x),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,obj):
    path=Path(path);raw=encoded(obj)
    if len(raw)>8388608:raise ValueError('bounded report')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)


def source():
    spec=importlib.util.spec_from_file_location('_rational_data_only',OWNER/'successors/rational-recovery-v1/record.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.source()


def checked(pin):
    if sha(STAGE/'freeze.json')!=pin:raise ValueError('external freeze pin')
    binding=load(STAGE/'source-binding.json')
    for base,mapping in [(STAGE,load(STAGE/'freeze.json')['files_sha256']),(OWNER,binding['owner_files']),(ROOT,binding['workspace_files'])]:
        for n,h in mapping.items():
            p=base/n
            if Path(n).is_absolute() or '..' in Path(n).parts or p.is_symlink() or not p.resolve().is_relative_to(base) or sha(p)!=h:raise ValueError('pinned path:'+n)
    return load(STAGE/'protocol.json')
