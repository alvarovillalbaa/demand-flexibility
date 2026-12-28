"""Replay and audit the study from a bounded Gitless stage."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from run_feedback import HERE, OWNER, OUT, RECEIPT, ROOT, bind

sys.path.insert(0, str(OWNER / "tools"))
from verify_rescue_clock_export import WRAPPER, bind_study, need, sha


def verify(freeze, study, runtimes):
    _, _, method = bind()
    parent = json.loads(RECEIPT.read_bytes())
    files = {ROOT / p: h for p, h in parent["files_sha256_relative_to_workspace"].items()}
    files[RECEIPT] = method["headroom_receipt_sha256"]
    bind_study(files, HERE, freeze, study)
    owners = {"demand-flexibility", "thermal-efficiency"}
    for path, digest in files.items():
        need(path.resolve() == path and path.is_relative_to(ROOT) and path.relative_to(ROOT).parts[0] in owners
             and ".git" not in path.relative_to(ROOT).parts and sha(path) == digest, "confined pinned input")
    size = sum(path.stat().st_size for path in files)
    need(size <= 6 * 1024**2, "bounded hardlinked input stage")
    with TemporaryDirectory(prefix="en05-local-cap-", dir="/private/tmp") as name:
        stage = Path(name)
        for source, digest in files.items():
            path = stage / source.relative_to(ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, path)
            need(sha(path) == digest, "pinned staged payload")
        need({p.name for p in stage.iterdir()} == owners and not any(stage.rglob(".git")), "both Gitless source owners")
        entry = str((HERE / "run_feedback.py").relative_to(ROOT))
        outputs = {}
        for action, python in runtimes.items():
            command = [python, "-I", "-S", "-B", "-c", WRAPPER, str(ROOT), entry, action,
                       "--freeze-sha256", freeze, "--study-sha256", study]
            good = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=120)
            need(good.returncode == 0, good.stderr)
            outputs[action] = good.stdout.strip()
            command[-1] = "0" * 64
            bad = subprocess.run(command, cwd=stage, text=True, capture_output=True, timeout=30)
            need(bad.returncode != 0 and "pinned local-cap result" in bad.stderr, "incorrect study hash refused")
    audit = json.loads(outputs["audit"])
    need(outputs["replay"] == study and audit["status"] == "PASS" and audit["study_sha256"] == study,
         "byte-identical replay and independent exact audit")
    need(not stage.exists() and all(sha(path) == digest for path, digest in files.items())
         and sha(OUT / "study.json") == study, "stage removed and live inputs retained")
    return {"status": "PASS", "freeze_sha256": freeze, "study_sha256": study,
            "byte_identical_replay": True, "independent_audit": audit, "gitless": True,
            "incorrect_study_hash_rejected_by": list(runtimes), "denial_probes_per_process": 5,
            "staged_owners": sorted(owners), "source_files": len(files), "logical_source_bytes": size,
            "payload_bytes_copied": 0, "temporary_export_removed": True,
            "files_sha256_relative_to_workspace": {str(p.relative_to(ROOT)): h for p, h in files.items()},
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
