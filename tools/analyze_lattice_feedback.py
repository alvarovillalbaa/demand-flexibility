"""Complete role/decoder/node/analytic tables;no energy or physical inference."""
import argparse
from collections import Counter
import csv
from fractions import Fraction as Q
import hashlib
import io
from pathlib import Path
import sys

OWNER = Path(__file__).resolve().parents[1]
STAGE = OWNER/'successors/lattice-feedback-v1'
OUT = OWNER/'docs/results/2026/11-21'
sys.path.insert(0, str(STAGE))
import independent
import record

FREEZE = 'f95078100f7492d61e28612d5c5ad109e0c84e651feb1abd2ba53b679edcedd5'


def pins():
    value = record.load(OUT/'lattice-feedback-pins.json')
    assert set(value) == {'freeze.json', 'results/study.json', 'results/audit.json'}
    assert value['freeze.json'] == FREEZE
    for name, digest in value.items():
        assert record.sha(STAGE/name) == digest
    record.checked(FREEZE)
    return value


def table_bytes(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def maximum_components(proof):
    return max((len(value) for value in proof['nodes'] if value is not None), default=0) if proof else None


def node_info(proof, node):
    value = proof['nodes'][node] if proof else None
    return {'count': len(value) if value is not None else None,
            'lo': value[0][0] if value else None, 'hi': value[-1][1] if value else None,
            'sha256': record.digest(value) if value is not None else None}


def initial_membership(proof):
    if proof is None or proof['nodes'][0] is None:
        return None
    return independent.member([tuple(map(Q, pair)) for pair in proof['nodes'][0]], Q(0))


def analyze():
    scientific = pins()
    d, a = [record.load(STAGE/name) for name in ['results/study.json', 'results/audit.json']]
    assert d['status'] == a['status'] == 'PASS' and a['study_sha256'] == scientific['results/study.json']
    assert d['counts'] == a['counts']
    p, tape, source = record.load(STAGE/'protocol.json'), record.read_tape(d['tape']), record.source()
    assert len({row['physical_asset_id'] for row in source['cases']}) == 1
    assert len({row['control_variable'] for row in source['cases']}) == 1
    old_path = OWNER/'successors/lattice-hold-v1/results/study.json'
    old = record.load(old_path)
    old_index = {(row['case_id'], row['role'], Q(row['heat_quantum_kw'])): row for row in old['roles']}
    assert len(old_index) == 576 and old['status'] == 'PASS'
    roles, branches, checkpoints, exact_rows = [], [], [], []
    gained = Counter()
    for row in tape['rows']:
        identity = {key: row[key] for key in ['case_id', 'profile_id', 'mode', 'epsilon_c', 'role', 'heat_quantum_kw']}
        parent = old_index[row['case_id'], row['role'], Q(row['heat_quantum_kw'])]
        assert all(parent[key] == row[key] for key in ['profile_id', 'mode', 'epsilon_c', 'event_cap_kw', 'parent_status'])
        exact = row['exact_recovery']
        roles.append({**identity, 'event_cap_kw': row['event_cap_kw'], 'parent_status': row['parent_status'],
                      'source_case_sha256': row['parent_wrapper_sha256'], 'old_memoryless_status': parent['status'],
                      'exact_decoder_status': row['inner'][0]['status'], 'bounded_decoder_status': row['inner'][1]['status'],
                      'outer_proof_status': row['outer']['status'] if row['outer'] else None,
                      'analytic_recovery_kind': exact['status'] if exact else None})
        for branch in row['inner']:
            error, proof = branch['state_decoder_error_K'], branch['proof']
            if parent['status'] == 'CERTIFIED_POLICY':
                assert branch['status'] != 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION', 'old valid grid policy cannot be ideally obstructed'
            if parent['status'] == 'REFUTED_POLICY' and branch['status'] == 'CERTIFIED_FINITE_LATTICE_POLICY':
                gained[error, row['role']] += 1
            kind = 'NUMERICAL_KERNEL' if row['outer'] else 'EXACT_INITIAL_ARGUMENT' if exact else 'PARENT_UNAVAILABLE'
            branches.append({**identity, 'state_decoder_error_K': error, 'status': branch['status'],
                             'old_memoryless_status': parent['status'], 'proof_kind': kind,
                             'inner_initial_component_count': len(proof['nodes'][0]) if proof and proof['nodes'][0] is not None else None,
                             'inner_initial_contains_zero': initial_membership(proof),
                             'outer_initial_component_count': len(row['outer']['nodes'][0]) if row['outer'] and row['outer']['nodes'][0] is not None else None,
                             'outer_initial_contains_zero': initial_membership(row['outer']),
                             'inner_max_components': maximum_components(proof), 'outer_max_components': maximum_components(row['outer']),
                             'inner_complete': proof['status'] == 'COMPLETE' if proof else None,
                             'outer_complete': row['outer']['status'] == 'COMPLETE' if row['outer'] else None})
            for node in source['card']['checkpoint_indices']:
                inner_node, outer_node = node_info(proof, node), node_info(row['outer'], node)
                applies = (exact['status'] == 'EXACT_GRID_HOLD' or node >= exact['checkpoint']) if exact else None
                checkpoints.append({**identity, 'state_decoder_error_K': error, 'node': node, 'status': branch['status'],
                                    'proof_kind': kind, 'inner_components': inner_node['count'],
                                    'inner_min_deviation_K': inner_node['lo'], 'inner_max_deviation_K': inner_node['hi'],
                                    'inner_kernel_sha256': inner_node['sha256'], 'outer_components': outer_node['count'],
                                    'outer_min_deviation_K': outer_node['lo'], 'outer_max_deviation_K': outer_node['hi'],
                                    'outer_kernel_sha256': outer_node['sha256'], 'analytic_argument_applies': applies})
        if exact:
            witness = exact.get('forcing_witness', {})
            exact_rows.append({**identity, 'kind': exact['status'], 'quarter': exact.get('quarter'),
                               'checkpoint': exact.get('checkpoint'), 'reason': exact.get('reason'),
                               'witness_outdoor_c': witness.get('outdoor_c'), 'witness_internal_kw': witness.get('internal_kw'),
                               'required_hold_kw': exact.get('required_hold_kw'), 'forcing_path_sha256': exact['path_sha256'],
                               'hold_command_rows': len(exact.get('commands', [])),
                               'hold_commands_sha256': record.digest(exact['commands']) if 'commands' in exact else None})
    assert (len(roles), len(branches), len(checkpoints), len(exact_rows)) == (576, 1152, 2304, d['counts']['exact_recovery_roles'])
    assert dict(Counter(row['status'] for row in branches)) == d['counts']['status_counts']
    strata = []
    for quantum in p['heat_quanta_kw']:
        for which in p['cap_roles']:
            for mode in ['observe_current', 'commit_event_heat', 'commit_all_heat']:
                for epsilon in ['0', '0.0199', '0.02', '0.05']:
                    for error in p['state_decoder_error_K']:
                        chosen = [row for row in branches if (row['heat_quantum_kw'], row['role'], row['mode'], row['epsilon_c'], row['state_decoder_error_K']) == (quantum, which, mode, epsilon, error)]
                        assert len(chosen) == 6
                        strata.append({'heat_quantum_kw': quantum, 'role': which, 'mode': mode, 'epsilon_c': epsilon,
                                       'state_decoder_error_K': error, 'source_profile_roles': 6,
                                       'old_memoryless_certificates': sum(row['old_memoryless_status'] == 'CERTIFIED_POLICY' for row in chosen),
                                       **{status: sum(row['status'] == status for row in chosen) for status in p['classification']}})
    tables = {'lattice-feedback-roles.csv': roles, 'lattice-feedback-decoders.csv': branches,
              'lattice-feedback-checkpoints.csv': checkpoints, 'lattice-feedback-exact.csv': exact_rows,
              'lattice-feedback-strata.csv': strata}
    payloads = {name: table_bytes(rows) for name, rows in tables.items()}
    contract_path = OWNER/'successors/finite-thermal-policy-v1/source-contract.json'
    contract = record.load(contract_path)
    parent_paths = {key: contract[key] for key in ['parent_study_path', 'parent_independent_path']}
    lineage = {'version': record.VERSION, 'scientific_pins': scientific,
               'source_contract': {'path': str(contract_path.relative_to(OWNER)), 'sha256': record.sha(contract_path)},
               'parent_study': {'workspace_path': parent_paths['parent_study_path'], 'sha256': record.sha(OWNER.parent/parent_paths['parent_study_path'])},
               'parent_independent': {'workspace_path': parent_paths['parent_independent_path'], 'sha256': record.sha(OWNER.parent/parent_paths['parent_independent_path'])},
               'memoryless_study': {'path': str(old_path.relative_to(OWNER)), 'sha256': record.sha(old_path)},
               'proof_tape': {'path': str((STAGE/d['tape']['path']).relative_to(OWNER)), 'sha256': d['tape']['gzip_sha256']},
               'data_only_reader': {'path': 'successors/rational-recovery-v1/record.py', 'sha256': record.sha(OWNER/'successors/rational-recovery-v1/record.py')},
               'transitive_workspace_source_files': contract['workspace_files_sha256'],
               'physical_asset_id': source['cases'][0]['physical_asset_id'], 'control_variable': source['cases'][0]['control_variable'],
               'new_independent_units': 0, 'source_cases_reused': 72, 'new_measurements': 0, 'operating_authority': 'none'}
    by_decoder = {error: dict(Counter(row['status'] for row in branches if row['state_decoder_error_K'] == error)) for error in p['state_decoder_error_K']}
    by_quantum_role_decoder = [{'heat_quantum_kw': quantum, 'role': which, 'state_decoder_error_K': error,
                               'status_counts': dict(Counter(row['status'] for row in branches if (row['heat_quantum_kw'], row['role'], row['state_decoder_error_K']) == (quantum, which, error)))}
                              for quantum in p['heat_quanta_kw'] for which in p['cap_roles'] for error in p['state_decoder_error_K']]
    result = {'status': 'PASS', 'version': record.VERSION, 'scientific_pins': scientific, 'counts': d['counts'],
              'independent_checks': a['independent_checks'], 'by_decoder': by_decoder,
              'by_quantum_role_decoder': by_quantum_role_decoder,
              'new_certificates_where_old_policy_refuted': [{'state_decoder_error_K': error, 'role': which, 'count': gained[error, which]} for error in p['state_decoder_error_K'] for which in p['cap_roles']],
              'certified_zero_band_branches': sum(row['status'] == 'CERTIFIED_FINITE_LATTICE_POLICY' and Q(row['epsilon_c']) == 0 for row in branches),
              'CSV': {name: {'rows': len(rows), 'cells': sum(len(row) for row in rows), 'sha256': hashlib.sha256(payloads[name]).hexdigest()} for name, rows in tables.items()},
              'lineage_sha256': record.digest(lineage), 'state_report_error_is_calibrated_sensor_precision': False,
              'physical_validation': False, 'energy_savings_established': False, 'optimal_policy_or_cap': False}
    return result, payloads, lineage


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    value, payloads, lineage = analyze()
    for name, obj in [('lattice-feedback-analysis.json', value), ('lattice-feedback-lineage.json', lineage)]:
        if args.check:
            assert (OUT/name).read_bytes() == record.encoded(obj)
        else:
            record.write(OUT/name, obj)
    for name, raw in payloads.items():
        if args.check:
            assert (OUT/name).read_bytes() == raw
        else:
            with (OUT/name).open('xb') as stream:
                stream.write(raw)
    print(record.encoded({'status': 'PASS', 'CSV_rows': sum(row['rows'] for row in value['CSV'].values()),
                          'CSV_cells': sum(row['cells'] for row in value['CSV'].values()),
                          'by_decoder': value['by_decoder']}).decode(), end='')
