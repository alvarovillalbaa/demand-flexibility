"""Source-compatible rational path witnesses for the retained exact theorem."""
from fractions import Fraction as Q
import kernel
import record


def classify(case, forcing, card, cap, step):
    target, H = Q(card['checkpoint_temperature_c']), Q(card['H_kw_K'])
    if Q(case.get('epsilon_c', '0')) != 0:
        raise ValueError('exact-recovery classification requires a zero service band')
    if Q(card['initial_temperature_c']) != target or H <= 0 or Q(card['C_kwh_K']) <= 0 or Q(card['dt_h']) <= 0:
        raise ValueError('equal rational initial/target and positive RC constants required')
    if step <= 0:
        raise ValueError('positive heat lattice required')
    if [row['index'] for row in forcing['rows']] != list(range(len(forcing['rows']))) or max(card['checkpoint_indices']) != len(forcing['rows']):
        raise ValueError('complete ordered horizon ending at the final checkpoint required')
    path = [{'quarter': row['index'], 'outdoor_c': Q(row['outdoor_c']), 'internal_kw': Q(row['internal_kw'])}
            for row in forcing['rows']]
    commands = []
    for row in forcing['rows']:
        j = row['index']
        outdoor, gain = Q(row['outdoor_c']), Q(row['internal_kw'])
        hold = H*(target-outdoor)-gain
        reason = None
        if (hold/step).denominator != 1:
            reason = 'OFF_GRID_HOLD'
        else:
            gain_half, outdoor_half = Q(row['internal_halfwidth_kw']), Q(row['outdoor_halfwidth_K'])
            if gain_half > 0:
                gain += min(gain_half/2, step/3)
                hold = H*(target-outdoor)-gain
                reason = 'OFF_GRID_HOLD'
            elif outdoor_half > 0:
                outdoor += min(H*outdoor_half/2, step/3)/H
                hold = H*(target-outdoor)-gain
                reason = 'OFF_GRID_HOLD'
        P = cap if 72 <= j < 80 else Q(13)
        maximum = (kernel.physical_heat_limit(card, outdoor, P)/step).__floor__()
        if reason is None and not 0 <= hold/step <= maximum:
            reason = 'HOLD_OUTSIDE_PHYSICAL_ACTIONS'
        if reason is not None:
            checkpoint = next((node for node in card['checkpoint_indices'] if node > j), None)
            if checkpoint is None:
                raise ValueError('forcing after final checkpoint is outside this source contract')
            path[j] = {'quarter': j, 'outdoor_c': outdoor, 'internal_kw': gain}
            return {'status': 'IDEAL_LATTICE_EXACT_RECOVERY_OBSTRUCTION', 'reason': reason,
                    'quarter': j, 'checkpoint': checkpoint, 'forcing_witness': path[j],
                    'required_hold_kw': hold, 'path_sha256': record.digest(path),
                    'all_other_forcing_rows_are_nominal': True,
                    'argument': 'The selected rational path has a held equilibrium that no allowed rational grid command can make equal to the target;the retained transcendental-decay polynomial theorem excludes exact recovery for every adaptive grid sequence.'}
        commands.append({'quarter': j, 'heat_kw': hold})
    return {'status': 'EXACT_GRID_HOLD', 'commands': commands, 'path_sha256': record.digest(path),
            'state_report_used': False, 'argument': 'Every nominal held equilibrium equals the target under an admitted grid command;the state remains exactly at its initial target independently of the state report.'}
