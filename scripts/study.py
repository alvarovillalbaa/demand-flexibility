"""Freeze, run and exactly replay the original EN-05 synthetic experiment."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import subprocess
import tarfile
import time
from datetime import datetime, timezone
from demand_flexibility import compose, estimate, schedule, verify
from demand_flexibility.assets import digest, reference
from demand_flexibility.counterfactuals import realize
from demand_flexibility.fixtures import STRESSES, calibration, case, disturbance, stressed_case
from demand_flexibility.scheduling import request_for

ROOT = Path(__file__).resolve().parents[1]
ARMS = {"no_intervention": ("reference", True), "rule": ("rule", True),
        "pointwise": ("constrained", False), "intertemporal": ("constrained", True)}


def utcnow():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def code_files():
    return sorted(list(ROOT.glob("src/**/*.py")) + [ROOT / "scripts/study.py", ROOT / "scripts/analyze.py"])


def current_code():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in code_files()}


def freeze(stage):
    protocol_path = ROOT / f"experiments/{stage}-protocol.json"
    protocol = json.loads(protocol_path.read_text())
    path = ROOT / f"experiments/{stage}-freeze.json"
    if path.exists():
        raise ValueError("freeze already exists; create a new version rather than overwrite")
    cases = [case(i, stage, protocol["scenario_seed"]) for i in range(protocol["event_days"])]
    data = ROOT / f"data/{stage}-cases.json.gz"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_bytes(gzip.compress(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
    out = ROOT / f"results/{stage}"
    out.mkdir(parents=True, exist_ok=True)
    archive = out / "source.tar.gz"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tf:
        for p in code_files():
            info = tarfile.TarInfo(str(p.relative_to(ROOT)))
            b = p.read_bytes()
            info.size, info.mtime = len(b), 0
            tf.addfile(info, io.BytesIO(b))
    archive.write_bytes(gzip.compress(buffer.getvalue(), mtime=0))
    code = current_code()
    write_json(path, {"protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                      "cases_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
                      "source_archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                      "code_files": code, "code_sha256": digest(code), "frozen_at_utc": utcnow(),
                      "git_base_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                      "dirty_source_bound_by_file_hashes": True,
                      "environment": {"python": platform.python_version(), "platform": platform.platform(),
                                      "dependencies": "standard-library-only", "external_calls": 0},
                      "dependency_lock": "configs/environment.json"})
    print(json.dumps({"stage": stage, "freeze": str(path.relative_to(ROOT)), "cases": len(cases)}))


def rows_for(cases, protocol):
    for c in cases:
        cache = {}
        for stress in protocol["stresses"]:
            cc = stressed_case(c, stress)
            s, assets = cc["scenario"], cc["assets"]
            model = calibration(assets, protocol["calibration_events"], protocol["calibration_seed"])
            portfolio = compose([estimate(a, s, s["steps"]) for a in assets], model)
            begin, end = s["event"]
            base = {a["asset_id"]: reference(a, s) for a in assets}
            peak = max(s["uncontrolled_kw"][t] + sum(v[t] for v in base.values()) for t in range(begin, end))
            req = request_for(s, peak)
            d = disturbance(cc, stress, protocol["disturbance_seed"])
            cf = {"scenario": realize(s, d), "disturbance": d}
            cache_key = digest({"scenario": s, "assets": assets})
            for arm, (controller, temporal) in ARMS.items():
                record = {"scenario_id": s["scenario_id"], "group_id": s["group_id"],
                          "regime": s["regime"], "heldout_asset_mix": s["heldout_asset_mix"],
                          "arm": arm, "stress": stress, "attempt": 1, "status": "ok"}
                try:
                    if (cache_key, arm) not in cache:
                        cache[cache_key, arm] = schedule(req, portfolio, controller=controller, temporal=temporal)
                    plan = cache[cache_key, arm]
                    record["delivery"] = verify(plan, cf, protocol)
                    record["plan_sha256"] = digest(plan)
                    record["realization_sha256"] = digest(cf)
                except (ValueError, KeyError, TypeError) as exc:
                    record.update(status="error", reason=f"{type(exc).__name__}: {exc}")
                yield record
        print(f"completed {c['scenario']['scenario_id']}", flush=True)


def run(stage, replay=False):
    protocol_path = ROOT / f"experiments/{stage}-protocol.json"
    freeze_record = json.loads((ROOT / f"experiments/{stage}-freeze.json").read_text())
    protocol = json.loads(protocol_path.read_text())
    data = ROOT / f"data/{stage}-cases.json.gz"
    if freeze_record["protocol_sha256"] != hashlib.sha256(protocol_path.read_bytes()).hexdigest():
        raise ValueError("protocol changed since freeze")
    if freeze_record["cases_sha256"] != hashlib.sha256(data.read_bytes()).hexdigest():
        raise ValueError("scenarios changed since freeze")
    if freeze_record["code_files"] != current_code():
        raise ValueError("measured code changed; use frozen source archive or new protocol")
    output = ROOT / f"results/{stage}/ledger.json.gz"
    if output.exists() and not replay:
        raise ValueError("first ledger exists; use --replay or a new protocol")
    started, tick = utcnow(), time.monotonic()
    cases = json.loads(gzip.decompress(data.read_bytes()))
    rows = list(rows_for(cases, protocol))
    expected = len(cases) * len(protocol["stresses"]) * len(ARMS)
    if len(rows) != expected or expected > protocol["hard_run_ceiling"]:
        raise ValueError("scheduled-count/budget mismatch")
    content = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if replay:
        if content != gzip.decompress(output.read_bytes()):
            raise ValueError("exact replay differs from original ledger")
    else:
        output.write_bytes(gzip.compress(content, mtime=0))
    receipt = {"stage": stage, "replay": replay, "exact_match": True if replay else None,
               "started_at_utc": started, "finished_at_utc": utcnow(),
               "wall_clock_s": time.monotonic() - tick, "scheduled": expected, "attempted": len(rows),
               "unattempted": expected - len(rows), "valid": sum(r["status"] == "ok" for r in rows),
               "errors": sum(r["status"] != "ok" for r in rows), "retries": 0, "external_calls": 0,
               "provider_spend": 0, "cpu_energy_measured": False, "human_labeling_minutes": 0,
               "ledger_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
               "protocol_sha256": freeze_record["protocol_sha256"], "code_sha256": freeze_record["code_sha256"],
               "independent_event_days": len(cases)}
    write_json(ROOT / f"results/{stage}/{'replay' if replay else 'execution'}.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["pilot", "main"])
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--replay", action="store_true")
    args = p.parse_args()
    freeze(args.stage) if args.freeze else run(args.stage, args.replay)
