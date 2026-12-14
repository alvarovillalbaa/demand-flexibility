"""Bind the original lattice roles and their exact single-signal comparison."""
from fractions import Fraction as Q
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.parent/'partial-forcing-v1'
VERSION = 'en05/noisy-forcing/1.0.0'
PINS = {'freeze.json':'038125e2251c2b7682ffaeb9892dc7f1410f6ac523b6b6e425711de64cc3559e',
        'protocol.json':'fb5c3ca09eb07cceabadc3218985094c6029a10c7dbb9c908a8df62e77d03882',
        'results/study.json':'ba35e3f0b249dfccd1eb18a7e90e29309b6c1ed40610ea2b649b8dd705610791',
        'results/audit.json':'87fe3100886ed3ec5dfa8fa7d0af9f47645d29db85785313dc7c19752c51ca05'}
spec = importlib.util.spec_from_file_location('_noisy_forcing_parent',PARENT/'record.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
sha,load,write,encoded,pack,digest = old.sha,old.load,old.write,old.encoded,old.pack,old.digest
OUTDOOR,GAIN,CERT,REFUSE,ABSENT = old.OUTDOOR,old.GAIN,old.CERT,old.REFUSE,old.ABSENT


def need(condition,message):
    if not condition:
        raise ValueError(message)


def bound(base,n,h):
    path = base/n
    need(not Path(n).is_absolute() and '..' not in Path(n).parts and not path.is_symlink() and
         path.resolve().is_relative_to(base) and sha(path) == h,'bound file '+n)


def checked(pin):
    path = HERE/'freeze.json'
    need(sha(path) == pin,'external freeze identity')
    frozen = load(path)
    need(frozen['version'] == VERSION and frozen['before_first_complete_matrix'],'local freeze')
    for base,files in [(HERE,frozen['files_sha256']),(OWNER,load(HERE/'source-binding.json')['owner_files'])]:
        for name,h in files.items():
            bound(base,name,h)
    p = load(HERE/'protocol.json')
    need(p['version'] == VERSION and p['forcing_error_fractions_of_halfwidth'] == ['1/4','1/2'],'fixed protocol')
    return p


def source(p):
    for n,h in PINS.items():
        bound(PARENT,n,h)
    proto = old.checked(PINS['freeze.json'])
    for k in ('source_contracts','source_roles','signal_orders','cap_roles','heat_quanta_kw','decoder_errors_K','state_bits'):
        need(proto[k] == p[k],'same source domain '+k)
    study,proof = [load(PARENT/f'results/{r}.json') for r in ('study','audit')]
    need(study['status'] == proof['status'] == 'PASS' and study['freeze_sha256'] == proof['freeze_sha256'] ==
         PINS['freeze.json'] and proof['study_sha256'] == PINS['results/study.json']
         and study['counts'] == proof['counts'],'accepted exact-report comparison')
    card,profiles,baseline = old.source(proto)
    rows = study['rows']
    need(len(baseline) == len(rows) == p['source_roles'],'complete source roles')
    for a,b in zip(baseline,rows,strict=True):
        need(all(b[k] == v for k,v in old.identity(a).items()) and b['old_statuses'] == [x['status'] for x in a['inner']],
             'same source role identity')
    return study,card,profiles,baseline


def channel_error(row,fraction,channel):
    need(fraction >= 0 and channel in (OUTDOOR,GAIN),'valid report error')
    return fraction*Q(row['outdoor_halfwidth_K' if channel == OUTDOOR else 'internal_halfwidth_kw'])
