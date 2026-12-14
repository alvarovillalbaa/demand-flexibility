"""Replay and audit the backup-read threshold in a bounded Gitless stage."""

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
STUDY = OWNER / "successors/thermal-recovery-meter-backup-v1"


def verify(freeze_pin, study_pin, runtimes):
    files = {}
    bind_study(files, STUDY, freeze_pin, study_pin)
    method = json.loads((STUDY / "freeze.json").read_bytes())
    files.update({ROOT / p: h for p, h in method["source_sha256"].items()})
    verifier = Path(__file__).resolve()
    for path in (verifier, verifier.with_name("verify_rescue_clock_export.py")):
        files[path] = sha(path)
    size = sum(path.stat().st_size for path in files)
    need(size < 16 * 1024**2, "bounded hardlinked input stage")
    owners = {OWNER.name, "thermal-efficiency"}
    with TemporaryDirectory(prefix="en05-meter-backup-", dir="/private/tmp") as name:
        stage = Path(name)
        for src, pin in files.items():
            path = src.relative_to(ROOT)
            need(src.resolve() == src and path.parts[0] in owners and ".git" not in path.parts
                 and sha(src) == pin, "confined pinned inputs")
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, target)
            need(sha(target) == pin, "byte-identical hardlink")
        need({p.name for p in stage.iterdir()} == owners and not any(stage.rglob(".git")), "Gitless producer and consumer")

        def command(action, freeze, study):
            entry = str((STUDY / "run_backup.py").relative_to(ROOT))
            return [runtimes[action], "-I", "-S", "-B", "-c", WRAPPER, str(ROOT), entry, action,
                    "--freeze-sha256", freeze, "--study-sha256", study]

        def check(action):
            result = subprocess.run(command(action, freeze_pin, study_pin), cwd=stage, text=True, capture_output=True, timeout=420)
            need(result.returncode == 0, result.stderr)
            wrong = "0" * 64
            pins = (wrong, study_pin) if action == "replay" else (freeze_pin, wrong)
            rejected = subprocess.run(command(action, *pins), cwd=stage, text=True, capture_output=True, timeout=30)
            need(rejected.returncode != 0 and "pinned recovery backup" in rejected.stderr, "incorrect pin refused")
            return result.stdout.strip()

        with ThreadPoolExecutor(max_workers=2) as pool:
            replay, independent = pool.map(check, ("replay", "audit"))
        staged_study = stage / STUDY.relative_to(ROOT) / "results/study.json"
        altered = json.loads(staged_study.read_bytes())
        cases = (case for scenario in altered["scenarios"].values() for cap in scenario.values() for case in cap["cases"].values())
        next(case for case in cases if case["minimum_backups"] > 0)["minimum_backups"] = 0
        staged_study.unlink()
        staged_study.write_text(json.dumps(altered))
        rejected = subprocess.run(command("audit", freeze_pin, sha(staged_study)), cwd=stage, text=True, capture_output=True, timeout=120)
        need(rejected.returncode != 0 and "minimal adaptive backup budget and opening bands" in rejected.stderr,
             "independent audit refused a rehashed false backup threshold")
    audit = json.loads(independent)
    need(replay == study_pin and audit["status"] == "PASS" and audit["study_sha256"] == study_pin,
         "byte-identical replay and independent backup audit")
    need(not stage.exists() and all(sha(src) == pin for src, pin in files.items()), "stage removed and inputs retained")
    return {"status": "PASS", "freeze_sha256": freeze_pin, "study_sha256": study_pin, "byte_identical_replay": True,
            "independent_audit": audit, "gitless": True, "source_files": len(files), "logical_bytes": size,
            "payload_bytes_copied": 0, "temporary_export_removed": True, "denial_probes_per_process": 5,
            "wrong_pin_controls": {"replay": "freeze", "audit": "study"}, "rehashed_audit_control": "false backup threshold refused",
            "staged_owners": sorted(owners), "files_sha256_relative_to_workspace": {str(src.relative_to(ROOT)): h for src, h in files.items()},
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
