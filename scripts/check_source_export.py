"""Gitless, network-disabled source verification; no installation or venv."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from study import ROOT, write_json


def check():
    commands = []
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT).decode().split("\0")
    names = sorted({n for n in names if n})
    hashes = {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in names}
    with tempfile.TemporaryDirectory(prefix="en05-source-", dir="/private/tmp") as folder:
        folder = Path(folder)
        exported, block = folder / "source", folder / "block"
        exported.mkdir()
        block.mkdir()
        (block / "sitecustomize.py").write_text("import socket\ndef denied(*a, **k): raise RuntimeError('network disabled for EN-05 export verification')\nsocket.socket = denied\nsocket.create_connection = denied\nsocket.getaddrinfo = denied\n")
        for name in names:
            dest = exported / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
            assert hashlib.sha256(dest.read_bytes()).hexdigest() == hashes[name]
        assert not (exported / ".git").exists()
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": f"{block}:{exported / 'src'}"}
        def run(args, cwd=exported, run_env=env):
            p = subprocess.run([sys.executable, "-B", *args], cwd=cwd, env=run_env, capture_output=True, text=True, timeout=120)
            commands.append({"arguments": [a.replace(str(folder), "<task-temp>") for a in args],
                             "exit_code": p.returncode,
                             "output_tail": (p.stdout + p.stderr)[-1400:].replace(str(folder), "<task-temp>")})
            if p.returncode:
                raise ValueError(commands[-1])
            return p
        run(["-c", "import socket;\ntry: socket.socket()\nexcept RuntimeError: print('network block active')\nelse: raise AssertionError('network available')"])
        run(["-m", "unittest", "discover", "-s", "tests/unit"])
        run(["scripts/verify.py"])
        for command, target in (("estimate", "envelope"), ("compose", "portfolio"), ("schedule", "schedule"), ("verify", "delivery")):
            output = folder / f"{command}.json"
            run(["-m", "demand_flexibility", command, "--input", f"examples/{command}-args.json", "--output", str(output)])
            assert json.loads(output.read_text()) == json.loads((exported / f"examples/{target}.json").read_text())
        run(["-m", "demand_flexibility", "demo", "--output", str(folder / "demo.json")])
        assert json.loads((folder / "demo.json").read_text())["service_complete"]
        run(["scripts/consume.py", "--root", ".", "--artifact", "results/contracts/portfolio.artifact.json"])
        run(["scripts/study.py", "main", "--replay"])
        run(["scripts/analyze.py", "main"])
        assert (exported / "reports/main/analysis.json").read_bytes() == (ROOT / "reports/main/analysis.json").read_bytes()
        # Recover the actual pilot implementation, not the corrected main code.
        pilot = folder / "pilot"
        pilot.mkdir()
        archive = exported / "results/pilot/source.tar.gz"
        freeze = json.loads((exported / "experiments/pilot-freeze.json").read_text())
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == freeze["source_archive_sha256"]
        with tarfile.open(archive) as tf:
            tf.extractall(pilot, filter="data")
        for name in ("experiments/pilot-protocol.json", "experiments/pilot-freeze.json", "data/pilot-cases.json.gz", "results/pilot/ledger.json.gz"):
            dest = pilot / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(exported / name, dest)
        pilot_env = {**env, "PYTHONPATH": f"{block}:{pilot / 'src'}"}
        run(["scripts/study.py", "pilot", "--replay"], cwd=pilot, run_env=pilot_env)
        run(["scripts/analyze.py", "pilot"], cwd=pilot, run_env=pilot_env)
        assert (pilot / "reports/pilot/analysis.json").read_bytes() == (ROOT / "reports/pilot/analysis.json").read_bytes()
        result = {"mode": "Gitless byte-identical source export; networking disabled; standard library only",
                  "fresh_installation": False, "commands": commands, "checks": len(commands),
                  "file_count": len(names), "source_file_sha256": hashes,
                  "main_exact_replay": True, "original_pilot_exact_replay": True, "CLI_payload_matches": 4,
                  "export_and_replay_directories_removed": True}
    assert not folder.exists()
    write_json(ROOT / "docs/results/2026/11-04/source-export.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("commands", "source_file_sha256")}))


if __name__ == "__main__":
    check()
