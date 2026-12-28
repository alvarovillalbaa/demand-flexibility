"""Bracket tolerable adversarial forcing-report errors on the frozen EN-05 roles."""

from collections import Counter
from fractions import Fraction as Q
import importlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.parent/'noisy-forcing-v1'

sys.path.insert(0, str(PARENT))
import record
import study

CERT, REFUSE, ABSENT = record.CERT, record.REFUSE, record.ABSENT
UNKNOWN = 'UNRESOLVED_DECODER_OR_ARITHMETIC'
ORDER = {status: i for i, status in enumerate((CERT, UNKNOWN, REFUSE))}


def search(probe, floor, ceiling):
    """Return largest certified index and smallest excluded index on the grid."""
    record.need(probe(floor) == CERT and probe(ceiling) == REFUSE, 'proven search endpoints')
    low, high = floor, ceiling
    while high-low > 1:
        mid = (low+high)//2
        if probe(mid) == CERT:
            low = mid
        else:
            high = mid
    certified = low
    if probe(certified+1) == REFUSE:
        return certified, certified+1
    low, high = certified+1, ceiling
    while high-low > 1:
        mid = (low+high)//2
        if probe(mid) == REFUSE:
            high = mid
        else:
            low = mid
    return certified, high


def checkpoint_limit(card, forcing, row, channel, gamma):
    """Certified upper bound from successor-temperature span alone."""
    H = Q(card['H_kw_K'])
    target = Q(card['checkpoint_temperature_c'])
    eps = Q(row['epsilon_c'])
    band = min(eps, Q(card['temperature_max_c'])-target) - max(-eps, Q(card['temperature_min_c'])-target)
    limits = []
    for node in card['checkpoint_indices']:
        if not node or not study.signal_for(row['mode'], node-1, True):
            continue
        selected = forcing[node-1]
        outdoor = 2*H*Q(selected['outdoor_halfwidth_K'])
        gain = 2*Q(selected['internal_halfwidth_kw'])
        visible, hidden = (outdoor, gain) if channel == record.OUTDOOR else (gain, outdoor)
        if visible:
            limits.append({'receiving_node': node, 'visible_heat_width_kw': visible, 'hidden_heat_width_kw': hidden,
                           'ratio_lower': (band/gamma[1]-hidden)/visible,
                           'ratio_upper': (band/gamma[0]-hidden)/visible})
    return limits


def classify_cohort(p, parent, baseline):
    channels = p['signal_orders']
    classes = Counter()
    cohort = []
    for old, linked in zip(baseline, parent['rows'], strict=True):
        record.need(all(linked[k] == v for k, v in record.old.identity(old).items()), 'parent row identity')
        level = linked['levels'][-1]
        record.need(level['fraction'] == '1/2' and level['complete'], 'halfwidth endpoint')
        at_half = {x for n in channels for x in level['channels'][n]['statuses']}
        hidden = set(linked['old_statuses'])
        record.need(len(at_half) == len(hidden) == 1, 'same cohort for both channels and decoders')
        at_half, hidden = at_half.pop(), hidden.pop()
        record.need((at_half, hidden) in ((CERT, CERT), (REFUSE, REFUSE), (ABSENT, ABSENT), (CERT, REFUSE)),
                    'all source roles explained by endpoint certificates')
        if at_half == CERT and hidden == REFUSE:
            cohort.append((old, linked))
            classes['added'] += 1
        else:
            classes[at_half] += 1
    record.need(len(baseline) == p['source_roles'] and len(cohort) == p['added_roles'], 'frozen cohort size')
    return classes, cohort


def channel_study(engine, p, card, forcing, old, channel):
    denominator = p['fraction_denominator']
    errors = [Q(e) for e in p['decoder_errors_K']]
    cap, step, eps = (Q(old[k]) for k in ('event_cap_kw', 'heat_quantum_kw', 'epsilon_c'))
    probes = {}

    def evaluate(index):
        if index not in probes:
            fraction = Q(index, denominator)
            mode = old['mode']
            outer = study.walk(engine, forcing, cap, step, eps, mode, channel, fraction, False, Q(0))
            inside = [study.walk(engine, forcing, cap, step, eps, mode, channel, fraction, True, error)
                      for error in errors]
            study.nested(inside[0], outer)
            study.nested(inside[1], inside[0])
            probes[index] = {
                'index': index,
                'statuses': [record.old.decision(nodes, outer) for nodes in inside],
                'node_series_sha256': [record.digest(nodes) for nodes in (outer, *inside)],
                'latest_empty_outer_node': max((j for j, nodes in enumerate(outer) if not nodes), default=None)
            }
        return probes[index]

    bounds = []
    checkpoint = checkpoint_limit(card, forcing, old, channel, engine.coeff['gamma'])
    for d, error in enumerate(errors):
        low, high = search(lambda i: evaluate(i)['statuses'][d], p['start_index'], p['end_index'])
        lo, hi = Q(low, denominator), Q(high, denominator)
        record.need(all(lo <= row['ratio_upper'] for row in checkpoint), 'checkpoint spread consistency')
        bounds.append({'decoder_error_K': error, 'certified_index': low, 'refused_index': high,
                       'width': hi-lo, 'refusal_precedes_spread_upper': bool(checkpoint) and
                       hi < min(row['ratio_lower'] for row in checkpoint)})
    ordered = [probes[i] for i in sorted(probes)]
    for d in range(len(errors)):
        observed = [ORDER[row['statuses'][d]] for row in ordered]
        record.need(observed == sorted(observed), 'monotone certificate/refusal audit')
    return {'bounds': bounds, 'checkpoint_limits': checkpoint, 'probes': ordered}


def execute(pin, p, implementation):
    for name, sha in p['source_files_sha256'].items():
        record.bound(OWNER, name, sha)
    parent_pin = p['source_files_sha256']['successors/noisy-forcing-v1/freeze.json']
    parent_proto = record.checked(parent_pin)
    for name in ('source_roles', 'signal_orders', 'decoder_errors_K', 'state_bits'):
        record.need(p[name] == parent_proto[name], 'preserve source domain '+name)
    parent = record.load(PARENT/'results/study.json')
    audit = record.load(PARENT/'results/audit.json')
    record.need(parent['status'] == audit['status'] == 'PASS' and parent['counts'] == audit['counts'] and
                parent['freeze_sha256'] == audit['freeze_sha256'] == parent_pin and
                audit['study_sha256'] == record.sha(PARENT/'results/study.json'), 'audited endpoint provenance')
    _, card, profiles, baseline = record.source(parent_proto)
    classes, cohort = classify_cohort(p, parent, baseline)
    engine = importlib.import_module(implementation).Engine(card, p['state_bits'])
    rows = []
    for old, linked in cohort:
        forcing = profiles[old['profile_id']]['rows']
        channels = {channel: channel_study(engine, p, card, forcing, old, channel) for channel in p['signal_orders']}
        rows.append({**record.old.identity(old), 'parent_row_sha256': record.digest(linked), 'channels': channels})
    branches = [channel for row in rows for channel in row['channels'].values()]
    bounds = [b for channel in branches for b in channel['bounds']]
    counts = {
        'source_roles': dict(classes),
        'roles_by_cap': dict(Counter(row['role'] for row in rows)),
        'bounds': len(bounds), 'probes': sum(len(c['probes']) for c in branches),
        'wider_than_one_cell': sum(b['refused_index']-b['certified_index'] > 1 for b in bounds),
        'refusal_precedes_spread_upper': sum(b['refusal_precedes_spread_upper'] for b in bounds)
    }
    return {'status': 'PASS', 'version': p['version'], 'freeze_sha256': pin, 'counts': counts, 'rows': rows,
            'denominator': p['fraction_denominator'], 'physical_validation': False,
            'new_measurements': 0, 'operating_authority': 'none'}
