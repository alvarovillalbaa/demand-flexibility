"""Replay aggregate charging thresholds without access to the original workspace."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, SOURCE_PIN, WRAPPER, bind_study, need, sha

STUDY = OWNER / "successors/workplace-ev-charger-rescue-v1"
RECEIPT = OWNER / "docs/results/2026/11-28/workplace-ev-rescue-clock-verification.json"
PARENT = "successors/workplace-ev-rescue-clock-v1.1/results/export-manifest.json"


def export_paths(freeze_pin, study_pin):
    method = json.loads((STUDY / "freeze.json").read_text())
    need(sha(RECEIPT) == method["restored_clock_receipt_sha256"], "pinned restored-window receipt")
    previous = json.loads(RECEIPT.read_text())["files_sha256"]
    need(sha(OWNER / PARENT) == previous[PARENT], "pinned restored-window export manifest")
    paths = {OWNER / name: pin for name, pin in json.loads((OWNER / PARENT).read_text())["files_sha256"].items()}
    for path, digest in previous.items():
        name = OWNER / path
        need(name not in paths or paths[name] == digest, f"same source digests for {path}")
        paths[name] = digest
    paths[RECEIPT] = method["restored_clock_receipt_sha256"]
    bind_study(paths, STUDY, freeze_pin, study_pin)
    for p in (Path(__file__), Path(__file__).with_name("verify_rescue_clock_export.py")):
        paths[p.resolve()] = sha(p)
    return paths


def verify(csv, freeze, study, runtimes):
    need(csv.is_file() and csv.stat().st_size == 455103 and sha(csv) == SOURCE_PIN, "pinned publisher CSV")
    paths = export_paths(freeze, study)
    size = sum(p.stat().st_size for p in paths)
    need(size <= 4 * 1024**2, "bounded hardlinked input stage")
    with TemporaryDirectory(prefix="en05-charger-rate-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src, pin in paths.items():
            need(src.resolve() == src and src.is_relative_to(OWNER) and sha(src) == pin, "unchanged confined source")
            dst = stage / src.relative_to(OWNER)
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
            need(sha(dst) == pin, "same staged source")
        os.link(csv, stage / "source.csv")
        need(sha(stage / "source.csv") == SOURCE_PIN and not (stage / ".git").exists(), "exact CSV in Gitless stage")
        audit = None
        negative = {}
        for action, runtime in runtimes.items():
            cmd = [runtime, "-I", "-S", "-B", "-c", WRAPPER, str(OWNER), str((STUDY / "run_charger.py").relative_to(OWNER)),
                   action, "--csv", "source.csv", "--freeze-sha256", freeze, "--study-sha256", study]
            got = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=240)
            need(got.returncode == 0, got.stderr)
            if action == "audit":
                audit = json.loads(got.stdout)
                need(audit["status"] == "PASS" and audit["study_sha256"] == study, "independent pinned audit")
                cmd[-1] = "0" * 64
                negative[action] = "wrong study pin rejected"
            else:
                need(got.stdout.strip() == study, "byte-identical charger threshold replay")
                cmd[-3] = "0" * 64
                negative[action] = "wrong freeze pin rejected"
            bad = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=20)
            need(bad.returncode != 0 and "pinned" in bad.stderr, "wrong study or freeze hash unexpectedly admitted")
    need(not stage.exists() and all(sha(p) == h for p, h in paths.items()) and sha(csv) == SOURCE_PIN,
         "removed temporary export and unchanged input bytes")
    return {"status": "PASS", "freeze_sha256": freeze, "study_sha256": study,
            "byte_identical_replay": True, "independent_audit": audit, "wrong_pin_controls": negative,
            "source_csv_sha256": SOURCE_PIN, "source_csv_bytes": csv.stat().st_size,
            "source_files": len(paths), "logical_source_bytes": size, "payload_bytes_copied": 0,
            "gitless": True, "temporary_export_removed": True, "denial_probes_per_process": 5,
            "files_sha256": {str(p.relative_to(OWNER)): h for p, h in paths.items()},
            "runtimes": {k: subprocess.check_output([p, "--version"], text=True).strip() for k, p in runtimes.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--csv", type=Path, required=True)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    print(json.dumps(verify(args.csv.resolve(), args.freeze_sha256, args.study_sha256,
                            {"replay": args.replay_python, "audit": args.audit_python}), sort_keys=True, indent=2))
