"""Retain intact equivalence and rejected mutations without changing old reports."""

import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile

from complete_flex_analysis_v1 import OWNER, VERSION, analyze_primary, load_owner

ROOT = Path(__file__).resolve().parent


def write_once(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if path.exists() and path.read_bytes() != data:
        raise ValueError("retain prior outcome; use a new version: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)


def check_freeze():
    path = ROOT / "freeze-v1.0.1.json"
    frozen = json.loads(path.read_text())
    for name, expected in frozen["successor_files_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("successor code/protocol changed since freeze: " + name)
    for name, expected in frozen["owner_input_files_sha256"].items():
        if hashlib.sha256((OWNER / name).read_bytes()).hexdigest() != expected:
            raise ValueError("original registered input changed: " + name)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mutated(rows, kind):
    rows = deepcopy(rows)
    index = next(i for i, row in enumerate(rows) if row["arm"] == "intertemporal" and row["stress"] == "nominal")
    if kind == "missing_nominal_day":
        rows.pop(index)
    elif kind == "duplicated_nominal_day":
        rows.append(deepcopy(rows[index]))
    elif kind == "baseline_service_failed":
        rows[index]["delivery"]["baseline_service_complete"] = False
    elif kind == "erroneous_stress_row":
        row = next(row for row in rows if row["stress"] != "nominal")
        row.update(status="error", reason="authored mutation retained")
        row.pop("delivery")
    elif kind == "nonfinite_primary_effect":
        rows[index]["delivery"]["event_peak_reduction_fraction"] = float("nan")
    elif kind in ("nonnominal_reference_service", "nonnominal_reference_power"):
        row = next(row for row in rows if row["stress"] != "nominal" and row["arm"] == "no_intervention")
        if kind == "nonnominal_reference_service":
            row["delivery"]["service_complete"] = not row["delivery"]["baseline_service_complete"]
        else:
            row["delivery"]["observed_power_kw"][0] += .1
    else:
        raise ValueError("unknown diagnostic mutation")
    return rows


def legacy_analysis(rows):
    spec = importlib.util.spec_from_file_location("en05_legacy_analysis", OWNER / "scripts/analyze.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix="en05-legacy-analysis-") as directory:
        root = Path(directory)
        (root / "results/main").mkdir(parents=True)
        (root / "results/main/ledger.json.gz").write_bytes(gzip.compress(
            json.dumps(rows, separators=(",", ":"), allow_nan=False).encode(), mtime=0))
        module.ROOT = root
        with redirect_stdout(io.StringIO()):
            result = module.analysis("main")
    return {"rows": len(rows), "H1": result["H1"]}


def capture(output, include_legacy=False):
    frozen_hash = check_freeze()
    rows, cases, protocol, binding = load_owner()
    intact = analyze_primary(rows, cases, protocol)
    original = json.loads((OWNER / "reports/main/analysis.json").read_text())["H1"]
    for name in ("mean_peak_reduction_fraction", "paired_event_day_ci95", "target_met", "event_days"):
        if intact["H1"][name] != original[name]:
            raise AssertionError("intact original primary result changed: " + name)
    intact["owner_binding"] = binding
    intact["successor_freeze_sha256"] = frozen_hash
    write_once(output / "intact-analysis.json", intact)
    denials, legacy = {}, {}
    kinds = ("missing_nominal_day", "duplicated_nominal_day", "baseline_service_failed",
             "erroneous_stress_row", "nonfinite_primary_effect", "nonnominal_reference_service", "nonnominal_reference_power")
    for kind in kinds:
        changed = mutated(rows, kind)
        result = analyze_primary(changed, cases, protocol)
        if result["H1"]["target_met"]:
            raise AssertionError("invalid primary success: " + kind)
        denials[kind] = result
        if include_legacy and kind in kinds[:3]:
            legacy[kind] = legacy_analysis(changed)
            if not legacy[kind]["H1"]["target_met"]:
                raise AssertionError("legacy false-positive counterexample did not recur")
    write_once(output / "corrected-mutations.json", {"schema_version": VERSION,
        "successor_freeze_sha256": frozen_hash, "scope": "Diagnostic mutations of the same retained ledger, not independent observations", "cases": denials})
    if include_legacy:
        write_once(output / "legacy-counterexamples.json", {"owner_binding": binding,
            "execution": "Original analysis imported unchanged; only ROOT redirected to owned temporary directories. Canonical ledgers/reports were not written.", "cases": legacy})
    return {"schema_version": VERSION, "successor_freeze_sha256": frozen_hash,
            "intact_h1_equivalent": True, "retained_diagnostic_mutations": len(denials),
            "legacy_false_positive_reproductions": len(legacy), "original_event_days": protocol["event_days"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--include-legacy", action="store_true")
    args = parser.parse_args()
    print(json.dumps(capture(args.output, args.include_legacy), sort_keys=True))
