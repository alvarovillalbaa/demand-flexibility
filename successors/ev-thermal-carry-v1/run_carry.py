"""Freeze and replay chronological heat from the archived EV schedules."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import groupby
import json
from math import lcm
from pathlib import Path
import sys

from envelopes import State, delta_range, pack


HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-squared-load-v1")
RECEIPT = OWNER / "docs/results/2026/11-26/ev-squared-load-verification.json"
FILES = ("README.md", "protocol.json", "envelopes.py", "run_carry.py", "audit_carry.py", "tests/test_carry.py")
POLICIES = ("post_guarded", "periodic_certified")

sys.path.insert(0, str(PARENT))
import study as prior
from study import BOUNDARIES, encode, load, need, sha
sys.path.pop(0)


def bind(plan):
    need(sha(RECEIPT) == plan["squared_load_receipt_sha256"], "pinned isolated-day result")
    receipt = load(RECEIPT)
    need(receipt["status"] == "PASS", "accepted original and residual evidence")
    for rel, pin in receipt["files_sha256"].items():
        need(sha(OWNER / rel) == pin, f"unchanged squared-load result {rel}")
    for f in ("freeze.json", "residual-freeze.json"):
        for rel, pin in load(PARENT / f)["files_sha256"].items():
            need(sha(PARENT / rel) == pin, f"unchanged squared-load method {rel}")
    frozen = load(PARENT / "protocol.json")
    need(plan["additional_availability_h"] == frozen["primary_extension_h"], "same primary availability")
    return prior.bind(frozen), load(PARENT / "results/study.json"), load(PARENT / "results/residual.json")


def role_inputs(plan, bound):
    kit, first, supplemental = bound
    _, _, _, _, packed, thermal, _ = kit
    _, original, source, hourly, dispatch = packed
    calendar, _, tape_hash = source.dataset(original, source.read(original, hourly))
    need(tape_hash == dispatch["source_hour_tape_sha256"] == thermal["source_hour_tape_sha256"], "same hourly meter support")
    extension = str(plan["additional_availability_h"])
    extras = {r["day"]: r for r in supplemental["rows"] if r["extension"] == extension and r["status"] == "jointly_certified"}
    windows = kit[0].module("scheduling", kit[0].EV).windows
    outcomes = []
    for measured, previous, optimized in zip(calendar, dispatch["days"], first["days"], strict=True):
        day, quality, reads = measured
        role = previous["status"]
        need(day == previous["day"] == optimized["day"] and previous["quality"] == quality and
             role == optimized["status"] and (reads is None) == (role == "unavailable"), "exact calendar and complete thermal days")
        record = {"day": day, "status": role}
        if reads is None:
            outcomes.append((record, None))
            continue
        ev = [s[3] for s in reads]
        net = [i-e for i, e, _, _ in reads]
        gross = [n+s[2] for n, s in zip(net, reads, strict=True)]
        schedules = dict.fromkeys(("recorded", *POLICIES), ev)
        selection = "recorded"
        if role == "analyzed":
            old = previous["extensions"][extension]["post_guarded"]
            optimized = optimized["extensions"][extension]
            frozen = optimized["selected"]
            schedules["post_guarded"] = list(map(Q, old["schedule_kWh"]))
            if frozen == "inherited":
                need(optimized["inherited_jointly_certified"], "inherited periodic certificate")
                schedules["periodic_certified"] = schedules["post_guarded"]
                selection = "inherited"
            elif frozen is not None:
                need(optimized["variants"][frozen]["jointly_certified"], "selected blend has both periodic certificates")
                schedules["periodic_certified"] = list(map(Q, optimized["variants"][frozen]["schedule_kWh"]))
                selection = frozen
            elif day in extras:
                schedules["periodic_certified"] = list(map(Q, extras[day]["schedule_kWh"]))
                selection = "residual"

            jobs = list(windows(ev, plan["additional_availability_h"]))
            cap = list(map(Q, optimized["electrical_ceiling_kW"]))
            allowed = {h for start, _, end, _, _ in jobs for h in range(start, end)}
            for tag, values in schedules.items():
                if tag == "recorded" or tag == "periodic_certified" and selection == "recorded":
                    continue
                need(len(values) == 24 and all(not v or h in allowed for h, v in enumerate(values)), "session support")
                need(all(sum(values[start:end]) == energy and all(0 <= v <= rate for v in values[start:end])
                         for start, _, end, energy, rate in jobs), "session energy and charger limit")
                need(all(p - e + v <= limit for p, e, v, limit in zip(gross, ev, values, cap, strict=True)), "unchanged electrical ceilings")
        record |= {"selected_periodic": selection, "changed": {tag: schedules[tag] != ev for tag in POLICIES}}
        loss = {boundary: {tag: [(p - e + v)**2 for p, e, v in zip(path, ev, charge, strict=True)]
                           for tag, charge in schedules.items()} for boundary, path in (("gross", gross), ("grid_net", net))}
        outcomes.append((record, loss))
    return outcomes, tape_hash


def summarize(rows, retentions):
    out = {}
    for key in retentions:
        stats = {}
        for boundary in BOUNDARIES:
            stats[boundary] = {}
            for tag in POLICIES:
                total, charge, changed, unchanged = Counter(), Counter(), Counter(), Counter()
                worst = None
                for d in rows:
                    if d["status"] == "unavailable":
                        continue
                    card = d["by_retention"][key][boundary][tag]
                    label = card["class"]
                    total[label] += 1
                    if d["status"] == "analyzed":
                        charge[label] += 1
                    (changed if d["changed"][tag] else unchanged)[label] += 1
                    upper = card["delta_range_scaled"][1]
                    if worst is None or upper > worst["upper_delta_scaled"]:
                        worst = {"day": d["day"], "upper_delta_scaled": upper}
                stats[boundary][tag] = {"all_complete": dict(total), "analyzed_charging": dict(charge), "changed_here": dict(changed),
                                        "unchanged_here": dict(unchanged), "worst_reported_upper_bound": worst}
        out[key] = stats
    return out


def study(plan, pin, bound):
    days, tape = role_inputs(plan, bound)
    runs = []
    scale = plan["reporting_scale_per_kW2"]
    for complete, group in groupby(days, key=lambda entry: entry[1] is not None):
        seq = list(group)
        if not complete:
            continue
        starters = {}
        for boundary in BOUNDARIES:
            losses = [x for _, by_boundary in seq for path in by_boundary[boundary].values() for x in path]
            unit = lcm(*(x.denominator for x in losses))
            largest = max(losses)
            warmest = int(largest * unit)
            starters[boundary] = largest
            for tag in plan["retention_per_hour"]:
                state = State(Q(tag), ("recorded", *POLICIES))
                for row, raw in seq:
                    data = {k: [int(x * unit) for x in v] for k, v in raw[boundary].items()}
                    envelope = state.day(data)
                    one_case = {}
                    for name in POLICIES:
                        ext = delta_range(envelope["recorded"], envelope[name], warmest)
                        one_case[name] = pack(*ext, state.denominator * unit, unit, scale)
                    row.setdefault("by_retention", {}).setdefault(tag, {})[boundary] = one_case
        runs.append({"first_day": seq[0][0]["day"], "last_day": seq[-1][0]["day"], "days": len(seq),
                     "opening_upper_kW2": starters})
    rows = [r for r, _ in days]
    return {"study": plan["study"], "freeze_sha256": pin, "source_hour_tape_sha256": tape, "runs": runs, "days": rows,
            "status_counts": dict(Counter(r["status"] for r in rows)), "summaries": summarize(rows, plan["retention_per_hour"])}


def manifest(plan):
    return {"study": plan["study"], "before_first_chronological_heat": True,
            "files_sha256": {f: sha(HERE / f) for f in FILES}}


def check_freeze(plan, pin):
    path = HERE / "freeze.json"
    need(pin == sha(path) and load(path) == manifest(plan), "external pin and unchanged carry method")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    args = cli.parse_args()
    plan = load(HERE / "protocol.json")
    bound = bind(plan)

    def save(path, data):
        body = encode(data)
        if args.mode == "replay":
            need(path.read_bytes() == body, f"byte-identical replay {path.name}")
        else:
            with path.open("xb") as file:
                file.write(body)

    if args.mode == "freeze":
        save(HERE / "freeze.json", manifest(plan))
        print(sha(HERE / "freeze.json"))
        return
    pin = args.freeze_sha256
    check_freeze(plan, pin)
    out = HERE / "results"
    if args.mode == "capture":
        out.mkdir()
    save(out / "first-attempt.json", {"exclusive": True, "freeze_sha256": pin})
    save(out / "study.json", study(plan, pin, bound))
    print(json.dumps({"status": "PASS", "study_sha256": sha(out / "study.json")}))


if __name__ == "__main__":
    main()
