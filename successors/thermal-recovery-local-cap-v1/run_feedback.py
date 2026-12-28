"""Capture recovery under local power clipping and stock-only feedback."""

import argparse
from fractions import Fraction as Q
from itertools import pairwise
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
BAND = HERE.with_name("thermal-recovery-headroom-v1.1")
TAIL = HERE.with_name("thermal-recovery-headroom-v1.2")
RECEIPT = OWNER / "docs/results/2026/12-02/thermal-recovery-headroom-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(BAND))
from run_band import BandRecovery, bind as bind_band, claim, encode, file_hash, load, require, round_stock, setup
from run_headroom import evaluate_stock
from recovery import heat_ceiling, power_of


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["headroom_receipt_sha256"]
    require(file_hash(RECEIPT) == pin, "pinned headroom receipt")
    proof = load(RECEIPT)
    require(proof["status"] == proof["independent_audit"]["status"] == "PASS"
            and proof["byte_identical_replay"]
            and all(file_hash(ROOT / p) == h for p, h in proof["files_sha256_relative_to_workspace"].items()),
            "same verified case inputs, headroom bounds and late continuation")
    _, refs, _, band_method = bind_band()
    study = BAND / "results/study.json"
    require(load(BAND / "freeze.json") == band_method and file_hash(study) == proof["band_study_sha256"],
            "pinned notified-policy study")
    files = ("protocol.json", "README.md", "run_feedback.py", "audit_feedback.py", "verify_export.py")
    method = {"study": plan["study"], "headroom_receipt_sha256": pin,
              "files_sha256": {p: file_hash(HERE / p) for p in files}}
    return refs, load(study), method


def prefix_minima(model, cap, count):
    """Minimize each prefix stock over tapes with at most each count."""
    normal, locked = model.bounds(cap)
    minima = [model.opening] * (count + 1)
    result = []
    for i, (ordinary, restricted) in enumerate(zip(normal, locked, strict=True)):
        retained = [model.store.retention * x for x in minima]
        ceiling = model.upper[i + 1]
        minima = [min(ceiling, retained[0] + ordinary)] + [
            min(ceiling, current + ordinary, previous + restricted)
            for previous, current in pairwise(retained)
        ]
        result.append(minima[-1])
    return result


def dispatch(model, cap, locks):
    """Request from current stock and nominal cap, then simulate local enforcement."""
    stock, requests = [model.opening], []
    normal, restricted = model.bounds(cap)
    for i, row in enumerate(model.rows):
        kept = model.store.retention * stock[-1]
        request = min(model.upper[i + 1], kept + normal[i]) - kept
        change = request / model.store.charge_eff if request >= 0 else request * model.store.discharge_eff
        requests.append(power_of(row.heat + change, row, model.store))
        realized = min(request, restricted[i]) if i in locks else request
        stock.append(kept + realized)
        require(0 <= stock[-1] <= model.upper[i + 1], "bounded executed stock")
    require(model.target <= stock[-1], "deadline stock from local enforcement")
    return evaluate_stock(model.rows, model.store, stock) | {"requested_electrical_path_kW": requests}


def capture(refs, prior, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end, stop = (prior[k] for k in ("event_end_hour", "recovery_end_hour"))
    epsilon = Q(prior["terminal_tolerance_kWh_th"])
    programs = {(p["scenario_id"], p["arm_id"]):p for p in archive["programs"]}
    scenarios = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, rows, baseline, treated = setup(case, {a: programs[tag, a] for a in ("baseline", "treatment")})
        base_power = [h["electrical_kw"] for h in baseline[end:stop]]
        target = baseline[stop-1]["store_kwh"]
        band = max(Q(0), target-epsilon), min(store.capacity, target+epsilon)
        model = BandRecovery(rows[end:stop], base_power, store, round_stock(treated[end-1]["store_kwh"]), band)
        earlier = prior["scenarios"][tag]
        cards = []
        for row in earlier["cases"]:
            budget, value = row["allowed_locked_hours"], row["minimum_peak_kW"]
            cap = model.ceiling if value is None else Q(value)
            require(all(heat_ceiling(h, min(a, cap), store) >= h.power_floor
                        and min(a, cap) >= store.idle
                        for h, a in zip(model.rows, base_power, strict=True)), "local cap admits minimum heat")
            minima = prefix_minima(model, cap, budget)
            fits = min(minima) >= 0 and minima[-1] >= model.target
            require(fits == (value is not None), "same feasibility under local clipping")
            witnesses = []
            for old in row["plant_witnesses"]:
                path = dispatch(model, cap, set(old["lock_hours"]))
                difference = sum(path["electrical_path_kW"]) - sum(map(Q, old["path"]["electrical_path_kW"]))
                witnesses.append({"lock_hours": old["lock_hours"], "path": path,
                                  "recovery_energy_difference_kWh": difference})
            cards.append({"allowed_locked_hours": budget, "tested_cap_kW": cap,
                          "minimum_peak_kW": value, "minimum_stock_by_prefix_kWh_th": minima,
                          "plant_witnesses": witnesses})
        scenarios[tag] = {"cases": cards}
    return marker | {"event_end_hour": end, "recovery_end_hour": stop, "scenarios": scenarios,
                     "common_guaranteed_hours_by_extra_W": prior["common_guaranteed_hours_by_extra_W"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    args = parser.parse_args()
    refs, prior, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh local-cap study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned local-cap freeze")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
    else:
        require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned local-cap result")
    if args.action == "audit":
        from audit_feedback import audit
        check = audit(refs, prior, load(study), marker)
        sys.stdout.buffer.write(encode(check | {"study_sha256": args.study_sha256}))
        return
    result = capture(refs, prior, marker)
    if args.action == "capture":
        claim(study, result)
    else:
        require(study.read_bytes() == encode(result), "byte-identical local-cap replay")
    print(file_hash(study))


if __name__ == "__main__":
    main()
