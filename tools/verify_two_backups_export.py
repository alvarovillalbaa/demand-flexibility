"""Verify two-outage calendars in a Gitless producer and consumer export."""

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
STUDY = OWNER / "successors/thermal-recovery-two-backups-v1"


def verify(freeze_pin, study_pin, runtimes):
    files = {}
    bind_study(files, STUDY, freeze_pin, study_pin)
    method = json.loads((STUDY / "freeze.json").read_bytes())
    files.update({ROOT / p: h for p, h in method["source_sha256"].items()})
    for path in (Path(__file__).resolve(), Path(__file__).with_name("verify_rescue_clock_export.py").resolve()):
        files[path] = sha(path)
    size = sum(path.stat().st_size for path in files)
    need(size < 16 * 1024**2, "bounded hardlinked input stage")
    owners = {OWNER.name, "thermal-efficiency"}
    entry = str((STUDY / "run_outages.py").relative_to(ROOT))
    result_path = STUDY / "results/study.json"
    with TemporaryDirectory(prefix="en05-two-backup-proof-", dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src, pin in files.items():
            path = src.relative_to(ROOT)
            need(src.resolve() == src and path.parts[0] in owners and ".git" not in path.parts
                 and sha(src) == pin, "confined verified input")
            dst = stage / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
            need(sha(dst) == pin, "same staged input bytes")
        need({p.name for p in stage.iterdir()} == owners and not any(stage.rglob(".git")), "Gitless producer and consumer")

        def action(name, freeze_arg=freeze_pin, study_arg=study_pin):
            cmd = [runtimes[name], "-I", "-S", "-B", "-c", WRAPPER, str(ROOT), entry, name,
                   "--freeze-sha256", freeze_arg, "--study-sha256", study_arg]
            return subprocess.run(cmd, cwd=stage, text=True, capture_output=True, timeout=420)

        with ThreadPoolExecutor(max_workers=2) as pool:
            replay, raw = pool.map(action, ("replay", "audit"))
        need(replay.returncode == raw.returncode == 0, replay.stderr + raw.stderr)
        audit = json.loads(raw.stdout)
        need(replay.stdout.strip() == audit["study_sha256"] == study_pin and audit["status"] == "PASS",
             "exact two-outage replay and independent proof")
        wrong_freeze = action("replay", freeze_arg="0"*64)
        wrong_study = action("audit", study_arg="0"*64)
        need(wrong_freeze.returncode != 0 and "pinned two-outage method" in wrong_freeze.stderr
             and wrong_study.returncode != 0 and "pinned two-outage outcome" in wrong_study.stderr,
             "incorrect method and study pins refused")

        staged = stage / result_path.relative_to(ROOT)
        changed = json.loads(staged.read_bytes())
        changed["cases"][0]["scores"][0]["guaranteed_hours"]["any_two"] += 1
        staged.unlink()
        staged.write_text(json.dumps(changed), encoding="utf-8")
        wrong = action("audit", study_arg=sha(staged))
        need(wrong.returncode != 0 and "independent exact restricted-hour guarantee" in wrong.stderr,
             "inflated guarantee rejected with valid digest")
    need(not stage.exists() and all(sha(src) == pin for src, pin in files.items()), "stage removed and inputs retained")
    return {"status": "PASS", "freeze_sha256": freeze_pin, "study_sha256": study_pin,
            "byte_identical_replay": True, "independent_audit": audit, "gitless": True, "source_files": len(files),
            "logical_bytes": size, "payload_bytes_copied": 0, "temporary_export_removed": True,
            "denial_probes_per_process": 5, "negative_controls": {"wrong_pins": 2, "rehashed_inflated_guarantee": 1},
            "staged_owners": sorted(owners),
            "files_sha256_relative_to_workspace": {str(src.relative_to(ROOT)): pin for src, pin in files.items()},
            "runtimes": {name: subprocess.check_output([p, "--version"], text=True).strip()
                         for name, p in runtimes.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256", required=True)
    cli.add_argument("--study-sha256", required=True)
    cli.add_argument("--replay-python", required=True)
    cli.add_argument("--audit-python", default=sys.executable)
    args = cli.parse_args()
    print(json.dumps(verify(args.freeze_sha256, args.study_sha256,
                            {"replay": args.replay_python, "audit": args.audit_python}), sort_keys=True, indent=2))
