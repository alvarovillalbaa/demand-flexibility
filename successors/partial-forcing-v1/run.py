"""Retain the first calculation and replay both numerical implementations."""
import argparse
import json

import comparison
import record


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=['capture', 'replay'])
    cli.add_argument('phase', choices=['study', 'audit'])
    cli.add_argument('--freeze-sha256', required=True)
    cli.add_argument('--study-sha256')
    cli.add_argument('--audit-sha256')
    a = cli.parse_args()
    p = record.checked(a.freeze_sha256)
    directory = record.HERE/'results'
    path = directory/(a.phase+'.json')
    study = directory/'study.json'
    if a.phase == 'audit':
        assert record.sha(study) == a.study_sha256
    if a.mode == 'capture':
        record.write(directory/('first-'+a.phase+'-attempt.json'),
                     {'freeze_sha256': a.freeze_sha256, 'study_sha256': a.study_sha256, 'exclusive': True})
    if a.phase == 'study':
        import primary as implementation
    else:
        import independent as implementation
    result = comparison.run(a.freeze_sha256, p, implementation.Engine, implementation.ResourceLimit)
    if a.phase == 'audit':
        assert record.encoded(result) == study.read_bytes(), 'independent complete series differ'
        result = {'status': 'PASS', 'study_sha256': a.study_sha256, 'freeze_sha256': a.freeze_sha256,
                  'counts': result['counts'], 'independent_all_series_and_decisions_match': True,
                  'physical_validation': False}
    if a.mode == 'capture':
        record.write(path, result)
    else:
        expected = a.study_sha256 if a.phase == 'study' else a.audit_sha256
        assert record.sha(path) == expected and path.read_bytes() == record.encoded(result), 'exact phase replay'
    print(json.dumps({'status': 'PASS', 'counts': result['counts'], 'sha256': record.sha(path)}, sort_keys=True))


if __name__ == '__main__':
    main()
