"""Capture and independently replay the frozen EN-05 threshold search."""

import argparse
import json

from thresholds import HERE, execute, record


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=('capture', 'replay'))
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--study-sha256')
    cli.add_argument('--audit-sha256')
    args = cli.parse_args()
    freeze = HERE/'freeze.json'
    record.need(record.sha(freeze) == args.freeze_sha256, 'external freeze identity')
    frozen = record.load(freeze)
    record.need(frozen['before_first_complete_matrix'], 'protocol frozen before the first complete search')
    for name, sha in frozen['files_sha256'].items():
        record.bound(HERE, name, sha)
    protocol = record.load(HERE/'protocol.json')
    record.need(frozen['version'] == protocol['version'] and
                frozen['source_files_sha256'] == protocol['source_files_sha256'], 'frozen provenance')
    results = HERE/'results'
    study_path, audit_path = (results/f'{name}.json' for name in ('study', 'audit'))
    if args.mode == 'capture':
        record.write(results/'first-attempt.json', {'freeze_sha256': args.freeze_sha256, 'exclusive': True})
    else:
        record.need(record.sha(study_path) == args.study_sha256 and record.sha(audit_path) == args.audit_sha256,
                    'scientific artifact identities')
    first = execute(args.freeze_sha256, protocol, 'primary')
    if args.mode == 'capture':
        record.write(study_path, first)
    else:
        record.need(record.encoded(first) == study_path.read_bytes(), 'byte-exact study replay')
    print(json.dumps({'phase': 'primary', 'counts': first['counts']}), flush=True)
    second = execute(args.freeze_sha256, protocol, 'independent')
    record.need(record.encoded(first) == record.encoded(second), 'independent study comparison')
    pins = {'study': record.sha(study_path)}
    audit = {'status': 'PASS', 'independent_probe_series_match': True, 'counts': first['counts'],
             'study_sha256': pins['study'], 'freeze_sha256': args.freeze_sha256, 'physical_validation': False}
    if args.mode == 'capture':
        record.write(audit_path, audit)
    else:
        record.need(record.encoded(audit) == audit_path.read_bytes(), 'byte-exact audit replay')
    pins['audit'] = record.sha(audit_path)
    print(json.dumps({'status': 'PASS', 'counts': first['counts'], 'scientific_sha256': pins}, sort_keys=True))


if __name__ == '__main__':
    main()
