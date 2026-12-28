"""Admit the exact single-report and heat-lattice evidence."""

from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
THRESHOLD = HERE.parent/'forcing-threshold-v1'
LATTICE = HERE.parent/'forcing-lattice-obstruction-v1'
NOISY = HERE.parent/'noisy-forcing-v1'
sys.path.insert(0,str(NOISY))
import independent
import primary
import record
import study as single
sys.path.remove(str(NOISY))

CERT, REFUSE, ABSENT = record.CERT, record.REFUSE, record.ABSENT
UNKNOWN = 'UNRESOLVED_DECODER_OR_ARITHMETIC'
need = record.need


def admit(protocol):
    pins = protocol['source_files_sha256']
    for name,pin in pins.items():
        record.bound(OWNER,name,pin)
    threshold,threshold_freeze = [record.load(THRESHOLD/name) for name in ('protocol.json','freeze.json')]
    need(threshold['version']==threshold_freeze['version'] and threshold_freeze['before_first_complete_matrix']
         and threshold['source_files_sha256']==threshold_freeze['source_files_sha256'],'accepted threshold freeze')
    for name,pin in threshold_freeze['files_sha256'].items():
        record.bound(THRESHOLD,name,pin)
    for name,pin in threshold['source_files_sha256'].items():
        record.bound(OWNER,name,pin)
    study,audit = (record.load(THRESHOLD/'results'/f'{role}.json') for role in ('study','audit'))
    threshold_pin = pins['successors/forcing-threshold-v1/freeze.json']
    need(study['status']==audit['status']=='PASS' and study['freeze_sha256']==audit['freeze_sha256']==threshold_pin
         and study['counts']==audit['counts'] and audit['independent_probe_series_match']
         and audit['study_sha256']==pins['successors/forcing-threshold-v1/results/study.json'],'same numerical bindings')
    local = record.load(LATTICE/'results/analysis.json')
    local_freeze = record.load(LATTICE/'freeze.json')
    need(local['status']=='PASS' and local['source_threshold_protocol_sha256']==threshold_pin and
         local_freeze['threshold_freeze_sha256']==threshold_pin and local_freeze['before_first_complete_analysis'],
         'directed checkpoint obstruction uses the same inputs')
    for name,pin in local_freeze['files_sha256'].items():
        record.bound(LATTICE,name,pin)
    noisy = record.checked(threshold['source_files_sha256']['successors/noisy-forcing-v1/freeze.json'])
    exact,card,profiles,baseline = record.source(noisy)
    need(threshold['decoder_errors_K']==protocol['decoder_errors_K'] and threshold['state_bits']==protocol['state_bits']
         and len(baseline)==protocol['source_roles'],'complete original control conditions')
    H = Q(card['H_kw_K'])
    for profile in profiles.values():
        need(all(H*Q(r['outdoor_halfwidth_K'])==Q(r['internal_halfwidth_kw']) for r in profile['rows']),
             'equal heat-equivalent widths at every quarter')
    need(study['denominator']==threshold['fraction_denominator'],'correct prior ratio units')
    rows = {identity(r):r for r in study['rows']}
    local_rows = {identity(r):r for r in local['rows']}
    need(rows.keys()==local_rows.keys() and len(rows)==protocol['transferred_threshold_roles'],'same refined cohort')
    return card,profiles,baseline,exact['rows'],rows,local_rows,study['denominator']


def identity(row):
    return row['case_id'],row['role'],row['heat_quantum_kw']


def observable_key(row):
    return tuple(row[k] for k in ('profile_id','source_profile_sha256','epsilon_c','heat_quantum_kw',
                                  'physical_asset_id','control_variable'))


def classify(baseline, exact):
    observable = defaultdict(list)
    for row in baseline:
        if row['mode']=='observe_current' and row['event_cap_kw'] is not None:
            observable[observable_key(row)].append(row)
    for old,new in zip(baseline,exact,strict=True):
        need(all(new[k]==v for k,v in record.old.identity(old).items()),'matched source role')
        statuses = new['old_statuses']
        if new['method']!='NUMERIC_BOTH_CHANNELS':
            yield old,new['method'],statuses,None
            continue
        gain = new[record.GAIN]['statuses']
        if all(verdict==CERT for verdict in gain):
            yield old,'EXACT_GAIN_CERTIFICATE_TRANSFERS',gain,None
            continue
        # A richer-information refusal at the same or larger electrical cap transfers.
        donors = observable[observable_key(old)]
        cap = Q(old['event_cap_kw'])
        seen = next((row for row in donors if Q(row['event_cap_kw'])>=cap and
                    all(k['status']==REFUSE for k in row['inner'])),None)
        if seen is not None:
            yield old,'FULL_INFORMATION_REFUSAL_TRANSFERS',[REFUSE]*2,record.old.identity(seen)
        else:
            need(all(new[channel]['statuses']==[REFUSE,REFUSE] for channel in (record.GAIN,record.OUTDOOR)),
                 'candidate is excluded with either exact single report')
            yield old,'JOINT_NUMERIC',None,None
