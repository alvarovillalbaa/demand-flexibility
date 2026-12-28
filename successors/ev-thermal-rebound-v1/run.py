"""Freeze and replay thermal signs for the retained EV schedules."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

from thermal import losses, peak, signs


HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-rebound-frontier-v1")
EV = HERE.with_name("metered-ev-shift-v1")
RECEIPT = OWNER / "docs/results/2026/11-25/ev-rebound-frontier-verification.json"
FILES = ("README.md", "protocol.json", "thermal.py", "run.py", "audit.py", "tests/test_thermal.py")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def encoded(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False) + "\n").encode()


def module(name, directory):
    spec = importlib.util.spec_from_file_location(name, directory / (name + ".py"))
    tool = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(directory))
    try:
        spec.loader.exec_module(tool)
    finally:
        sys.path.pop(0)
    return tool


def bind(plan):
    need(digest(RECEIPT) == plan["frontier_receipt_sha256"], "accepted post-guarded schedules")
    receipt = read(RECEIPT)
    need(receipt["status"] == "PASS", "accepted energy and electrical witnesses")
    for name, pin in receipt["artifacts_sha256"].items():
        need(digest(OWNER / name) == pin, f"unchanged predecessor evidence: {name}")
    for directory in (PARENT, EV):
        for name, pin in read(directory / "freeze.json")["files_sha256"].items():
            need(digest(directory / name) == pin, f"frozen predecessor {name}")
    original = read(EV / "protocol.json")
    source = module("source", EV)
    hourly = source.inspect_source(original, read(EV / "source-binding.json"))
    return receipt, original, source, hourly, read(PARENT / "results/study.json")


def score(power, shifted, plan):
    reference, candidate = losses(power), losses(shifted)
    leaves = signs(reference, candidate, plan["maximum_dyadic_depth"])
    anchors = {}
    for text in plan["anchor_retention_per_hour"]:
        a, b = (peak(rows, Q(text)) for rows in (reference, candidate))
        anchors[text] = {"recorded_peak_kW2": a, "shifted_peak_kW2": b, "change_kW2": b - a}
    classes = {leaf["sign"] for leaf in leaves}
    status = ("raised" if "higher" in classes or any(v["change_kW2"] > 0 for v in anchors.values()) else
              "unresolved" if "unresolved" in classes else "certified_nonincrease")
    return {"status": status, "electrical_peak_increased": max(map(abs, shifted)) > max(map(abs, power)),
            "anchors": anchors, "leaves": leaves}


def summarize(days, boundary, extension, knots):
    classes, anchor_signs = Counter(), {q: Counter() for q in knots}
    worst = None
    unresolved_leaves = same_peak_raises = 0
    for d in days:
        if d["status"] != "analyzed":
            continue
        ext = d["extensions"][str(extension)]
        band = ext["proxies"][boundary]
        classes[band["status"]] += 1
        same_peak_raises += band["status"] == "raised" and not band["electrical_peak_increased"]
        unresolved_leaves += sum(r["sign"] == "unresolved" for r in band["leaves"])
        for q, value in band["anchors"].items():
            delta = value["change_kW2"]
            anchor_signs[q]["higher" if delta > 0 else "lower" if delta < 0 else "equal"] += 1
        delta = band["anchors"]["3/4"]["change_kW2"]
        if delta > 0 and (worst is None or delta > worst["change_kW2"]):
            worst = {"day": d["day"], "change_kW2": delta,
                     "gross_peaks_kW": ext["gross_peaks_kW"], "thermal": band["anchors"]["3/4"]}
    return {"status_counts": classes, "raised_without_electrical_peak_increase": same_peak_raises,
            "unresolved_leaves": unresolved_leaves, "anchor_signs": anchor_signs, "maximum_pos_at_three_quarters": worst}


def study(plan, pin, data):
    receipt, original, source, hourly, parent = data
    calendar, _, tape = source.dataset(original, source.read(original, hourly))
    need(tape == parent["source_hour_tape_sha256"] == receipt["source_hour_tape_sha256"],
         "same hourly admission and observed values")
    events = set(original["event_hours_utc"])
    windows = module("scheduling", EV).windows
    days = []
    for (label, quality, readings), frozen in zip(calendar, parent["days"], strict=True):
        need(label == frozen["day"] and quality == frozen["quality"], "aligned source calendar")
        day = {"day": label, "status": frozen["status"]}
        if day["status"] == "analyzed":
            imports, exports, pv, ev = zip(*readings, strict=True)
            grid = [i - e for i, e in zip(imports, exports, strict=True)]
            gross = [n + v for n, v in zip(grid, pv, strict=True)]
            bg = [g - e for g, e in zip(gross, ev, strict=True)]
            day["extensions"] = {}
            for hours in plan["extensions_h"]:
                row = frozen["extensions"][str(hours)]["post_guarded"]
                schedule = list(map(Q, row["schedule_kWh"]))
                need(len(schedule) == 24 and sum(schedule) == sum(ev), "matched AC energy")
                allowed = set()
                for start, _, end, energy, rate in windows(ev, hours):
                    slots = set(range(start, end))
                    need(not allowed & slots and sum(schedule[k] for k in slots) == energy
                         and all(0 <= schedule[k] <= rate for k in slots), "retained service constraints")
                    allowed |= slots
                need(all(not v or i in allowed for i, v in enumerate(schedule)), "no charge outside sessions")
                changed = [l + z for l, z in zip(bg, schedule, strict=True)]
                n_changed = [n + a - b for n, a, b in zip(grid, schedule, ev, strict=True)]
                masks = {"whole_day": range(24), "event": sorted(events), "post_event": range(max(events) + 1, 24)}
                electrical = {label: [max(gross[i] for i in ids), max(changed[i] for i in ids)]
                              for label, ids in masks.items()}
                need(all(shift <= base for base, shift in electrical.values()) and sum(changed) == sum(gross),
                     "matched energy and nonhigher gross peaks")
                need(dict(zip(("day_peak_kW", "event_peak_kW", "post_peak_kW"), (v[1] for v in electrical.values()), strict=True))
                     == {k: Q(v) for k, v in row["metrics"].items() if k.endswith("_peak_kW")}, "retained peak results")
                day["extensions"][str(hours)] = {"gross_peaks_kW": electrical, "proxies": {
                    "gross": score(gross, changed, plan), "grid_net": score(grid, n_changed, plan)}}
        days.append(day)
    labels = Counter(d["status"] for d in days)
    need(len(days) == receipt["checks"]["calendar_days_retained"]
         and labels["analyzed"] == receipt["checks"]["analyzed_days"], "complete retained and excluded days")
    sums = {str(n): {b: summarize(days, b, n, plan["anchor_retention_per_hour"]) for b in plan["power_boundaries"]}
            for n in plan["extensions_h"]}
    return {"study": plan["study"], "freeze_sha256": pin, "day_status_counts": labels,
            "source_hour_tape_sha256": tape, "summaries": sums, "days": days}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    args = cli.parse_args()
    plan = read(HERE / "protocol.json")
    sources = bind(plan)
    freeze = HERE / "freeze.json"
    baseline = {"study": plan["study"], "frozen_before_thermal_scoring": True,
                "files_sha256": {name: digest(HERE / name) for name in FILES}}
    if args.mode == "freeze":
        with freeze.open("xb") as stream:
            stream.write(encoded(baseline))
        print(digest(freeze))
        return
    pin = args.freeze_sha256
    need(digest(freeze) == pin and read(freeze) == baseline, "external pin and unchanged protocol")
    out = HERE / "results"
    if args.mode == "capture":
        out.mkdir()

    def retain(name, data):
        path, body = out / name, encoded(data)
        if args.mode == "capture":
            with path.open("xb") as stream:
                stream.write(body)
        else:
            need(path.read_bytes() == body, f"byte-identical replay {name}")

    retain("first-attempt.json", {"exclusive": True, "freeze_sha256": pin})
    result = study(plan, pin, sources)
    retain("study.json", result)
    summary = result["summaries"][str(plan["primary_extension_h"])][plan["primary_power_boundary"]]
    print(json.dumps({"status": "PASS", "primary_counts": summary["status_counts"],
                      "study_sha256": digest(out / "study.json")}))


if __name__ == "__main__":
    main()
