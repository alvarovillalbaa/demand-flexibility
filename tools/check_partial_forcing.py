"""Verify matched contrasts and derived FND-01 evidence."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
from pathlib import Path
import sys

OWNER = Path(__file__).resolve().parents[1]
OUT = OWNER/'docs/results/2026/11-24'
STAGE = OWNER/'successors/partial-forcing-v1'
PREFIX = 'partial-forcing-'
sys.path.insert(0, str(STAGE))
sys.path.insert(0, str(OWNER.parent/'research-contracts/src'))
import comparison
import record
from research_contracts import validate, verify_payloads

UNITS = {'useful_heat': 'kW', 'electric_power': 'kW', 'temperature_difference': 'K', 'time': 'h'}
PARENT = OWNER/'docs/results/2026/11-21/lattice-feedback-study.artifact.json'


def analysis(study, study_sha, p):
    rows = study['rows']
    assert len(rows) == p['source_roles'] and record.summary(rows, p) == study['counts']
    assert all(r['method'] != 'RESOURCE_REFUSAL' for r in rows)
    improved = {sig: {} for sig in p['signal_orders']}
    separation = []
    for sig in improved:
        for i, error in enumerate(p['decoder_errors_K']):
            rows_with_gain = [r for r in rows if r['old_statuses'][i] == record.REFUSE and r[sig]['statuses'][i] == record.CERT]
            improved[sig][error] = {'cases': dict(Counter(f"{r['role']}:{r['mode']}:{r['epsilon_c']}" for r in rows_with_gain)),
                                    'rows': [[r['case_id'], r['role'], r['heat_quantum_kw']] for r in rows_with_gain]}
    for r in rows:
        if r['method'] != 'NUMERIC_BOTH_CHANNELS':
            continue
        g = [tuple(map(Q, v)) for v in r[record.GAIN]['outer']['initial_intervals_K']]
        for err, inner in zip(p['decoder_errors_K'], r[record.OUTDOOR]['inner'], strict=True):
            o = [tuple(map(Q, v)) for v in inner['initial_intervals_K']]
            if not comparison.subset(o, g):
                separation.append([r['case_id'], r['role'], r['heat_quantum_kw'], err])
    a, b = map(Q, study['decay_enclosure'])
    # At a committed checkpoint, half the hidden width is 0.2 kW for either
    # revealed signal. The original conductance is 0.2 kW/K.
    return {'status': 'PASS', 'study_sha256': study_sha, 'source_outcomes': study['counts'],
            'method_counts': dict(Counter(r['method'] for r in rows)), 'recovered_from_old_obstructions': improved,
            'strict_initial_state_separation_certificates': separation,
            'constant_action_ceiling_numeric_roles': sum(r['constant_action_ceiling'] is True for r in rows),
            'single_hidden_signal_checkpoint_halfwidth_floor_K': [1-b, 1-a],
            'two_hidden_signal_checkpoint_halfwidth_floor_K': [2*(1-b), 2*(1-a)]}


def contracts(study, created):
    parent = record.load(PARENT)
    assert parent['payload_sha256'] == record.PINS['results/study.json']
    assert not validate(parent, 'artifact', root=OWNER) and not verify_payloads(parent, root=OWNER)
    sources = ['urn:sha256:'+h for h in record.PINS.values()]
    revision = 'sha256:'+study['freeze_sha256']

    def errors(doc):
        found = validate(doc, 'artifact', root=OWNER) + verify_payloads(doc, root=OWNER)
        for key, value in [('units', UNITS), ('producer_version', revision), ('evidence_class', 'derived')]:
            if doc[key] != value:
                found.append({'code': 'partial_forcing_'+key, 'path': key})
        if doc['provenance']['source_refs'] != sources or doc['provenance']['parent_artifact_ids'] != [parent['artifact_id']]:
            found.append({'code': 'partial_forcing_source', 'path': 'provenance'})
        return found

    payloads, rejections = {}, []
    for name, path in [('freeze', 'freeze.json'), ('study', 'results/study.json'), ('audit', 'results/audit.json')]:
        payload = STAGE/path
        obj = {'schema_version': '0.1.0', 'artifact_id': f'EN-05:partial-forcing:1.0.0:{name}',
               'artifact_type': 'ThermalPartialInformationLatticeCertificate', 'project_id': 'EN-05',
               'producer_version': revision, 'payload_schema': f'en05/partial-forcing/{name}/1.0.0',
               'payload_path': str(payload.relative_to(OWNER)), 'payload_sha256': record.sha(payload),
               'units': UNITS, 'evidence_class': 'derived', 'limitations': study['limits'],
               'provenance': {'created_at': created, 'producer_revision': revision, 'source_refs': sources,
                              'parent_artifact_ids': [parent['artifact_id']]}}
        assert not errors(obj)
        payloads[PREFIX+name+'.artifact.json'] = obj
        for case, mutation in [('hash', {'payload_sha256': '0'*64}), ('producer', {'producer_version': 'main'}),
                               ('units', {'units': {**UNITS, 'useful_heat': 'W'}}),
                               ('source', {'provenance': {**obj['provenance'], 'source_refs': sources[:-1]}})]:
            found = errors({**obj, **mutation})
            assert found, (name, case)
            rejections.append({'role': name, 'case': case, 'rejected': True, 'structured_errors': found})
    return payloads, rejections


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    a = cli.parse_args()
    paths = {n: STAGE/(n+'.json' if n == 'freeze' else 'results/'+n+'.json') for n in ('freeze', 'study', 'audit')}
    pins = {n: record.sha(path) for n, path in paths.items()}
    p = record.checked(pins['freeze'])
    s, proof = record.load(paths['study']), record.load(paths['audit'])
    assert s['status'] == proof['status'] == 'PASS' and s['counts'] == proof['counts']
    assert pins['freeze'] == s['freeze_sha256'] == proof['freeze_sha256'] and pins['study'] == proof['study_sha256']
    assert proof['independent_all_series_and_decisions_match'] is True
    name = PREFIX+'portable.json'
    created = record.load(OUT/name)['created_at'] if a.check else datetime.now(timezone.utc).isoformat()
    derived, refusals = contracts(s, created)
    data = analysis(s, pins['study'], p)
    derived[name] = {'status': 'PASS', 'created_at': created, 'pins': pins, 'checks': refusals,
                     'artifact_sha256': {n: record.digest(v) for n, v in derived.items()},
                     'analysis_sha256': record.digest(data), 'physical_validation': False}
    derived[PREFIX+'analysis.json'] = data
    if not a.check:
        assert all(not (OUT/n).exists() for n in derived)
    for n, document in derived.items():
        if a.check:
            assert (OUT/n).read_bytes() == record.encoded(document), n
        else:
            record.write(OUT/n, document)
    print('PASS: comparison summary, three FND-01 envelopes, twelve artifact refusals')


if __name__ == '__main__':
    main()
