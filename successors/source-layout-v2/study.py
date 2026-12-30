"""Verify the frozen publication and optionally reconstruct it outside the checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    path = Path(name)
    require(path.parts and not path.is_absolute() and '..' not in path.parts
            and '.git' not in path.parts and path.as_posix() == name
            and '\\' not in name, f'unsafe path: {name}')
    return path


def read(root, name, link=None):
    path = root / relative(name)
    require(path.parent.resolve() == path.parent, f'linked directory: {name}')
    if link is not None:
        require(path.is_symlink() and os.readlink(path) == link, f'wrong link: {name}')
        return link.encode()
    require(not path.is_symlink() and path.is_file(), f'missing or linked input: {name}')
    return path.read_bytes()


def measure(target=None):
    frozen = read(HERE, 'freeze.json')
    protocol = json.loads(frozen)
    for name in ('study.py', 'inputs.sha256', 'bindings.json'):
        require(sha(read(HERE, name)) == protocol['sha256'][name], f'freeze mismatch: {name}')
    binding = json.loads(read(HERE, 'bindings.json'))
    moved, links = binding['locations'], binding['symlinks']
    expectations = {}
    for row in read(HERE, 'inputs.sha256').decode().splitlines():
        digest, name = row.split('  ', 1)
        relative(name)
        require(name not in expectations, f'duplicate input: {name}')
        expectations[name] = digest
    require(moved.keys() <= expectations.keys() and links.keys() <= expectations.keys(),
            'unknown relocation or symlink')
    require(len({moved.get(p, p) for p in expectations}) == len(expectations), 'aliased inputs')
    consumers = {}
    for source, records in binding['consumers'].items():
        for record in records:
            consumers.setdefault(record, []).append(source)
    require(consumers.keys() <= expectations.keys(), 'unregistered record')
    checked = 0
    for name, digest in expectations.items():
        current = moved.get(name, name)
        data = read(ROOT, current, links.get(name))
        require(sha(data) == digest, f'content mismatch: {current}')
        for source in consumers.get(name, ()):
            require(expectations[source].encode() in data, f'missing digest: {name} -> {source}')
            checked += 1
        if target is not None and name not in links:
            out = target / name
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open('xb') as stream:
                stream.write(data)
    for name, link in links.items():
        dest = os.path.normpath(os.path.join(os.path.dirname(name), link))
        require(not os.path.isabs(link) and dest in expectations and dest not in links,
                f'unregistered link target: {name}')
        if target is not None:
            out = target / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.symlink_to(link)
            require(out.resolve() == target / dest, f'link outside export: {name}')
    return {'study': protocol['study'], 'revision': protocol['revision'],
            'freeze_sha256': sha(frozen), 'published_entries': len(expectations),
            'relocated_entries': len(moved), 'symlinks': len(links),
            'bound_inputs': len(binding['consumers']), 'consumer_records': len(consumers),
            'digest_checks': checked, 'mismatches': 0}


def replay(target=None):
    result = measure(target)
    require(result == json.loads(read(HERE, 'results/study.json')), 'recorded result differs')
    return result


def stage(destination):
    root = destination.parent.resolve(strict=True)
    require(destination.name not in ('', '.', '..') and not root.is_relative_to(ROOT),
            'choose a new directory outside the checkout')
    output = root / destination.name
    require(not os.path.lexists(output), f'destination exists: {output}')
    with tempfile.TemporaryDirectory(dir=root) as work:
        result = replay(Path(work))
        # Reserve the final name exclusively. Only replace our own empty directory.
        output.mkdir(mode=0o700)
        try:
            os.replace(work, output)
        except OSError:
            output.rmdir()
            raise
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('measure', help='print observations without updating the receipt')
    commands.add_parser('replay', help='check the observations against the frozen result')
    commands.add_parser('stage', help='verify and export the original files').add_argument(
        'destination', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'stage':
            result = stage(args.destination)
        else:
            result = measure() if args.command == 'measure' else replay()
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f'replay rejected: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
