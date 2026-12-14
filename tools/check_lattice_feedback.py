"""Actual certificate/claim corruption refusals and derived FND interchange."""
import argparse
import copy
from datetime import datetime, timezone
from fractions import Fraction as Q
from pathlib import Path
import sys

OWNER = Path(__file__).resolve().parents[1]
STAGE = OWNER/'successors/lattice-feedback-v1'
OUT = OWNER/'docs/results/2026/11-21'
sys.path.insert(0, str(STAGE))
sys.path.insert(0, str(OWNER.parent/'research-contracts/src'))
import audit
import independent
import record
from analyze_lattice_feedback import pins, analyze

UNITS = {'thermal_capacity': 'kWh/K', 'loss_coefficient': 'kW/K', 'heat_quantum': 'kW',
         'useful_heat': 'kW', 'electric_power': 'kW', 'temperature_difference': 'K', 'time': 'h',
         'COP': '1', 'decoder_error': 'K'}


def refused(label, call):
    try:
        call()
    except (AssertionError, ValueError, ArithmeticError, KeyError, IndexError, TypeError, StopIteration) as exc:
        return {'case': label, 'rejected': True,
                'structured_errors': [{'code': 'lattice_feedback_certificate_refused', 'message': str(exc)}]}
    raise AssertionError('corruption admitted: '+label)


def negative(check=False):
    scientific = pins()
    p = record.checked(scientific['freeze.json'])
    d, proof = [record.load(STAGE/name) for name in ['results/study.json', 'results/audit.json']]
    assert proof['status'] == 'PASS' and proof['study_sha256'] == scientific['results/study.json']
    audit.header(d, p, scientific['freeze.json'])
    tape, source = record.read_tape(d['tape']), record.source()
    index = next(i for i, row in enumerate(tape['rows']) if row['outer'] and row['inner'][0]['status'] == 'CERTIFIED_FINITE_LATTICE_POLICY')
    row = tape['rows'][index]
    case = next(case for case in source['cases'] if case['case_id'] == row['case_id'])
    forcing, engine = source['profiles'][case['profile_id']], independent.Engine(source['card'])
    fine_decay = independent.signed_decay()
    scale = 2**128
    primary_decay = (Q((fine_decay[0]*scale).__floor__(), scale), Q(-((-fine_decay[1]*scale).__floor__()), scale))
    primary, finer = independent.coefficients(primary_decay, engine.H), independent.coefficients(fine_decay, engine.H)
    errors = list(map(Q, p['state_decoder_error_K']))

    def verify_role(value):
        return audit.verify_role(value, case, forcing, engine, row['role'], Q(row['heat_quantum_kw']), errors, primary, finer)

    verify_role(row)
    checks = []
    for label, mutate in [
        ('unproved-initial-inner-state', lambda x: x['inner'][0]['proof']['nodes'].__setitem__(0, [['-100', '100']])),
        ('different-controller-midpoint', lambda x: x['inner'][0]['proof']['coefficients'].update(nu_mid='0')),
        ('invalid-outer-decay', lambda x: x['outer']['coefficients']['decay'].__setitem__(0, '0')),
        ('missing-inner-operation', lambda x: x['inner'][0]['proof']['operations'].pop()),
        ('revelation-order-forgery', lambda x: x['inner'][0]['proof']['operations'][0].update(committed=not x['inner'][0]['proof']['operations'][0]['committed'])),
        ('inflated-checkpoint-kernel', lambda x: x['inner'][0]['proof']['nodes'].__setitem__(176, [['-1', '1']])),
        ('false-obstruction-label', lambda x: x['inner'][0].update(status='CERTIFIED_IDEAL_LATTICE_OBSTRUCTION')),
        ('source-cap-substitution', lambda x: x.update(event_cap_kw='999')),
        ('source-heat-quantum-substitution', lambda x: x.update(heat_quantum_kw='0')),
        ('future-forcing-mode', lambda x: x.update(mode='future_forcing')),
        ('different-physical-control', lambda x: x.update(physical_asset_id='another-asset')),
        ('missing-outer-node', lambda x: x['outer']['nodes'].pop())]:
        fake = copy.deepcopy(row)
        mutate(fake)
        checks.append(refused(label, lambda: verify_role(fake)))
    for label, mutate in [
        ('physical-validation-promotion', lambda x: x.update(physical_validation=True)),
        ('energy-saving-promotion', lambda x: x.update(energy_savings_established=True)),
        ('optimal-cap-promotion', lambda x: x.update(optimal_policy_or_cap=True)),
        ('deferred-capture-promotion', lambda x: x.update(finite_policy_capture_executed=True)),
        ('consumer-admission-promotion', lambda x: x.update(native_or_consumer_admission=True)),
        ('measurement-promotion', lambda x: x.update(new_measurements=1)),
        ('missing-role-denominator', lambda x: x['counts'].update(role_queries=575)),
        ('unregistered-sensor-claim', lambda x: x.update(calibrated_sensor_precision=True))]:
        fake = copy.deepcopy(d)
        mutate(fake)
        checks.append(refused(label, lambda: audit.header(fake, p, scientific['freeze.json'])))
    exact_row = next(row for row in tape['rows'] if row['exact_recovery'] and row['exact_recovery']['status'] == 'IDEAL_LATTICE_EXACT_RECOVERY_OBSTRUCTION')
    exact_case = next(case for case in source['cases'] if case['case_id'] == exact_row['case_id'])
    exact_forcing = source['profiles'][exact_case['profile_id']]
    exact = exact_row['exact_recovery']
    for label, mutate in [
        ('false-required-exact-hold', lambda x: x.update(required_hold_kw='0')),
        ('out-of-box-rational-witness', lambda x: x['forcing_witness'].update(internal_kw='1000000')),
        ('false-checkpoint-for-obstruction', lambda x: x.update(checkpoint=0)),
        ('different-rational-path', lambda x: x.update(path_sha256='0'*64))]:
        fake = copy.deepcopy(exact)
        mutate(fake)
        checks.append(refused(label, lambda: audit.verify_exact(fake, exact_forcing, engine, Q(exact_row['event_cap_kw']), Q(exact_row['heat_quantum_kw']))))
    result = {'status': 'PASS', 'targeted_scientific_refusals': len(checks), 'checks': checks,
              'complete_audit_reopened': scientific['results/audit.json'], 'actual_positive_role_rechecked': index,
              'checker_sha256': record.sha(Path(__file__)), 'scientific_pins': scientific,
              'ideal_lattice_obstructions_are_conditional_model_statements': True, 'physical_validation': False}
    target = OUT/'lattice-feedback-negative.json'
    if check:
        assert target.read_bytes() == record.encoded(result)
    else:
        record.write(target, result)
    print(record.encoded({'status': 'PASS', 'targeted_scientific_refusals': len(checks)}).decode(), end='')


def graph(lineage):
    assert lineage == analyze()[2]
    paths = []
    for key in ['source_contract', 'memoryless_study', 'proof_tape', 'data_only_reader']:
        value = lineage[key]
        rel, target = Path(value['path']), OWNER/value['path']
        assert not rel.is_absolute() and '..' not in rel.parts and not target.is_symlink()
        assert target.resolve().is_relative_to(OWNER) and record.sha(target) == value['sha256']
        paths.append(target.resolve())
    for key in ['parent_study', 'parent_independent']:
        value = lineage[key]
        rel, target = Path(value['workspace_path']), OWNER.parent/value['workspace_path']
        assert not rel.is_absolute() and '..' not in rel.parts and not target.is_symlink()
        assert target.resolve().is_relative_to(OWNER.parent) and record.sha(target) == value['sha256']
        paths.append(target.resolve())
    assert len(lineage['transitive_workspace_source_files']) == 25
    for name, expected in lineage['transitive_workspace_source_files'].items():
        rel, target = Path(name), OWNER.parent/name
        assert not rel.is_absolute() and '..' not in rel.parts and not target.is_symlink()
        assert target.resolve().is_relative_to(OWNER.parent) and record.sha(target) == expected
        paths.append(target.resolve())
    return {'payload_bindings_checked': len(paths), 'distinct_payload_paths': len(set(paths)),
            'source_contracts_reused': 72, 'new_independent_units': 0}


def contracts(check=False):
    from research_contracts import validate, verify_payloads
    scientific = pins()
    target = OUT/'lattice-feedback-fnd.json'
    created = record.load(target)['created_at'] if check else datetime.now(timezone.utc).isoformat()
    lineage = record.load(OUT/'lattice-feedback-lineage.json')
    source_graph = graph(lineage)
    prefix = 'successors/lattice-feedback-v1/'
    payloads = [('freeze', prefix+'freeze.json'), ('source-binding', prefix+'source-binding.json'),
                ('study', prefix+'results/study.json'), ('audit', prefix+'results/audit.json'),
                ('tape', prefix+'results/tape.json.gz'), ('analysis', 'docs/results/2026/11-21/lattice-feedback-analysis.json'),
                ('lineage', 'docs/results/2026/11-21/lattice-feedback-lineage.json'),
                ('decoders', 'docs/results/2026/11-21/lattice-feedback-decoders.csv')]

    def errors(obj):
        found = validate(obj, 'artifact', root=OWNER)+verify_payloads(obj, root=OWNER)
        if obj['units'] != UNITS:
            found.append({'code': 'lattice_feedback_units_refused', 'path': 'units'})
        return found

    artifacts, checks = [], []
    for label, payload in payloads:
        obj = {'schema_version': '0.1.0', 'artifact_id': 'EN-05:lattice-feedback:1.0.0:'+label,
               'project_id': 'EN-05', 'artifact_type': 'ConditionalLatticeFeedbackViability',
               'producer_version': 'sha256:'+scientific['freeze.json'], 'payload_schema': 'en05/lattice-feedback/'+label+'/1.0.0',
               'payload_path': payload, 'payload_sha256': record.sha(OWNER/payload), 'units': dict(UNITS), 'evidence_class': 'derived',
               'provenance': {'created_at': created, 'producer_revision': 'sha256:'+scientific['freeze.json'],
                              'source_refs': ['urn:sha256:'+lineage['source_contract']['sha256']], 'parent_artifact_ids': []},
               'limitations': ['Known hypothetical one-zone RC model and all-real independent held forcing rectangles,not physical telemetry,calibrated actuator/sensor precision or hardware control.',
                               'All72source contracts/two cap roles/four quanta and both state-decoder branches are alternatives for one physical/control key,not independent experiments or additive capacity.',
                               'Inner certificates construct finite heat policies under authored error bounds;outer exclusions concern ideal-state lattice strategies under the stated model. Neither is a physical impossibility or optimal-cap claim.',
                               'Zero-band recovery uses the retained rational-command theorem and explicit source-path witnesses;no numerical tolerance or state reset establishes exact equality.',
                               'Every primary node/operation is reconstructed and finer local inclusions checked with the primary controller midpoint preserved. Written set theory,rational primitives and source data remain shared;no formal program proof.',
                               'Full proof sets are not sampled plant executions or energy ledgers. The old large finite-policy capture remains absent and storage-gated. No energy savings,consumer admission,installation,publication,operation or laptop merge.']}
        assert not errors(obj), errors(obj)
        path = OUT/('lattice-feedback-'+label+'.artifact.json')
        if check:
            assert path.read_bytes() == record.encoded(obj)
        else:
            record.write(path, obj)
        artifacts.append({'path': path.name, 'sha256': record.sha(path)})
        for kind in ['hash', 'producer', 'units']:
            fake = copy.deepcopy(obj)
            if kind == 'hash':
                fake['payload_sha256'] = '0'*64
            elif kind == 'producer':
                fake['producer_version'] = 'main'
            else:
                fake['units']['heat_quantum'] = 'kWh'
            found = errors(fake)
            assert found
            checks.append({'artifact': label, 'tamper': kind, 'rejected': True, 'structured_errors': found})
    graph_checks = []
    for label, mutate in [('memoryless-parent', lambda x: x['memoryless_study'].update(sha256='0'*64)),
                          ('transitive-source', lambda x: x['transitive_workspace_source_files'].__setitem__(next(iter(x['transitive_workspace_source_files'])), '0'*64)),
                          ('physical-control-identity', lambda x: x.update(physical_asset_id='another-asset'))]:
        fake = copy.deepcopy(lineage)
        mutate(fake)
        graph_checks.append(refused(label, lambda: graph(fake)))
    result = {'status': 'PASS', 'created_at': created, 'artifacts': artifacts, 'checks': checks,
              'structured_tamper_refusals': len(checks), 'graph_checks': graph_checks, 'source_graph': source_graph,
              'transitive_refusals': len(graph_checks), 'FND_source_changed': False, 'physical_validation': False}
    if check:
        assert target.read_bytes() == record.encoded(result)
    else:
        record.write(target, result)
    print(record.encoded({'status': 'PASS', 'artifacts': len(artifacts), 'tamper_refusals': len(checks)}).decode(), end='')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['negative', 'contracts'])
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    globals()[args.mode](args.check)
