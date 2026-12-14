"""Calculate rigorous checkpoint limits caused by discrete heat commands."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BRACKETS = HERE.parent/'forcing-threshold-v1'
sys.path.insert(0, str(BRACKETS))
from thresholds import checkpoint_limit, classify_cohort, record


def lattice_limit(spread, quantum):
    visible = spread['visible_heat_width_kw']
    if spread['ratio_upper'] >= 1:
        return None
    lattice_penalty = quantum/visible
    return {'lower': spread['ratio_lower']-lattice_penalty,
            'upper': spread['ratio_upper']-lattice_penalty, 'lattice_penalty': lattice_penalty}


def evaluate(pin):
    frozen_path = BRACKETS/'freeze.json'
    record.need(record.sha(frozen_path) == pin, 'bound threshold protocol')
    frozen = record.load(frozen_path)
    for name, digest in frozen['files_sha256'].items():
        record.bound(BRACKETS, name, digest)
    p = record.load(BRACKETS/'protocol.json')
    for name, digest in p['source_files_sha256'].items():
        record.bound(HERE.parents[1], name, digest)
    parent_proto = record.checked(p['source_files_sha256']['successors/noisy-forcing-v1/freeze.json'])
    parent = record.load(record.HERE/'results/study.json')
    _, card, profiles, baseline = record.source(parent_proto)
    classes, cohort = classify_cohort(p, parent, baseline)
    from primary import Engine
    from independent import Engine as IndependentEngine
    gamma = Engine(card, p['state_bits']).coeff['gamma']
    record.need(IndependentEngine(card, p['state_bits']).coeff['gamma'] == gamma, 'independent gamma enclosure')
    rows = []
    counts = Counter()
    for old, linked in cohort:
        forcing = profiles[old['profile_id']]['rows']
        step = Q(old['heat_quantum_kw'])
        channels = {}
        for channel in p['signal_orders']:
            local = checkpoint_limit(card, forcing, old, channel, gamma)
            records = [{**c, 'lattice_limit': lattice_limit(c, step)} for c in local]
            upper = min((c['lattice_limit']['upper'] for c in records if c['lattice_limit'] is not None), default=None)
            record.need(upper is None or upper >= Q(1, 2), 'consistency with parent certificate')
            channels[channel] = {'checkpoints': records, 'most_restrictive_upper_ratio': upper}
        counts['added_roles'] += 1
        if any(c['most_restrictive_upper_ratio'] is not None for c in channels.values()):
            counts['roles_with_lattice_checkpoint_ceiling'] += 1
            counts['included_' + old['role']] += 1
            counts['quantum_' + old['heat_quantum_kw']] += 1
        rows.append({**record.old.identity(old), 'parent_row_sha256': record.digest(linked), 'channels': channels})
    return {'status': 'PASS', 'version': 'en05/forcing-lattice-obstruction/1.0.0',
            'source_threshold_protocol_sha256': pin, 'source_classes': dict(classes), 'counts': dict(counts),
            'gamma_K_per_kw': gamma, 'rows': rows, 'physical_validation': False,
            'operating_authority': 'none', 'new_measurements': 0}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=('capture', 'replay'))
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--threshold-freeze-sha256', required=True)
    cli.add_argument('--analysis-sha256')
    args = cli.parse_args()
    freeze = HERE/'freeze.json'
    record.need(record.sha(freeze) == args.freeze_sha256, 'bound lattice obstruction protocol')
    frozen = record.load(freeze)
    record.need(frozen['threshold_freeze_sha256'] == args.threshold_freeze_sha256 and
                frozen['before_first_complete_analysis'], 'frozen analytic assumptions')
    for name, digest in frozen['files_sha256'].items():
        record.bound(HERE, name, digest)
    if args.mode == 'capture':
        record.write(HERE/'results/first-attempt.json',
                     {'freeze_sha256': args.freeze_sha256,
                      'threshold_freeze_sha256': args.threshold_freeze_sha256, 'exclusive': True})
    answer = evaluate(args.threshold_freeze_sha256)
    path = HERE/'results/analysis.json'
    if args.mode == 'capture':
        record.write(path, answer)
    else:
        record.need(record.sha(path) == args.analysis_sha256 and path.read_bytes() == record.encoded(answer),
                    'exact analytical replay')
    print(record.encoded({'counts': answer['counts'], 'analysis_sha256': record.sha(path)}).decode().strip())


if __name__ == '__main__':
    main()
