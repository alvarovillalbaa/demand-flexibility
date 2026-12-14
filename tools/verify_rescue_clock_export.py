"""Reproduce the aggregate-only decision clocks from an explicit source list."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

OWNER = Path(__file__).resolve().parents[1]
HERE = OWNER / "successors/workplace-ev-rescue-clock-v1"
RESTORED = OWNER / "successors/workplace-ev-rescue-clock-v1.1"
PARENT = OWNER / "successors/workplace-ev-deadline-rescue-v1/results/export-manifest.json"
RECEIPT = OWNER / "docs/results/2026/11-28/workplace-ev-deadline-rescue-verification.json"
SOURCE_PIN = "5cefedfd1a1526f8f4868aec626a2bb6e8915e1c1d1a45ce3eb958eaeb80c31b"

WRAPPER = r'''
import os, pathlib, runpy, socket, sys
original, entry, *args = sys.argv[1:]
owner = pathlib.Path(original)
script = pathlib.Path(entry).resolve()
sys.path.insert(0, str(script.parent))

def owner_path(path):
    return isinstance(path, (str, bytes, os.PathLike)) and pathlib.Path(os.fsdecode(path)).resolve().is_relative_to(owner)

def guard(event, args):
    if event.startswith('socket.') or event in ('os.system', 'subprocess.Popen', 'os.posix_spawn', 'os.fork'):
        raise PermissionError(event)
    if event in ('os.mkdir', 'os.remove', 'os.rmdir', 'os.rename', 'os.link', 'os.symlink', 'os.chmod', 'os.truncate', 'os.utime'):
        raise PermissionError(event)
    if event == 'open':
        path, _, flags = args
        if owner_path(path) or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            raise PermissionError(event)
    if event in ('os.listdir', 'os.scandir') and owner_path(args[0]):
        raise PermissionError(event)

sys.addaudithook(guard)
for probe in (lambda: socket.socket(), lambda: socket.getaddrinfo('example.invalid', 443),
              lambda: (owner / 'README.md').read_bytes(), lambda: pathlib.Path('probe').write_bytes(b'x'),
              lambda: pathlib.Path('probe-dir').mkdir()):
    try:
        probe()
    except PermissionError:
        continue
    raise RuntimeError('isolation probe permitted')
sys.argv = [str(script), *args]
runpy.run_path(str(script), run_name='__main__')
'''


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def need(condition, detail):
    if not condition:
        raise ValueError(detail)


def bind_study(files, directory, freeze, study):
    method = directory / "freeze.json"
    need(sha(method) == freeze, "pinned clock method")
    files[method] = freeze
    files[directory / "results/study.json"] = study
    attempt = directory / "results/first-attempt.json"
    files[attempt] = sha(attempt)
    files.update({directory / p: h for p, h in json.loads(method.read_text())["files_sha256"].items()})


def files_for(freeze, study, restored):
    prior = "017f2a8c0f220ddc79514eee243a53d04cdfbad9aa1e2916ef77c60c81feef1e"
    need(sha(RECEIPT) == prior and sha(PARENT) == "dd25b1d70afd19f859f25a0ff6dda38f758d52707c1092d34a3bd543f299cb78",
         "pinned parent proof list")
    files = {OWNER / p: h for p, h in json.loads(PARENT.read_text())["files_sha256"].items()}
    files.update({OWNER / p: h for p, h in json.loads(RECEIPT.read_text())["files_sha256"].items()})
    files[RECEIPT] = prior
    bind_study(files, HERE, freeze, study)
    if restored:
        bind_study(files, RESTORED, *restored)
    return files


def verify(python, freeze, study, csv, restored=None):
    need(csv.stat().st_size == 455103 and sha(csv) == SOURCE_PIN, "pinned external CSV")
    files = files_for(freeze, study, restored)
    if restored:
        freeze, study = restored
    total = sum(p.stat().st_size for p in files)
    need(total < 2 * 1024**2, "bounded source proof list")
    controls = []
    with TemporaryDirectory(prefix="en05-clock-proof-", dir="/private/tmp") as name:
        stage = Path(name)
        for path, expected in files.items():
            need(path.is_relative_to(OWNER) and path.resolve() == path and sha(path) == expected, str(path))
            out = stage / path.relative_to(OWNER)
            out.parent.mkdir(parents=True, exist_ok=True)
            os.link(path, out)
            need(sha(out) == expected, str(out))
        os.link(csv, stage / "source.csv")
        need(sha(stage / "source.csv") == SOURCE_PIN and not list(stage.rglob('.git')), "pinned temporary CSV without Git metadata")
        for action, interpreter in python.items():
            script = RESTORED / "run_restored.py" if restored else HERE / ("run_clock.py" if action == "replay" else "audit_clock.py")
            args = [action] if restored or action == "replay" else []
            cmd = [interpreter, "-I", "-S", "-B", "-c", WRAPPER, str(OWNER), str(script.relative_to(OWNER)), *args,
                   "--csv", "source.csv", "--freeze-sha256", freeze, "--study-sha256", study]
            result = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=240)
            need(result.returncode == 0, result.stderr)
            if action == "replay":
                need(result.stdout.strip() == study, "byte-identical replay of aggregates")
            else:
                audit = json.loads(result.stdout)
                need(audit["status"] == "PASS" and audit["study_sha256"] == study, "independent pinned audit")
            cmd[-3 if action == "replay" else -1] = "0" * 64
            refusal = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=20)
            need(refusal.returncode != 0 and "externally pinned" in refusal.stderr, "incorrect pin refused")
            controls.append("wrong freeze" if action == "replay" else "wrong study")
    need(not stage.exists() and all(sha(p) == h for p, h in files.items()), "clean stage with retained source bytes")
    return {"status": "PASS", "audit": audit, "exact_replay_sha256": study, "source_csv_sha256": SOURCE_PIN,
            "source_csv_bytes": csv.stat().st_size, "logical_source_bytes": total, "copied_payload_bytes": 0,
            "temporary_tree_removed": True, "denial_probes_per_execution": 5, "wrong_pin_controls": controls,
            "runtimes": {a: subprocess.check_output([p, "--version"], text=True).strip() for a, p in python.items()},
            "files_sha256": {str(p.relative_to(OWNER)): h for p, h in files.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--replay-python", required=True)
    parser.add_argument("--audit-python", default=sys.executable)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    parser.add_argument("--restored-freeze-sha256")
    parser.add_argument("--restored-study-sha256")
    options = parser.parse_args()
    if bool(options.restored_freeze_sha256) != bool(options.restored_study_sha256):
        parser.error("both restored-window pins are required")
    restored = (options.restored_freeze_sha256, options.restored_study_sha256) if options.restored_freeze_sha256 else None
    report = verify({"replay": options.replay_python, "audit": options.audit_python},
                    options.freeze_sha256, options.study_sha256, options.csv.resolve(), restored)
    print(json.dumps(report, sort_keys=True, indent=2))
