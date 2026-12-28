"""Complete frozen EN05 finite-feedback synthesis;first capture is exclusive."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import json
import time
import traceback

import exact_recovery
import kernel
import record


def contains(intervals, value):
    return any(lo <= value <= hi for lo, hi in intervals)


def subset(left, right):
    return all(any(a <= lo <= hi <= b for a, b in right) for lo, hi in left)


def role(case, forcing, card, which, step, errors, decay):
    cap = case['parent_cap_upper_kw'] if which == 'capped' else '13'
    result = {key: case[key] for key in ['case_id', 'profile_id', 'mode', 'epsilon_c', 'parent_status',
                                        'parent_wrapper_sha256', 'physical_asset_id', 'control_variable']}
    result.update(role=which, event_cap_kw=cap, heat_quantum_kw=str(step),
                  source_profile_sha256=record.digest(forcing), outer=None, exact_recovery=None, inner=[])
    if cap is None:
        result['inner'] = [{'state_decoder_error_K': str(error), 'status': 'PARENT_ROLE_UNAVAILABLE', 'proof': None}
                           for error in errors]
        return result
    cap = Q(cap)
    if Q(case['epsilon_c']) == 0:
        proof = exact_recovery.classify(case, forcing, card, cap, step)
        result['exact_recovery'] = proof
        status = ('CERTIFIED_FINITE_LATTICE_POLICY' if proof['status'] == 'EXACT_GRID_HOLD'
                  else 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION')
        result['inner'] = [{'state_decoder_error_K': str(error), 'status': status, 'proof': None} for error in errors]
        return result
    outer = kernel.synthesize(case, forcing, card, cap, step, Q(0), False, 128, decay)
    result['outer'] = outer
    initial = Q(card['initial_temperature_c'])-Q(card['checkpoint_temperature_c'])
    previous = None
    for error in errors:
        inner = kernel.synthesize(case, forcing, card, cap, step, error, True, 128, decay)
        for node, outer_set in zip(inner['nodes'], outer['nodes'], strict=True):
            if node is not None and outer_set is not None:
                assert subset(node, outer_set), (case['case_id'], which, str(step), 'inner outside outer')
        if previous is not None:
            for small, large in zip(inner['nodes'], previous['nodes'], strict=True):
                if small is not None and large is not None:
                    assert subset(small, large), 'decoder-error inner monotonicity'
        positive = inner['status'] == 'COMPLETE' and contains(inner['nodes'][0], initial)
        negative = outer['status'] == 'COMPLETE' and not contains(outer['nodes'][0], initial)
        assert not (positive and negative)
        if positive:
            status = 'CERTIFIED_FINITE_LATTICE_POLICY'
        elif negative:
            status = 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION'
        elif 'UNRESOLVED_RESOURCE' in [inner['status'], outer['status']]:
            status = 'UNRESOLVED_RESOURCE'
        else:
            status = 'UNRESOLVED_DECODER_OR_ARITHMETIC'
        result['inner'].append({'state_decoder_error_K': str(error), 'status': status, 'proof': inner})
        previous = inner
    return result


def report(rows, binding, source, pin, protocol):
    counts = Counter(branch['status'] for row in rows for branch in row['inner'])
    outer_count = sum(row['outer'] is not None for row in rows)
    inner_count = sum(branch['proof'] is not None for row in rows for branch in row['inner'])
    return {'status': 'PASS', 'version': record.VERSION, 'freeze_sha256': pin,
            'source_study_sha256': source['source_study_sha256'],
            'source_contract_sha256': source['source_contract_sha256'],
            'counts': {'source_contracts': 72, 'source_profiles': 6, 'role_queries': len(rows),
                       'decoder_variants': sum(len(row['inner']) for row in rows), 'status_counts': dict(counts),
                       'positive_band_outer_kernel_records': outer_count,
                       'positive_band_inner_kernel_records': inner_count,
                       'exact_recovery_roles': sum(row['exact_recovery'] is not None for row in rows)},
            'tape': binding, 'state_decoder_error_K': protocol['state_decoder_error_K'],
            'source_raw_files_reopened': source['source_raw_files'],
            'all_original_caps_bands_and_information_preserved': True, 'physical_validation': False,
            'new_measurements': 0, 'energy_savings_established': False, 'optimal_policy_or_cap': False,
            'finite_policy_capture_executed': False, 'native_or_consumer_admission': False,
            'operating_authority': 'none', 'limits': protocol['limits']}


def run(pin, mode):
    protocol = record.checked(pin)
    assert 'status' not in protocol, 'development protocol cannot capture a scientific matrix'
    if mode == 'capture':
        record.write(record.HERE/'results/capture-claim.json', {
            'version': record.VERSION, 'freeze_sha256': pin,
            'started_at': datetime.now(timezone.utc).isoformat(), 'exclusive_first_attempt': True,
            'source_matrix_started': True, 'operating_authority': 'none'})
    rows, began = [], time.monotonic()
    try:
        source = record.source()
        assert len(source['cases']) == 72 and len(source['profiles']) == 6
        assert protocol['role_queries'] == 576 and protocol['decoder_variants'] == 1152
        assert protocol['primary'] == {'state_bits': 128, 'positive_exp_terms': 64}
        decay = kernel.decay()
        errors = list(map(Q, protocol['state_decoder_error_K']))
        assert errors == [Q(0), Q(1, 1048576)]
        for case in source['cases']:
            forcing = source['profiles'][case['profile_id']]
            assert len(forcing['rows']) == 192
            for which in protocol['cap_roles']:
                for step in map(Q, protocol['heat_quanta_kw']):
                    rows.append(role(case, forcing, source['card'], which, step, errors, decay))
                    if len(rows) % 24 == 0:
                        print(json.dumps({'complete_lattice_feedback_roles': len(rows)}), flush=True)
                    if time.monotonic()-began > protocol['phase_wall_seconds']:
                        raise TimeoutError('registered complete feedback phase budget')
        assert len(rows) == 576
        binding = record.tape({'rows': rows}, mode)
        result = report(rows, binding, source, pin, protocol)
    except BaseException as exc:
        if mode == 'capture':
            record.write(record.HERE/'results/capture-failure.json', {
                'status': 'FAIL', 'freeze_sha256': pin, 'complete_roles': len(rows),
                'error_type': type(exc).__name__, 'error': str(exc), 'traceback': traceback.format_exc(),
                'first_claim_retained': True, 'scientific_results_replaced': False})
        raise
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['capture', 'replay'])
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--study-sha256')
    args = cli.parse_args()
    result = run(args.freeze_sha256, args.mode)
    target = record.HERE/'results/study.json'
    if args.mode == 'capture':
        record.write(target, result)
    else:
        assert record.sha(target) == args.study_sha256 and target.read_bytes() == record.encoded(result)
    print(json.dumps({'status': 'PASS', 'counts': result['counts'], 'study_sha256': record.sha(target)}))
