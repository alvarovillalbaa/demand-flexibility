"""Reproduce the unannounced-outage study in a bounded read-only stage."""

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
STUDY = OWNER / "successors/thermal-recovery-unannounced-reading-v1"
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-missing-reading-verification.json"


def verify(freeze_pin, study_pin, runtimes):
    files = {}
    bind_study(files, STUDY, freeze_pin, study_pin)
    owner_proof = json.loads((STUDY / "freeze.json").read_bytes())["announced_receipt_sha256"]
    need(sha(RECEIPT) == owner_proof, "pinned announced-outage evidence")
    receipt = json.loads(RECEIPT.read_bytes())
    files.update({ROOT / p: h for p, h in receipt["files_sha256_relative_to_workspace"].items()})
    for path in (Path(__file__).resolve(), Path(__file__).resolve().with_name("verify_rescue_clock_export.py")):
        files[path] = sha(path)
    files[RECEIPT] = owner_proof
    owners = {"demand-flexibility", "thermal-efficiency"}
    for source, expected in files.items():
        need(source.is_relative_to(ROOT) and source.resolve() == source, "confined verified source")
        rel = source.relative_to(ROOT)
        need(rel.parts[0] in owners and ".git" not in rel.parts and sha(source) == expected, "verified source bytes")
    size = sum(path.stat().st_size for path in files)
    need(size <= 10 * 1024**2, "bounded hardlinked input stage")
    with TemporaryDirectory(prefix="en05-unannounced-reading-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for source, expected in files.items():
            path = stage / source.relative_to(ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, path)
            need(sha(path) == expected, "byte-identical hardlink")
        need({p.name for p in stage.iterdir()} == owners and not any(stage.rglob(".git")), "Gitless producer and consumer")

        def verify_action(action):
            entry = str((STUDY / "run_unannounced.py").relative_to(ROOT))
            command = [runtimes[action], "-I", "-S", "-B", "-c", WRAPPER, str(ROOT), entry, action,
                       "--freeze-sha256", freeze_pin, "--study-sha256", study_pin]
            got = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=300)
            need(got.returncode == 0, got.stderr)
            command[-3 if action == "replay" else -1] = "0"*64
            bad = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=30)
            need(bad.returncode != 0 and "pinned unannounced-outage" in bad.stderr, "incorrect pin refused")
            return got.stdout.strip()

        with ThreadPoolExecutor(max_workers=2) as pool:
            replay, independent = pool.map(verify_action, ("replay", "audit"))
    audit = json.loads(independent)
    need(replay == study_pin and audit["status"] == "PASS" and audit["study_sha256"] == study_pin,
         "byte-identical replay and independent exact audit")
    need(not stage.exists() and all(sha(source) == h for source, h in files.items()), "stage removed and inputs retained")
    return {"status": "PASS", "freeze_sha256": freeze_pin, "study_sha256": study_pin,
            "byte_identical_replay": True, "independent_audit": audit, "gitless": True,
            "wrong_pin_controls": {"replay": "freeze", "audit": "study"}, "denial_probes_per_process": 5,
            "staged_owners": sorted(owners), "source_files": len(files), "logical_source_bytes": size,
            "payload_bytes_copied": 0, "temporary_export_removed": True,
            "files_sha256_relative_to_workspace": {str(src.relative_to(ROOT)): h for src, h in files.items()},
            "runtimes": {k: subprocess.check_output([p, "--version"], text=True).strip() for k, p in runtimes.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    report = verify(args.freeze_sha256, args.study_sha256, {"replay": args.replay_python, "audit": args.audit_python})
    print(json.dumps(report, sort_keys=True, indent=2))
