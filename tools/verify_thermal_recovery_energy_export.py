"""Verify recovery energy in a read-only Gitless tree with both producer artifacts."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, WRAPPER, bind_study, need, sha

ROOT = OWNER.parent
STUDY = OWNER / "successors/thermal-recovery-energy-v1"
RECEIPT = OWNER / "docs/results/2026/11-28/thermal-recovery-deadline-verification.json"
MANIFEST = OWNER / "successors/thermal-recovery-deadline-v1/results/export-manifest.json"


def verify(freeze_pin, study_pin, runtimes):
    method = json.loads((STUDY / "freeze.json").read_bytes())
    need(sha(RECEIPT) == method["recovery_receipt_sha256"]
         and sha(MANIFEST) == method["recovery_export_manifest_sha256"], "pinned predecessor receipt and export")
    manifest = json.loads(MANIFEST.read_bytes())
    receipt = json.loads(RECEIPT.read_bytes())
    files = {ROOT / p: h for p, h in manifest["files_sha256_relative_to_workspace"].items()}
    for path, digest in receipt["files_sha256"].items():
        src = OWNER / path
        need(src not in files or files[src] == digest, "one consistent digest per source")
        files[src] = digest
    files[RECEIPT] = method["recovery_receipt_sha256"]
    bind_study(files, STUDY, freeze_pin, study_pin)
    for tool in (Path(__file__).resolve(), Path(__file__).with_name("verify_rescue_clock_export.py").resolve()):
        files[tool] = sha(tool)
    for path, digest in files.items():
        need(path.resolve() == path and any(path.is_relative_to(ROOT / n) for n in ("demand-flexibility", "thermal-efficiency"))
             and sha(path) == digest, "unchanged confined producer and consumer inputs")
    size = sum(p.stat().st_size for p in files)
    need(size <= 4 * 1024**2, "bounded hardlinked input stage")

    independent, controls = None, {}
    with TemporaryDirectory(prefix="en05-thermal-recovery-energy-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src, digest in files.items():
            path = stage / src.relative_to(ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, path)
            need(sha(path) == digest, "exact staged source")
        need(not any(stage.rglob(".git")), "Gitless staged workspace")
        entry = str((STUDY / "run_energy.py").relative_to(ROOT))
        for action, runtime in runtimes.items():
            cmd = [runtime, "-I", "-S", "-B", "-c", WRAPPER, str(ROOT), entry,
                   action, "--freeze-sha256", freeze_pin, "--study-sha256", study_pin]
            got = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=600)
            need(got.returncode == 0, got.stderr)
            if action == "audit":
                independent = json.loads(got.stdout)
                need(independent["status"] == "PASS" and independent["study_sha256"] == study_pin, "exact isolated audit")
                cmd[-1] = "0"*64
                controls[action] = "wrong study pin rejected"
            else:
                need(got.stdout.strip() == study_pin, "byte-identical isolated replay")
                cmd[-3] = "0"*64
                controls[action] = "wrong freeze pin rejected"
            bad = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=30)
            need(bad.returncode != 0 and "pinned" in bad.stderr, "wrong study or freeze hash unexpectedly admitted")
            print(f"Gitless recovery energy {action} passed", file=sys.stderr, flush=True)
    need(not stage.exists() and all(sha(p) == h for p,h in files.items()), "temporary stage removed and inputs retained")
    return {"status": "PASS", "freeze_sha256": freeze_pin, "study_sha256": study_pin,
            "byte_identical_replay": True, "independent_audit": independent, "wrong_pin_controls": controls,
            "files_sha256_relative_to_workspace": {str(src.relative_to(ROOT)): h for src,h in files.items()},
            "source_files": len(files), "logical_source_bytes": size, "payload_bytes_copied": 0,
            "gitless": True, "temporary_export_removed": True, "denial_probes_per_process": 5,
            "runtimes": {k: subprocess.check_output([p, "--version"], text=True).strip() for k, p in runtimes.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    print(json.dumps(verify(args.freeze_sha256, args.study_sha256,
                            {"replay": args.replay_python, "audit": args.audit_python}), sort_keys=True, indent=2))
