"""Bound optimum 24-hour recovery energy under exact archived peak limits."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-deadline-v1")
sys.path.insert(0, str(PARENT))
import run_recovery as recovery
from run_recovery import claim, encode, file_hash, load, require, round_stock, setup

from energy import enclose

RECEIPT = OWNER / "docs/results/2026/11-28/thermal-recovery-deadline-verification.json"
MANIFEST = PARENT / "results/export-manifest.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("protocol.json", "README.md", "run_energy.py", "energy.py", "audit_energy.py")


def bind():
    plan = load(HERE / "protocol.json")
    require(file_hash(RECEIPT) == plan["recovery_receipt_sha256"]
            and file_hash(MANIFEST) == plan["recovery_export_manifest_sha256"], "pinned recovery evidence")
    receipt, manifest = load(RECEIPT), load(MANIFEST)
    pins = manifest["files_sha256_relative_to_workspace"]
    require(receipt["status"] == "PASS" and manifest["byte_identical_replay"]
            and all(file_hash(ROOT / p) == h for p, h in pins.items())
            and all(file_hash(OWNER / p) == h for p, h in receipt["files_sha256"].items()),
            "same source, recovery result and audit")
    old_plan, refs, parent_method = recovery.bind()
    old_pin = pins[str(recovery.FREEZE.relative_to(ROOT))]
    old_marker = recovery.admit(parent_method, old_pin)
    study_pin = pins[str((recovery.OUT / "study.json").relative_to(ROOT))]
    prior = recovery.recorded(old_marker, study_pin)
    require(plan["hours_after_event"] in old_plan["deadlines_after_event_hours"], "inherited exact deadline")
    method = {"study": plan["study"], "recovery_receipt_sha256": plan["recovery_receipt_sha256"],
              "recovery_export_manifest_sha256": plan["recovery_export_manifest_sha256"],
              "files_sha256": {p: file_hash(HERE / p) for p in FILES}}
    return plan, refs, prior, method


def evaluate(plan, refs, prior, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end = source["protocol"]["event_end_hour"]
    stop = end+plan["hours_after_event"]
    require(end == prior["event_end_hour"] and stop == source["protocol"]["recovery_end_hour"], "same recovery boundary")
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    results = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        device, hours, baseline, treated = setup(case, {a: programs[tag,a] for a in ("baseline", "treatment")})
        start, target = (round_stock(row["store_kwh"]) for row in (treated[end-1], baseline[stop-1]))
        initial = prior["comparisons"][tag]["deadlines"][str(stop-end)]["limits"]["absolute_peak"]
        reference = Q(initial["minimum_kW"])
        baseline_energy = sum(row["electrical_kw"] for row in baseline[end:stop])
        inherited = {key: list(map(Q, initial[key])) for key in ("store_path_kWh_th", "produced_heat_kW", "electrical_path_kW")}
        witness = inherited
        arms = {}
        for factor in plan["peak_factors"]:
            cap = reference*Q(factor)
            card = enclose(plan, hours[end:stop], device, cap, start, target, witness)
            witness = card["witness"]
            card["peak_cap_kW"] = cap
            card["signed_recovery_kWh"] = [q-baseline_energy for q in card["minimum_electrical_kWh"]]
            arms[factor] = card
        results[tag] = {"baseline_recovery_kWh": baseline_energy, "minimum_peak_kW": reference,
                        "inherited_witness_rebound_kWh": sum(inherited["electrical_path_kW"])-baseline_energy,
                        "arms": arms}
    require(results.keys() == prior["comparisons"].keys(), "complete archived scenario roster")
    return marker | {"hours_after_event": stop-end, "scenarios": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan, refs, prior, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh recovery energy study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(file_hash(FREEZE) == args.freeze_sha256 and load(FREEZE) == method, "pinned recovery energy method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, result = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        claim(result, evaluate(plan, refs, prior, marker))
        print(file_hash(result))
        return
    require(load(first) == marker and file_hash(result) == args.study_sha256, "pinned first recovery energy result")
    if args.action == "replay":
        require(result.read_bytes() == encode(evaluate(plan, refs, prior, marker)), "byte-identical recovery energy replay")
        print(args.study_sha256)
    else:
        from audit_energy import audit
        checked = audit(plan, refs, prior, load(result), marker)
        sys.stdout.buffer.write(encode(checked | marker | {"study_sha256": args.study_sha256}))


if __name__ == "__main__":
    main()
