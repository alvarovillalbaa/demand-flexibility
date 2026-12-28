"""Matched full-horizon comparison over the frozen thermal source roles."""
from fractions import Fraction as Q
import json

import record


def new_order(mode, j, channel):
    return channel if mode == 'commit_all_heat' or mode == 'commit_event_heat' and 72 <= j < 80 else None


def walk(engine, forcing, cap, step, eps, mode, channel, inner, error):
    nodes = [None] * 193
    nodes[-1] = engine.restrict([engine.domain], eps, 192, inner)
    for j in range(191, -1, -1):
        cap_now = cap if 72 <= j < 80 else Q(13)
        current = engine.state(nodes[j+1], forcing[j], cap_now, step, new_order(mode, j, channel), inner, error)
        nodes[j] = engine.restrict(current, eps, j, inner)
    return nodes


def subset(left, right):
    i = 0
    for lo, hi in left:
        while i < len(right) and right[i][1] < lo:
            i += 1
        if i == len(right) or not right[i][0] <= lo <= hi <= right[i][1]:
            return False
    return True


def prior_nodes(proof):
    assert proof['status'] == 'COMPLETE' and len(proof['nodes']) == 193
    return [[tuple(map(Q, window)) for window in node] for node in proof['nodes']]


def channel_report(outer, inner):
    return {'statuses': [record.decision(branch, outer) for branch in inner], 'outer': record.node_series(outer),
            'inner': [record.node_series(nodes) for nodes in inner]}


def check_nesting(before, gain, outdoor):
    for left, middle, right in zip(before, gain, outdoor, strict=True):
        assert subset(left, middle) and subset(middle, right)


def role(card, profiles, old, p, engine, limit):
    previous = [b['status'] for b in old['inner']]
    result = {**record.identity(old), 'old_statuses': previous, 'strict_outer_nodes': 0,
              'strict_initial_outer_inclusion': False, 'constant_action_ceiling': None}
    forcing = profiles[old['profile_id']]['rows']
    if old['event_cap_kw'] is None or old['exact_recovery'] is not None:
        result['method'] = 'REUSED_EXACT_RECOVERY' if old['exact_recovery'] is not None else 'UNAVAILABLE_PARENT_CAP'
        result['exact_recovery_sha256'] = record.digest(old['exact_recovery']) if old['exact_recovery'] else None
        for signal in p['signal_orders']:
            result[signal] = {'statuses': previous, 'outer': None, 'inner': [None, None]}
        return result
    old_outer = prior_nodes(old['outer'])
    old_inner = [prior_nodes(branch['proof']) for branch in old['inner']]
    assert [record.decision(branch, old_outer) for branch in old_inner] == previous
    relevant = [j for j, row in enumerate(forcing) if Q(row['outdoor_halfwidth_K']) and new_order(old['mode'], j, True)]
    if not relevant:
        result['method'] = 'REUSED_IDENTICAL_INFORMATION'
        for signal in p['signal_orders']:
            result[signal] = channel_report(old_outer, old_inner)
        return result
    assert Q(card['initial_temperature_c']) == Q(card['checkpoint_temperature_c'])
    cap, step, eps = (Q(old[k]) for k in ('event_cap_kw', 'heat_quantum_kw', 'epsilon_c'))
    errors = list(map(Q, p['decoder_errors_K']))
    constant = True
    for j in relevant:
        outdoor, radius = Q(forcing[j]['outdoor_c']), Q(forcing[j]['outdoor_halfwidth_K'])
        budget = cap if 72 <= j < 80 else Q(13)
        if engine.maximum_index(outdoor-radius, budget, step) != engine.maximum_index(outdoor+radius, budget, step):
            constant = False
            break
    result['constant_action_ceiling'] = constant
    try:
        outside, inside = {}, {}
        for signal in p['signal_orders']:
            outside[signal] = walk(engine, forcing, cap, step, eps, old['mode'], signal, False, Q(0))
            inside[signal] = [walk(engine, forcing, cap, step, eps, old['mode'], signal, True, e) for e in errors]
            for large, exact, rounded in zip(outside[signal], *inside[signal], strict=True):
                assert subset(rounded, exact) and subset(exact, large)
    except limit:
        result['method'] = 'RESOURCE_REFUSAL'
        for signal in p['signal_orders']:
            result[signal] = {'statuses': ['UNRESOLVED_RESOURCE']*2, 'outer': None, 'inner': [None, None]}
        return result
    result['method'] = 'NUMERIC_BOTH_CHANNELS'
    gain, outdoor = outside[record.GAIN], outside[record.OUTDOOR]
    check_nesting(old_outer, gain, outdoor)
    for before, a, b in zip(old_inner, inside[record.GAIN], inside[record.OUTDOOR], strict=True):
        check_nesting(before, a, b)
    if constant:
        assert gain == outdoor and inside[record.GAIN] == inside[record.OUTDOOR]
    result['strict_outer_nodes'] = sum(a != b for a, b in zip(gain, outdoor, strict=True))
    result['strict_initial_outer_inclusion'] = gain[0] != outdoor[0]
    for signal in p['signal_orders']:
        result[signal] = channel_report(outside[signal], inside[signal])
    return result


def run(pin, p, engine_type, limit):
    card, profiles, previous = record.source(p)
    engine = engine_type(card, p['state_bits'])
    rows = []
    for old in previous:
        try:
            rows.append(role(card, profiles, old, p, engine, limit))
        except (AssertionError, ArithmeticError, ValueError, KeyError) as exc:
            raise ValueError((old['case_id'], old['role'], old['heat_quantum_kw'], str(exc))) from exc
        if len(rows) % 144 == 0:
            print(json.dumps({'evaluated_source_roles': len(rows)}), flush=True)
    return {'status': 'PASS', 'version': record.VERSION, 'freeze_sha256': pin,
            'parent_pins': record.PINS, 'decay_enclosure': engine.coeff['decay'], 'counts': record.summary(rows, p),
            'rows': rows, 'limits': p['limits'], 'physical_validation': False,
            'new_measurements': 0, 'operating_authority': 'none'}
