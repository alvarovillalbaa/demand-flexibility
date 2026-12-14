"""Bind the two thermal owners' artifacts and solve exact recovery caps."""

import argparse
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from recovery import Hour, Store, minimum

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
OFFERS = HERE.with_name("thermal-offer-exchange-v1")
sys.path.insert(0, str(OFFERS))
from thermal_offer import require

RECEIPT = OWNER / "docs/results/2026/11-16/thermal-offer-exchange-v1-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("README.md", "protocol.json", "recovery.py", "run_recovery.py", "audit_recovery.py", "tests/test_recovery.py")
MODES = ("same_hour_headroom", "absolute_peak")
QUANTUM = 10**9


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path, *, exact=False):
    return json.loads(path.read_bytes(), parse_float=Q if exact else float)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False) + "\n").encode()


def bind():
    plan = load(HERE / "protocol.json")
    method = OFFERS / "freeze.json"
    require(file_hash(RECEIPT) == plan["offer_receipt_sha256"] and file_hash(method) == plan["offer_method_freeze_sha256"],
            "pinned thermal offer evidence")
    receipt = load(RECEIPT)
    require(receipt["checks"]["result"] == "PASS"
            and all(file_hash(OFFERS / p) == h for p, h in load(method)["files"].items()), "unchanged plant verifier")
    refs = {}
    for label in ("EN-04", "EN-05"):
        evidence = receipt["artifacts"][label]
        path = ROOT / evidence["payload"]
        sidecar = path.with_name(path.name + ".artifact.json")
        require(file_hash(path) == evidence["sha256"] and file_hash(sidecar) == evidence["artifact_sidecar_sha256"]
                and load(sidecar)["payload_sha256"] == evidence["sha256"], "pinned producer and offer payloads")
        refs[label] = path
    expected = {"study": plan["study"], "offer_receipt_sha256": plan["offer_receipt_sha256"],
                "source_sha256": {k: file_hash(v) for k, v in refs.items()},
                "files_sha256": {p: file_hash(HERE / p) for p in FILES}}
    return plan, refs, expected


def round_stock(value):
    return Q(round(value * QUANTUM), QUANTUM)


def coefficient(record, x, y):
    xs, ys, values = record["source_c"], record["supply_c"], record["cop"]
    require(xs[0] <= x <= xs[-1] and ys[0] <= y <= ys[-1], "no COP extrapolation")
    i = next(i for i in range(len(xs) - 1) if x <= xs[i + 1])
    j = next(j for j in range(len(ys) - 1) if y <= ys[j + 1])
    a, b = Q(x - xs[i], xs[i + 1] - xs[i]), Q(y - ys[j], ys[j + 1] - ys[j])
    return sum((a if dx else 1 - a) * (b if dy else 1 - b) * values[i+dx][j+dy]
               for dx in (0, 1) for dy in (0, 1))


def setup(case, by_arm):
    plant, scenario = case["plant"], case["scenario"]
    require(scenario["use_case"] == "heating" and not plant["heat_recovery"]
            and scenario["sensor_bias_c"] == scenario["actuator_delay"] == 0 and scenario["map_factor"] == 1,
            "same nominal heating-only plant")
    store = Store(1 - plant["loss_per_h"], plant["charge_efficiency"], plant["discharge_efficiency"],
                  plant["storage_kwh"], plant["control_kw"], sum(plant[k] for k in ("pump_kw", "fan_kw", "control_kw")))
    flow = Q("4.18") * (scenario["supply_c"] - scenario["return_c"]) * plant["flow_max_kg_s"]
    responses = [by_arm[k]["response"] for k in ("baseline", "treatment")]
    require(all(r["valid"] and len(r["trace"]) == 48 for r in responses), "two full admitted thermal histories")
    hours = []
    for row, b, t in zip(scenario["intervals"], *(r["trace"] for r in responses), strict=True):
        heat = scenario["conductance_kw_k"] * (scenario["target_c"] - row["outdoor_c"]) - row["internal_kw"]
        eta = coefficient(plant["heating"], row["outdoor_c"], scenario["supply_c"])
        top = heat + plant["storage_power_kw"]
        require(0 <= heat and 1 < eta and top <= min(flow, plant["rated_kw"])
                and all(x["start_utc"] == row["start_utc"] and x["end_utc"] == row["end_utc"]
                        and abs(x["temperature_c"] - scenario["target_c"]) <= Q("1e-8")
                        and abs(x["useful_heating_kw"] - heat) <= Q("1e-8") for x in (b,t)),
                "fixed zone service and full heat pump command span")
        hours.append(Hour(heat, eta, max(0, heat - plant["storage_power_kw"]), top))
    return store, hours, *[r["trace"] for r in responses]


def evaluate(plan, refs, marker):
    source, archive = (load(refs[name], exact=True) for name in ("EN-04", "EN-05"))
    clock = source["protocol"]
    begin, end, boundary = (clock[key] for key in ("event_start_hour", "event_end_hour", "recovery_end_hour"))
    require((begin, end, boundary) == (18, 20, 44) and archive["producer_artifact_id"] == source["artifact_id"],
            "same paired event and recovery dates")
    offers = {o["scenario_id"]: o for o in archive["offers"]}
    prior = {(r["scenario_id"], r["arm_id"]): r for r in archive["programs"]}
    comparisons = {}
    for case in source["cases"]:
        scenario = case["scenario_id"]
        offer = offers[scenario]
        require(offer["admissible"] and offer["complete"], "admitted treatment only")
        store, hours, baseline, treatment = setup(case, {arm: prior[scenario, arm] for arm in ("baseline", "treatment")})
        opening = round_stock(treatment[end - 1]["store_kwh"])
        baseload = [row["electrical_kw"] for row in baseline]
        results = {}
        for after in plan["deadlines_after_event_hours"]:
            deadline = end + after
            target = round_stock(baseline[deadline - 1]["store_kwh"])
            window = baseload[end:deadline]
            limits = {}
            for mode, caps in zip(MODES, (window, [Q(0)] * after), strict=True):
                card = minimum(hours[end:deadline], caps, store, opening, target)
                card["signed_recovery_kWh"] = sum(card["electrical_path_kW"]) - sum(window)
                limits[mode] = card
            results[str(after)] = {"baseline_store_kWh_th": target,
                                   "original_treatment_minus_baseline_kWh_th": round_stock(treatment[deadline - 1]["store_kwh"]) - target,
                                   "deadline_utc": baseline[deadline - 1]["end_utc"], "limits": limits}
        comparisons[scenario] = {"event_mean_relief_kW": offer["event_mean_reduction_kw"], "event_end_store_kWh_th": opening,
                                 "original_signed_24h_rebound_kWh": offer["signed_recovery_kwh"],
                                 "original_24h_peak_kW": max(row["electrical_kw"] for row in treatment[end:boundary]),
                                 "baseline_24h_peak_kW": max(baseload[end:boundary]), "deadlines": results}
    require(len(comparisons) == 3, "all three archived scenarios")
    return {"study": marker["study"], "freeze_sha256": marker["freeze_sha256"], "event_end_hour": end,
            "comparisons": comparisons}


def claim(path, value):
    with path.open("xb") as stream:
        stream.write(encode(value))


def admit(expected, pin):
    require(file_hash(FREEZE) == pin and load(FREEZE) == expected, "externally pinned thermal recovery method")
    return {"study": expected["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    path = OUT / "study.json"
    require(load(OUT / "first-attempt.json") == marker and file_hash(path) == pin, "externally pinned recovery outcome")
    return load(path)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan, refs, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh thermal recovery study")
        claim(FREEZE, freeze)
        print(file_hash(FREEZE))
        return
    marker = admit(freeze, args.freeze_sha256)
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    result = evaluate(plan, refs, marker)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, result)
    else:
        require(path.read_bytes() == encode(result), "byte-identical thermal recovery replay")
    print(file_hash(path))


if __name__ == "__main__":
    main()
