"""Strict bounded records and the unchanged data-only EN05 source reader."""
from fractions import Fraction as Q
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
VERSION = 'en05/lattice-feedback/1.0.0'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pack(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {key: pack(item) for key, item in value.items()}
    return [pack(item) for item in value] if isinstance(value, (tuple, list)) else value


def encoded(value):
    return (json.dumps(pack(value), sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def load(path):
    return decode(Path(path).read_bytes())


def write(path, value):
    raw = encoded(value)
    if len(raw) > 8388608:
        raise ValueError('8MiB report cap')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)


def source():
    path = OWNER/'successors/rational-recovery-v1/record.py'
    spec = importlib.util.spec_from_file_location('_feedback_source_data_only', path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result.source()


def checked(pin):
    assert sha(HERE/'freeze.json') == pin
    source_binding = load(HERE/'source-binding.json')
    for base, mapping in [(HERE, load(HERE/'freeze.json')['files_sha256']),
                          (OWNER, source_binding['owner_files']), (ROOT, source_binding['workspace_files'])]:
        for name, expected in mapping.items():
            rel, path = Path(name), base/name
            assert not rel.is_absolute() and '..' not in rel.parts and not path.is_symlink()
            assert path.resolve().is_relative_to(base) and sha(path) == expected, name
    return load(HERE/'protocol.json')


def tape(value, mode):
    raw = encoded(value)
    if len(raw) > 134217728:
        raise ValueError('128MiB canonical proof tape cap')
    path = HERE/'results/tape.json.gz'
    if mode == 'capture':
        compressed = gzip.compress(raw, mtime=0)
        if len(compressed) > 16777216:
            raise ValueError('16MiB compressed proof tape cap')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(compressed)
    else:
        with gzip.open(path, 'rb') as stream:
            assert stream.read(134217729) == raw
    return {'path': 'results/tape.json.gz', 'canonical_bytes': len(raw), 'canonical_sha256': hashlib.sha256(raw).hexdigest(),
            'gzip_bytes': path.stat().st_size, 'gzip_sha256': sha(path)}


def read_tape(binding):
    assert binding['path'] == 'results/tape.json.gz'
    path = HERE/binding['path']
    assert not path.is_symlink() and path.stat().st_size == binding['gzip_bytes'] <= 16777216
    assert sha(path) == binding['gzip_sha256']
    with gzip.open(path, 'rb') as stream:
        raw = stream.read(134217729)
    assert len(raw) == binding['canonical_bytes'] <= 134217728
    assert hashlib.sha256(raw).hexdigest() == binding['canonical_sha256']
    result = decode(raw)
    assert encoded(result) == raw
    return result
