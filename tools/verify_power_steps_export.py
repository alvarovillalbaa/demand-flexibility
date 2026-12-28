"""Verify the frozen EV power-step study from a bounded Gitless stage."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, SOURCE_PIN, WRAPPER, bind_study, need, sha

STUDY = OWNER / "successors/workplace-ev-power-steps-v1"
RECEIPT = OWNER / "docs/results/2026/12-02/workplace-ev-charger-rescue-verification.json"


def verify(csv, freeze, study, interpreters):
    need(csv.is_file() and csv.stat().st_size == 455103 and sha(csv) == SOURCE_PIN, "pinned publisher CSV")
    bind = json.loads((STUDY / "freeze.json").read_text())
    receipt_pin = bind["parent_receipt_sha256"]
    need(sha(RECEIPT) == receipt_pin, "pinned parent verification receipt")
    paths = {OWNER / p: h for p, h in json.loads(RECEIPT.read_text())["files_sha256"].items()}
    paths[RECEIPT] = receipt_pin
    bind_study(paths, STUDY, freeze, study)
    for p in (Path(__file__).resolve(), Path(__file__).resolve().with_name("verify_rescue_clock_export.py")):
        paths[p] = sha(p)
    size = sum(p.stat().st_size for p in paths)
    need(size < 4 * 1024**2, "bounded source stage")
    with TemporaryDirectory(prefix="en05-power-steps-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src, pin in paths.items():
            need(src.resolve() == src and src.is_relative_to(OWNER) and sha(src) == pin, "confined pinned source")
            dst = stage / src.relative_to(OWNER)
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
            need(sha(dst) == pin, "identical source bytes")
        os.link(csv, stage / "source.csv")
        need(sha(stage / "source.csv") == SOURCE_PIN and not (stage / ".git").exists(), "exact CSV in Gitless stage")
        audit = None
        negative = {}
        entry = str((STUDY / "run_steps.py").relative_to(OWNER))
        for action, runtime in interpreters.items():
            cmd = [runtime, "-I", "-S", "-B", "-c", WRAPPER, str(OWNER), entry, action,
                   "--csv", "source.csv", "--freeze-sha256", freeze, "--study-sha256", study]
            got = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=240)
            need(got.returncode == 0, got.stderr)
            if action == "audit":
                audit = json.loads(got.stdout)
                need(audit["status"] == "PASS" and audit["study_sha256"] == study, "independent pinned audit")
                cmd[-1] = "0" * 64
                negative[action] = "wrong study pin rejected"
            else:
                need(got.stdout.strip() == study, "byte-identical study replay")
                cmd[-3] = "0" * 64
                negative[action] = "wrong freeze pin rejected"
            denied = subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=20)
            need(denied.returncode != 0 and "pinned" in denied.stderr, "incorrect freeze or outcome pin unexpectedly admitted")
    need(not stage.exists() and all(sha(p) == h for p, h in paths.items()) and sha(csv) == SOURCE_PIN,
         "removed temporary stage and preserved input bytes")
    return {
        "status": "PASS", "freeze_sha256": freeze, "study_sha256": study,
        "byte_identical_replay": True, "independent_audit": audit, "wrong_pin_controls": negative,
        "source_csv_sha256": SOURCE_PIN, "source_csv_bytes": csv.stat().st_size,
        "source_files": len(paths), "logical_source_bytes": size, "payload_bytes_copied": 0,
        "source_retrieval": {"publisher_doi": "10.7910/DVN/NFPQLW", "publisher_file_id": 3998649,
                             "mirror_git_blob_sha1": "399c60d108fe7a7fbefdac0d30a775c825e3e3e4"},
        "gitless": True, "temporary_export_removed": True, "denial_probes_per_process": 5,
        "files_sha256": {str(p.relative_to(OWNER)): h for p, h in paths.items()},
        "runtimes": {k: subprocess.check_output([p, "--version"], text=True).strip() for k, p in interpreters.items()},
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--csv", type=Path, required=True)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    result = verify(args.csv.resolve(), args.freeze_sha256, args.study_sha256,
                    {"replay": args.replay_python, "audit": args.audit_python})
    print(json.dumps(result, sort_keys=True, indent=2))
