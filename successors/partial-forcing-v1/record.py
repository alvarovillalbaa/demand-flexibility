"""Admit the full unchanged source and record matched partial-information roles."""
from collections import Counter
from fractions import Fraction as Q
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.parent / 'lattice-feedback-v1'
VERSION = 'en05/partial-forcing/1.0.0'
PINS = {
    'freeze.json': 'f95078100f7492d61e28612d5c5ad109e0c84e651feb1abd2ba53b679edcedd5',
    'results/study.json': 'a76b5d552efc03140aeaea0713cf1be480d14d3b69552e1c5325f15ccb41abc3',
    'results/audit.json': '07dcb17c6af40eaec2e554001947cc7186cb5df1446ae4b12c6f6f88f1037b86',
    'results/tape.json.gz': '46aa2f735028e53b21a926693696df5147011a6d4c2cf9277b2cece7faf138dd',
}
OUTDOOR, GAIN = 'outdoor_only', 'gain_only'
CERT, REFUSE = 'CERTIFIED_FINITE_LATTICE_POLICY', 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION'
ABSENT = 'PARENT_ROLE_UNAVAILABLE'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


old = module('_feedback_records', PARENT/'record.py')
sha, load, write, encoded, pack, digest = old.sha, old.load, old.write, old.encoded, old.pack, old.digest


def checked(pin):
    assert sha(HERE/'freeze.json') == pin
    freeze = load(HERE/'freeze.json')
    assert freeze['version'] == VERSION and freeze['before_first_complete_matrix'] is True
    for base, bindings in [(HERE, freeze['files_sha256']), (OWNER, load(HERE/'source-binding.json')['owner_files'])]:
        for name, h in bindings.items():
            path = base/name
            assert not path.is_symlink() and path.resolve().is_relative_to(base) and sha(path) == h, name
    p = load(HERE/'protocol.json')
    assert p['version'] == VERSION and p['source_contracts'] == 72 and p['source_roles'] == 576
    assert p['signal_orders'] == [OUTDOOR, GAIN] and p['state_bits'] == 128
    assert p['decoder_errors_K'] == ['0', '1/1048576'] and p['heat_quanta_kw'] == ['1/1000', '1/100', '1/10', '1']
    return p


def source(p):
    for name, h in PINS.items():
        assert sha(PARENT/name) == h, name
    old.checked(PINS['freeze.json'])
    study, audit = [load(PARENT/f'results/{phase}.json') for phase in ('study', 'audit')]
    assert study['status'] == audit['status'] == 'PASS' and audit['study_sha256'] == PINS['results/study.json']
    assert study['tape']['gzip_sha256'] == PINS['results/tape.json.gz']
    previous = old.read_tape(study['tape'])['rows']
    data = old.source()
    assert len(previous) == p['source_roles'] and len(data['cases']) == p['source_contracts']
    assert study['source_study_sha256'] == data['source_study_sha256']
    card, profiles = data['card'], data['profiles']
    H = Q(card['H_kw_K'])
    for forcing in profiles.values():
        assert all(H*Q(r['outdoor_halfwidth_K']) == Q(r['internal_halfwidth_kw']) for r in forcing['rows'])
    cases = {x['case_id']: x for x in data['cases']}
    profile_hashes = {key: digest(value) for key, value in profiles.items()}
    assert len(previous) == len({(r['case_id'], r['role'], r['heat_quantum_kw']) for r in previous})
    for row in previous:
        case = cases[row['case_id']]
        assert all(row[k] == v for k, v in case.items() if k != 'parent_cap_upper_kw')
        assert row['source_profile_sha256'] == profile_hashes[case['profile_id']]
        assert row['event_cap_kw'] == (case['parent_cap_upper_kw'] if row['role'] == 'capped' else '13')
        assert [x['state_decoder_error_K'] for x in row['inner']] == p['decoder_errors_K']
    return card, profiles, previous


def node_series(nodes):
    return {'nodes_sha256': digest(nodes), 'initial_intervals_K': nodes[0],
            'checkpoint_sha256': [digest(nodes[j]) for j in (176, 192)],
            'components_total': sum(len(v) for v in nodes), 'components_peak': max(map(len, nodes))}


def decision(inside, outside):
    if any(lo <= 0 <= hi for lo, hi in inside[0]):
        return CERT
    if not any(lo <= 0 <= hi for lo, hi in outside[0]):
        return REFUSE
    return 'UNRESOLVED_DECODER_OR_ARITHMETIC'


def identity(old_row):
    return {k: old_row[k] for k in ('case_id', 'profile_id', 'mode', 'epsilon_c', 'role', 'heat_quantum_kw', 'event_cap_kw',
                                    'physical_asset_id', 'control_variable', 'parent_wrapper_sha256')}


def summary(rows, p):
    tally = {}
    for mode in p['signal_orders']:
        for cap in p['cap_roles']:
            for index, error in enumerate(p['decoder_errors_K']):
                cohort = [r for r in rows if r['role'] == cap]
                tally[f'{mode}:{cap}:{error}'] = {
                    'statuses': dict(Counter(r[mode]['statuses'][index] for r in cohort)),
                    'new_certificates': sum(r[mode]['statuses'][index] == CERT and r['old_statuses'][index] != CERT for r in cohort)}
    return {'roles': len(rows), 'decisions': len(rows)*len(p['signal_orders'])*len(p['decoder_errors_K']),
            'numeric_recomputed_roles': sum(r['method'] == 'NUMERIC_BOTH_CHANNELS' for r in rows),
            'strict_initial_outer_inclusions': sum(r['strict_initial_outer_inclusion'] for r in rows),
            'roles_with_any_strict_outer_inclusion': sum(r['strict_outer_nodes'] > 0 for r in rows),
            'outdoor_only_extra_certified_roles': sum(out == CERT and gain != CERT for r in rows
                for out, gain in zip(r[OUTDOOR]['statuses'], r[GAIN]['statuses'], strict=True)),
            'tally': tally}
