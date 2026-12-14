"""Reconstruct every proof with separate set/electrical/exponential arithmetic."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import json
import sys

import independent as audit
import record


def accumulate(totals, values):
    for key, value in values.items():
        if key == 'maximum_components':
            totals[key] = max(totals[key], value)
        elif key != 'nodes':
            totals[key] += value


def verify_exact(proof, forcing, engine, cap, quantum):
    rows = forcing['rows']
    path = [{'quarter': row['index'], 'outdoor_c': Q(row['outdoor_c']), 'internal_kw': Q(row['internal_kw'])} for row in rows]
    if proof['status'] == 'EXACT_GRID_HOLD':
        assert set(proof) == {'status', 'commands', 'path_sha256', 'state_report_used', 'argument'}
        assert proof['state_report_used'] is False and len(proof['commands']) == len(rows)
        for row, command in zip(rows, proof['commands'], strict=True):
            assert Q(row['outdoor_halfwidth_K']) == Q(row['internal_halfwidth_kw']) == 0
            j = row['index']
            expected = engine.H*(engine.target-Q(row['outdoor_c']))-Q(row['internal_kw'])
            P = cap if j in range(72, 80) else Q(13)
            assert command == record.pack({'quarter': j, 'heat_kw': expected})
            assert (expected/quantum).denominator == 1
            assert 0 <= expected/quantum <= engine.maximum_index(Q(row['outdoor_c']), P, quantum)
        assert proof['argument'] == 'Every nominal held equilibrium equals the target under an admitted grid command;the state remains exactly at its initial target independently of the state report.'
    else:
        assert proof['status'] == 'IDEAL_LATTICE_EXACT_RECOVERY_OBSTRUCTION'
        assert set(proof) == {'status', 'reason', 'quarter', 'checkpoint', 'forcing_witness', 'required_hold_kw',
                              'path_sha256', 'all_other_forcing_rows_are_nominal', 'argument'}
        j = proof['quarter']
        assert type(j) is int and 0 <= j < len(rows)
        assert proof['checkpoint'] == min(node for node in engine.card['checkpoint_indices'] if node > j)
        witness, row = proof['forcing_witness'], rows[j]
        assert set(witness) == {'quarter', 'outdoor_c', 'internal_kw'} and witness['quarter'] == j
        o, g = Q(witness['outdoor_c']), Q(witness['internal_kw'])
        assert abs(o-Q(row['outdoor_c'])) <= Q(row['outdoor_halfwidth_K'])
        assert abs(g-Q(row['internal_kw'])) <= Q(row['internal_halfwidth_kw'])
        required = engine.H*(engine.target-o)-g
        assert required == Q(proof['required_hold_kw'])
        P = cap if j in range(72, 80) else Q(13)
        if proof['reason'] == 'OFF_GRID_HOLD':
            assert (required/quantum).denominator != 1
        else:
            assert proof['reason'] == 'HOLD_OUTSIDE_PHYSICAL_ACTIONS'
            assert not 0 <= required/quantum <= engine.maximum_index(o, P, quantum)
        path[j] = {'quarter': j, 'outdoor_c': o, 'internal_kw': g}
        assert proof['all_other_forcing_rows_are_nominal'] is True
        assert proof['argument'] == 'The selected rational path has a held equilibrium that no allowed rational grid command can make equal to the target;the retained transcendental-decay polynomial theorem excludes exact recovery for every adaptive grid sequence.'
    assert proof['path_sha256'] == record.digest(path)


def verify_proof(proof, case, forcing, engine, cap, quantum, error, inner, coefficients, finer):
    assert set(proof) <= {'status', 'reason', 'nodes', 'operations', 'coefficients'}
    assert proof['coefficients'] == record.pack(coefficients)
    epsilon, count = Q(case['epsilon_c']), len(forcing['rows'])
    nodes = [None]*(count+1)
    current = audit.grid(engine.service(epsilon, count), 128, inner)
    nodes[count] = current
    operations, reason = [], None
    try:
        for j in reversed(range(count)):
            common = audit.common_at(case['mode'], j)
            P = cap if j in range(72, 80) else Q(13)
            current, stats = engine.predecessor(current, coefficients, forcing['rows'][j], P, quantum,
                                                 common, inner, error if inner else Q(0), 128)
            current = audit.grid(audit.meet(current, engine.service(epsilon, j)), 128, inner)
            nodes[j] = current
            operations.append({'quarter': j, 'committed': common, 'cap_kw': P, **stats})
    except audit.ResourceLimit as exc:
        reason = str(exc)
    expected = {'status': 'COMPLETE' if reason is None else 'UNRESOLVED_RESOURCE', 'nodes': nodes,
                'operations': operations, 'coefficients': coefficients}
    if reason is not None:
        expected['reason'] = reason
    assert proof == record.pack(expected), 'complete primary node/operation reconstruction'
    fine_checks = 0
    for j in range(count):
        if nodes[j] is None:
            continue
        common = audit.common_at(case['mode'], j)
        P = cap if j in range(72, 80) else Q(13)
        comparison = dict(finer)
        if inner:
            comparison['nu_mid'] = coefficients['nu_mid']
            primary_padding = max(abs(v-coefficients['nu_mid']) for v in coefficients['nu'])*max(map(abs, engine.domain))+coefficients['nu_mid']*error
            fine_padding = max(abs(v-coefficients['nu_mid']) for v in finer['nu'])*max(map(abs, engine.domain))+coefficients['nu_mid']*error
            primary_scaled = audit.scale_target(nodes[j+1], coefficients['gamma'], True, primary_padding)
            finer_scaled = audit.scale_target(nodes[j+1], finer['gamma'], True, fine_padding)
            assert audit.contained(primary_scaled, finer_scaled), 'primary selector target not covered by fine coefficients'
        try:
            fine, _ = engine.predecessor(nodes[j+1], comparison, forcing['rows'][j], P, quantum,
                                          common, inner, error if inner else Q(0), 192)
            fine = audit.grid(audit.meet(fine, engine.service(epsilon, j)), 192, inner)
        except audit.ResourceLimit:
            raise AssertionError('independent finer local proof exceeded its resource bound')
        assert audit.contained(nodes[j], fine) if inner else audit.contained(fine, nodes[j])
        fine_checks += 1
    return {'nodes': nodes, 'primary_transition_sets': len(operations), 'finer_local_inclusions': fine_checks,
            'retained_node_sets': sum(value is not None for value in nodes),
            'maximum_components': max((len(value) for value in nodes if value is not None), default=0)}


def verify_role(row, case, forcing, engine, which, quantum, errors, coefficients, finer):
    cap = case['parent_cap_upper_kw'] if which == 'capped' else '13'
    base = {key: case[key] for key in ['case_id', 'profile_id', 'mode', 'epsilon_c', 'parent_status',
                                     'parent_wrapper_sha256', 'physical_asset_id', 'control_variable']}
    base.update(role=which, event_cap_kw=cap, heat_quantum_kw=str(quantum), source_profile_sha256=record.digest(forcing))
    assert set(row) == set(base) | {'outer', 'inner', 'exact_recovery'}
    assert all(row[key] == value for key, value in base.items())
    assert len(row['inner']) == len(errors)
    for branch, error in zip(row['inner'], errors, strict=True):
        assert set(branch) == {'state_decoder_error_K', 'status', 'proof'} and branch['state_decoder_error_K'] == str(error)
    totals = Counter()
    if cap is None:
        assert row['outer'] is row['exact_recovery'] is None
        assert all(branch['status'] == 'PARENT_ROLE_UNAVAILABLE' and branch['proof'] is None for branch in row['inner'])
        return totals
    cap = Q(cap)
    if Q(case['epsilon_c']) == 0:
        assert row['outer'] is None
        verify_exact(row['exact_recovery'], forcing, engine, cap, quantum)
        status = ('CERTIFIED_FINITE_LATTICE_POLICY' if row['exact_recovery']['status'] == 'EXACT_GRID_HOLD'
                  else 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION')
        assert all(branch['status'] == status and branch['proof'] is None for branch in row['inner'])
        totals['exact_recovery_roles'] += 1
        return totals
    assert row['exact_recovery'] is None and row['outer'] is not None
    outer = verify_proof(row['outer'], case, forcing, engine, cap, quantum, Q(0), False, coefficients, finer)
    accumulate(totals, outer)
    initial = Q(engine.card['initial_temperature_c'])-engine.target
    previous = None
    for branch, error in zip(row['inner'], errors, strict=True):
        proof = branch['proof']
        inner = verify_proof(proof, case, forcing, engine, cap, quantum, error, True, coefficients, finer)
        accumulate(totals, inner)
        for small, large in zip(inner['nodes'], outer['nodes'], strict=True):
            assert small is None or large is None or audit.contained(small, large)
        if previous is not None:
            for small, large in zip(inner['nodes'], previous['nodes'], strict=True):
                assert small is None or large is None or audit.contained(small, large)
        good = proof['status'] == 'COMPLETE' and audit.member(inner['nodes'][0], initial)
        bad = row['outer']['status'] == 'COMPLETE' and not audit.member(outer['nodes'][0], initial)
        assert not (good and bad)
        expected = ('CERTIFIED_FINITE_LATTICE_POLICY' if good else 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION' if bad
                    else 'UNRESOLVED_RESOURCE' if 'UNRESOLVED_RESOURCE' in [proof['status'], row['outer']['status']]
                    else 'UNRESOLVED_DECODER_OR_ARITHMETIC')
        assert branch['status'] == expected
        previous = inner
    return totals


def header(report, protocol, pin):
    assert set(report) == {'status', 'version', 'freeze_sha256', 'source_study_sha256', 'source_contract_sha256',
                           'counts', 'tape', 'state_decoder_error_K', 'source_raw_files_reopened',
                           'all_original_caps_bands_and_information_preserved', 'physical_validation', 'new_measurements',
                           'energy_savings_established', 'optimal_policy_or_cap', 'finite_policy_capture_executed',
                           'native_or_consumer_admission', 'operating_authority', 'limits'}
    assert report['status'] == 'PASS' and report['version'] == record.VERSION and report['freeze_sha256'] == pin
    assert report['limits'] == protocol['limits'] and report['state_decoder_error_K'] == protocol['state_decoder_error_K']
    assert report['all_original_caps_bands_and_information_preserved'] is True
    for key in ['physical_validation', 'energy_savings_established', 'optimal_policy_or_cap',
                'finite_policy_capture_executed', 'native_or_consumer_admission']:
        assert report[key] is False
    assert report['new_measurements'] == 0 and report['operating_authority'] == 'none'
    counts = report['counts']
    assert counts['source_contracts'] == 72 and counts['source_profiles'] == 6
    assert counts['role_queries'] == 576 and counts['decoder_variants'] == 1152
    assert set(counts['status_counts']) <= set(protocol['classification'])
    assert all(type(value) is int and value >= 0 for value in counts['status_counts'].values())
    assert sum(counts['status_counts'].values()) == 1152
    assert counts['positive_band_inner_kernel_records'] == 2*counts['positive_band_outer_kernel_records']
    unavailable = counts['status_counts'].get('PARENT_ROLE_UNAVAILABLE', 0)
    assert unavailable % 2 == 0
    assert counts['positive_band_outer_kernel_records']+counts['exact_recovery_roles']+unavailable//2 == 576


def verify(report, protocol, pin):
    assert all(name not in sys.modules for name in ['kernel', 'exact_recovery', 'study'])
    header(report, protocol, pin)
    source, tape = record.source(), record.read_tape(report['tape'])
    assert report['source_study_sha256'] == source['source_study_sha256']
    assert report['source_contract_sha256'] == source['source_contract_sha256']
    assert report['source_raw_files_reopened'] == source['source_raw_files'] == 25
    engine = audit.Engine(source['card'])
    assert Q(source['card']['H_kw_K'])*Q(source['card']['dt_h'])/Q(source['card']['C_kwh_K']) == Q(1, 100)
    assert Q(source['card']['initial_temperature_c']) == engine.target
    fine_decay = audit.signed_decay()
    scale = 2**128
    primary_decay = (Q((fine_decay[0]*scale).__floor__(), scale), Q(-((-fine_decay[1]*scale).__floor__()), scale))
    coefficients = audit.coefficients(primary_decay, engine.H)
    finer = audit.coefficients(fine_decay, engine.H)
    assert set(tape) == {'rows'} and len(tape['rows']) == 576
    errors = list(map(Q, protocol['state_decoder_error_K']))
    at, totals, statuses = 0, Counter(), Counter()
    outer_count = inner_count = exact_count = 0
    for case in source['cases']:
        forcing = source['profiles'][case['profile_id']]
        for which in protocol['cap_roles']:
            for quantum in map(Q, protocol['heat_quanta_kw']):
                row = tape['rows'][at]
                accumulate(totals, verify_role(row, case, forcing, engine, which, quantum, errors, coefficients, finer))
                statuses.update(branch['status'] for branch in row['inner'])
                outer_count += row['outer'] is not None
                inner_count += sum(branch['proof'] is not None for branch in row['inner'])
                exact_count += row['exact_recovery'] is not None
                at += 1
                if at % 24 == 0:
                    print(json.dumps({'independently_checked_lattice_feedback_roles': at}), flush=True)
    counts = {'source_contracts': 72, 'source_profiles': 6, 'role_queries': at,
              'decoder_variants': 2*at, 'status_counts': dict(statuses),
              'positive_band_outer_kernel_records': outer_count, 'positive_band_inner_kernel_records': inner_count,
              'exact_recovery_roles': exact_count}
    assert report['counts'] == counts
    return {'status': 'PASS', 'version': record.VERSION, 'freeze_sha256': pin, 'counts': counts,
            'independent_checks': dict(totals), 'independent_signed_decay_192bits': record.pack(fine_decay),
            'primary_controller_midpoint_preserved': True, 'primary_model_or_study_imported': False,
            'shared_source_rational_primitives_and_written_set_recursion': True,
            'new_measurements': 0, 'physical_validation': False, 'operating_authority': 'none'}


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['capture', 'replay'])
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--study-sha256', required=True)
    cli.add_argument('--audit-sha256')
    args = cli.parse_args()
    protocol = record.checked(args.freeze_sha256)
    path = record.HERE/'results/study.json'
    assert record.sha(path) == args.study_sha256
    result = verify(record.load(path), protocol, args.freeze_sha256)
    result['study_sha256'] = args.study_sha256
    target = record.HERE/'results/audit.json'
    if args.mode == 'capture':
        record.write(target, result)
    else:
        assert record.sha(target) == args.audit_sha256 and target.read_bytes() == record.encoded(result)
    print(json.dumps({'status': 'PASS', 'counts': result['counts'], 'audit_sha256': record.sha(target)}))
