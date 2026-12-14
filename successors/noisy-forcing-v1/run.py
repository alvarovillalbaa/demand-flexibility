"""Capture the first complete matrix and replay both numerical implementations."""
import argparse
import json

import record
import study


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=['capture', 'replay'])
    cli.add_argument('phase', choices=['study', 'audit'])
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--study-sha256')
    cli.add_argument('--audit-sha256')
    args = cli.parse_args()
    protocol = record.checked(args.freeze_sha256)
    directory = record.HERE/'results'
    path = directory/(args.phase+'.json')
    primary_path = directory/'study.json'
    if args.phase == 'audit' or args.mode == 'replay':
        record.need(record.sha(primary_path) == args.study_sha256, 'primary study identity')
    if args.phase == 'audit' and args.mode == 'replay':
        record.need(record.sha(path) == args.audit_sha256, 'independent audit identity')
    if args.mode == 'capture':
        record.write(directory/('first-'+args.phase+'-attempt.json'),
                     {'freeze_sha256': args.freeze_sha256, 'study_sha256': args.study_sha256, 'exclusive': True})
    if args.phase == 'study':
        import primary as implementation
    else:
        import independent as implementation
    result = study.run(args.freeze_sha256, protocol, implementation.Engine, implementation.ResourceLimit)
    if args.phase == 'audit':
        record.need(record.encoded(result) == primary_path.read_bytes(), 'independent complete comparison')
        result = {'status': 'PASS', 'study_sha256': args.study_sha256, 'freeze_sha256': args.freeze_sha256,
                  'counts': result['counts'], 'independent_all_series_and_decisions_match': True,
                  'physical_validation': False}
    if args.mode == 'capture':
        record.write(path, result)
    else:
        record.need(path.read_bytes() == record.encoded(result), 'exact phase replay')
    print(json.dumps({'status': 'PASS', 'counts': result['counts'], 'sha256': record.sha(path)}, sort_keys=True))


if __name__ == '__main__':
    main()
