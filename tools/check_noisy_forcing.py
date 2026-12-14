"""Validate the bounded-report outcomes and produce portable evidence."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

OWNER = Path(__file__).resolve().parents[1]
OUT = OWNER/'docs/results/2026/11-24'
STAGE = OWNER/'successors/noisy-forcing-v1'
PREFIX = 'noisy-forcing-'
sys.path.insert(0, str(STAGE))
sys.path.insert(0, str(OWNER.parent/'research-contracts/src'))
import record
import study
from research_contracts import validate, verify_payloads

UNITS = {'useful_heat': 'kW', 'electric_power': 'kW', 'temperature_difference': 'K', 'relative_report_error': '1'}
PARENT = OUT/'partial-forcing-study.artifact.json'
PATHS = {'freeze': STAGE/'freeze.json', 'study': STAGE/'results/study.json', 'audit': STAGE/'results/audit.json'}


def verify(result, audit, exact, p, pins):
    need = record.need
    need(result['status'] == audit['status'] == 'PASS' and result['version'] == record.VERSION,
         'accepted study and independent audit')
    need(result['freeze_sha256'] == audit['freeze_sha256'] == pins['freeze'] and
         audit['study_sha256'] == pins['study'] and audit['counts'] == result['counts'] and
         audit['independent_all_series_and_decisions_match'] is True, 'linked all-series audit')
    need(result['parent_pins'] == record.PINS and result['limits'] == p['limits'] and result['units'] == p['units'],
         'frozen role lineage and units')
    need(result['physical_validation'] is audit['physical_validation'] is False and result['new_measurements'] == 0
         and result['operating_authority'] == 'none', 'synthetic scope')
    rows = result['rows']
    need(len(rows) == len(exact['rows']) == p['source_roles'], 'complete roles')
    for row, previous in zip(rows, exact['rows'], strict=True):
        need(row['source_exact_row_sha256'] == record.digest(previous) and
             all(row[k] == previous[k] for k in ('case_id', 'role', 'heat_quantum_kw', 'mode', 'method', 'old_statuses')),
             'same source role')
        need([v['fraction'] for v in row['levels']] == p['forcing_error_fractions_of_halfwidth'],
             'registered error ratios')
        for channel in p['signal_orders']:
            need(row['exact_statuses'][channel] == previous[channel]['statuses'], 'exact comparator statuses')
            for level in row['levels']:
                cell = level['channels'][channel]
                if row['method'] == 'NUMERIC_BOTH_CHANNELS':
                    need(level['complete'] and len(cell['inner']) == len(p['decoder_errors_K']) and
                         all(len(v['nodes_sha256']) == 64 for v in [cell['outer'], *cell['inner']]), 'complete node evidence')
                    inner = [[tuple(map(Q, box)) for box in v['initial_intervals_K']] for v in cell['inner']]
                    outer = [tuple(map(Q, box)) for box in cell['outer']['initial_intervals_K']]
                    need(cell['statuses'] == [record.old.decision([v], [outer]) for v in inner], 'initial-state verdict')
                else:
                    need(level['complete'] and cell['statuses'] == row['exact_statuses'][channel] and
                         cell['inner'] is cell['outer'] is None, 'reused source verdict')
    need(result['counts'] == study.summary(rows, p) and result['counts']['resource_refusals'] == 0, 'complete summary')


def analysis(result, pins, p):
    rows = result['rows']
    groups = {}
    for i, fraction in enumerate(p['forcing_error_fractions_of_halfwidth']):
        levels = [row['levels'][i] for row in rows if row['method'] == 'NUMERIC_BOTH_CHANNELS']
        equality = all(level['channels'][record.GAIN] == level['channels'][record.OUTDOOR] for level in levels)
        channels = {}
        for channel in p['signal_orders']:
            comparisons = {}
            for k, decoder in enumerate(p['decoder_errors_K']):
                survived, dropped = [], []
                for row in rows:
                    sharp = row['exact_statuses'][channel][k]
                    hidden = row['old_statuses'][k]
                    actual = row['levels'][i]['channels'][channel]['statuses'][k]
                    if sharp == record.CERT and hidden != record.CERT:
                        group = survived if actual == record.CERT else dropped
                        group.append([row['case_id'], row['role'], row['heat_quantum_kw']])
                comparisons[decoder] = {'retained': survived, 'lost': dropped,
                                        'retained_by_cap': dict(Counter(x[1] for x in survived)),
                                        'lost_by_cap': dict(Counter(x[1] for x in dropped)),
                                        'retained_by_heat_quantum_kw': dict(Counter(x[2] for x in survived)),
                                        'lost_by_heat_quantum_kw': dict(Counter(x[2] for x in dropped))}
            channels[channel] = comparisons
        groups[fraction] = {'absolute_outdoor_error_K': fraction, 'absolute_gain_error_kw': Q(fraction)/5,
                            'strict_outer_nodes': sum(level['strict_outer_nodes'] for level in levels),
                            'all_channel_series_and_verdicts_equal': equality, 'channels': channels}
    return {'status': 'PASS', 'pins': pins, 'counts': result['counts'], 'by_report_error': groups,
            'method_counts': dict(Counter(row['method'] for row in rows)),
            'necessary_checkpoint_halfwidth_K': result['necessary_checkpoint_halfwidth_K'],
            'physical_validation': False, 'new_measurements': 0}


def artifact_errors(document, revision, sources, parent_id):
    errors = validate(document, 'artifact', root=OWNER) + verify_payloads(document, root=OWNER)
    for key, expected in [('units', UNITS), ('producer_version', revision), ('evidence_class', 'derived')]:
        if document[key] != expected:
            errors.append({'code': 'noisy_forcing_'+key, 'path': key})
    source = document['provenance']
    if (source['source_refs'], source['parent_artifact_ids'], source['producer_revision']) != (sources, [parent_id], revision):
        errors.append({'code': 'noisy_forcing_sources', 'path': 'provenance'})
    return errors


def artifacts(result, pins, created):
    parent = record.load(PARENT)
    assert parent['payload_sha256'] == record.PINS['results/study.json']
    assert not validate(parent, 'artifact', root=OWNER) and not verify_payloads(parent, root=OWNER)
    sources = ['urn:sha256:'+h for h in record.PINS.values()]
    revision = 'sha256:'+pins['freeze']
    parent_id = parent['artifact_id']
    provenance = {'created_at': created, 'producer_revision': revision, 'source_refs': sources,
                  'parent_artifact_ids': [parent_id]}
    outputs, refusals = {}, []
    for phase, payload in PATHS.items():
        envelope = {'schema_version': '0.1.0', 'artifact_id': f'EN-05:noisy-forcing:1.0.0:{phase}',
                    'artifact_type': 'ThermalBoundedReportLatticeCertificate', 'project_id': 'EN-05',
                    'producer_version': revision, 'payload_schema': f'en05/noisy-forcing/{phase}/1.0.0',
                    'payload_path': str(payload.relative_to(OWNER)), 'payload_sha256': pins[phase],
                    'units': UNITS, 'evidence_class': 'derived', 'limitations': result['limits'],
                    'provenance': provenance}
        assert not artifact_errors(envelope, revision, sources, parent_id)
        outputs[PREFIX+phase+'.artifact.json'] = envelope
        for label, edit in [('hash', {'payload_sha256': '0'*64}),
                            ('units', {'units': {**UNITS, 'useful_heat': 'W'}}),
                            ('revision', {'producer_version': 'main'}),
                            ('source', {'provenance': {**provenance, 'source_refs': sources[:-1]}})]:
            errors = artifact_errors({**envelope, **edit}, revision, sources, parent_id)
            assert errors, (phase, label)
            refusals.append({'role': phase, 'case': label, 'rejected': True, 'structured_errors': errors})
    return outputs, refusals


def report_controls(result, audit, exact, p, pins):
    first = result['rows'][0]
    level = first['levels'][0]
    bad_level = {**level, 'fraction': '3/4'}
    tests = (
        ('missing_role', {**result, 'rows': result['rows'][:-1]}, audit, 'complete roles'),
        ('wrong_ratio', {**result, 'rows': [{**first, 'levels': [bad_level, first['levels'][1]]},
                                          *result['rows'][1:]]}, audit, 'registered error ratios'),
        ('wrong_comparator', {**result, 'rows': [{**first, 'source_exact_row_sha256': '0'*64},
                                               *result['rows'][1:]]}, audit, 'same source role'),
        ('wrong_audit', result, {**audit, 'study_sha256': '0'*64}, 'linked all-series audit'),
        ('physical_promotion', {**result, 'physical_validation': True}, audit, 'synthetic scope'),
    )
    output = []
    for label, document, supplied_proof, reason in tests:
        try:
            verify(document, supplied_proof, exact, p, pins)
        except ValueError as exc:
            assert str(exc) == reason, label
            output.append({'case': label, 'rejected': True, 'reason': reason})
        else:
            raise ValueError('accepted altered study: '+label)
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    pins = {n: record.sha(path) for n, path in PATHS.items()}
    protocol = record.checked(pins['freeze'])
    result, audit = [record.load(PATHS[n]) for n in ('study', 'audit')]
    exact = record.load(record.PARENT/'results/study.json')
    verify(result, audit, exact, protocol, pins)
    report_name = PREFIX+'portable.json'
    created = record.load(OUT/report_name)['created_at'] if args.check else datetime.now(timezone.utc).isoformat()
    outputs, refusals = artifacts(result, pins, created)
    contrasts = analysis(result, pins, protocol)
    controls = report_controls(result, audit, exact, protocol, pins)
    outputs[report_name] = {'status': 'PASS', 'created_at': created, 'pins': pins, 'checks': refusals,
                            'report_checks': controls, 'artifact_sha256': {n: record.digest(v) for n, v in outputs.items()},
                            'analysis_sha256': record.digest(contrasts), 'physical_validation': False}
    outputs[PREFIX+'analysis.json'] = contrasts
    if not args.check:
        assert all(not (OUT/n).exists() for n in outputs)
    for name, document in outputs.items():
        if args.check:
            assert (OUT/name).read_bytes() == record.encoded(document), name
        else:
            record.write(OUT/name, document)
    print(json.dumps({'status': 'PASS', 'derived_envelopes': 3, 'artifact_refusals': len(refusals),
                      'report_refusals': len(controls), 'physical_validation': False}))


if __name__ == '__main__':
    main()
