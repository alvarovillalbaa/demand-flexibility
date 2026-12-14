"""Replay the frozen recovery-band capture and verify its late continuation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, WRAPPER, bind_study, need, sha

ROOT = OWNER.parent
BAND = OWNER / "successors/thermal-recovery-headroom-v1.1"
TAIL = OWNER / "successors/thermal-recovery-headroom-v1.2"
RESULTS = OWNER / "docs/results/2026/12-02"
FIRST = RESULTS / "thermal-recovery-headroom-exact-verification.json"
FAILED = RESULTS / "thermal-recovery-headroom-band-audit-failure.json"


def verify(tail_pin, band_pin, study_pin, runtimes):
    method = json.loads((TAIL / "freeze.json").read_bytes())
    need((method["band_freeze_sha256"], method["band_study_sha256"]) == (band_pin, study_pin)
         and sha(TAIL / "freeze.json") == tail_pin, "pinned continuation and band")
    first_pin = json.loads((BAND / "freeze.json").read_bytes())["exact_target_receipt_sha256"]
    need(sha(FIRST) == first_pin, "pinned first outcome")
    proof = json.loads(FIRST.read_bytes())
    files = {ROOT / p: h for p, h in proof["files_sha256_relative_to_workspace"].items()}
    files.update({FIRST: first_pin, FAILED: method["failed_audit_sha256"], TAIL / "freeze.json": tail_pin,
                  Path(__file__).resolve(): sha(Path(__file__).resolve())})
    files.update({TAIL / p: h for p, h in method["files_sha256"].items()})
    bind_study(files, BAND, band_pin, study_pin)
    owners = {"demand-flexibility", "thermal-efficiency"}
    for path, digest in files.items():
        need(path.resolve() == path and path.is_relative_to(ROOT) and path.relative_to(ROOT).parts[0] in owners
             and ".git" not in path.relative_to(ROOT).parts and sha(path) == digest, "confined pinned input")
    size = sum(path.stat().st_size for path in files)
    need(size <= 6*1024**2, "bounded hardlinked input stage")
    with TemporaryDirectory(prefix="en05-headroom-band-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src, digest in files.items():
            path = stage / src.relative_to(ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, path)
            need(sha(path) == digest, "pinned staged payload")
        need({p.name for p in stage.iterdir()} == owners and not any(stage.rglob(".git")), "both Gitless source owners")

        def verify_action(action):
            entry = BAND / "run_band.py" if action == "replay" else TAIL / "verify_tail.py"
            args = ["--freeze-sha256", band_pin, "--study-sha256", study_pin] if action == "replay" else [
                "--freeze-sha256", tail_pin, "--band-freeze-sha256", band_pin, "--band-study-sha256", study_pin]
            command = [runtimes[action], "-I", "-S", "-B", "-c", WRAPPER, str(ROOT),
                       str(entry.relative_to(ROOT)), action, *args]
            good = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=600)
            need(good.returncode == 0, good.stderr)
            if action == "replay":
                need(good.stdout.strip() == study_pin, "byte-identical recovery-band replay")
                audit = None
            else:
                audit = json.loads(good.stdout)
                need(audit["status"] == "PASS" and all(audit[k] == v for k, v in method.items()),
                     "independent continuation audit")
            command[-1] = "0"*64
            bad = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=30)
            need(bad.returncode != 0 and "pinned" in bad.stderr, "incorrect study pin refused")
            return audit

        with ThreadPoolExecutor(max_workers=2) as pool:
            replay, audit = pool.map(verify_action, ("replay", "audit"))
    need(replay is None and audit is not None and not stage.exists()
         and all(sha(path) == digest for path, digest in files.items()), "stage removed and live inputs retained")
    return {"status": "PASS", "continuation_freeze_sha256": tail_pin, "band_freeze_sha256": band_pin,
            "band_study_sha256": study_pin, "byte_identical_replay": True, "independent_audit": audit,
            "wrong_study_pin_rejected_by": ["replay", "audit"], "source_files": len(files), "logical_source_bytes": size,
            "payload_bytes_copied": 0, "gitless": True, "temporary_export_removed": True, "staged_owners": sorted(owners),
            "denial_probes_per_process": 5, "files_sha256_relative_to_workspace":
                {str(p.relative_to(ROOT)): h for p, h in files.items()},
            "runtimes": {k: subprocess.check_output([p, "--version"], text=True).strip() for k, p in runtimes.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--continuation-freeze-sha256", required=True)
    cli.add_argument("--band-freeze-sha256", required=True)
    cli.add_argument("--band-study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    print(json.dumps(verify(args.continuation_freeze_sha256, args.band_freeze_sha256, args.band_study_sha256,
                            {"replay": args.replay_python, "audit": args.audit_python}), sort_keys=True, indent=2))
