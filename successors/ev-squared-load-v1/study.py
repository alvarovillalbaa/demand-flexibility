"""Freeze and run exact squared-load scheduling with thermal certificates."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from level import allocate


HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-thermal-rebound-v1")
RECEIPT = OWNER / "docs/results/2026/11-26/ev-thermal-rebound-verification.json"
FILES = ("README.md", "protocol.json", "level.py", "study.py", "verify_study.py", "tests/test_level.py")
BOUNDARIES = ("gross", "grid_net")


def need(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False) + "\n").encode()


def bind(plan):
    need(sha(RECEIPT) == plan["thermal_receipt_sha256"], "pinned previous thermal result")
    receipt = load(RECEIPT)
    need(receipt["status"] == "PASS", "accepted original and refined thermal evidence")
    for path, pin in receipt["files_sha256"].items():
        need(sha(OWNER / path) == pin, f"unchanged parent artifact {path}")
    for frozen in ("freeze.json", "refinement-freeze.json"):
        for path, pin in load(PARENT / frozen)["files_sha256"].items():
            need(sha(PARENT / path) == pin, f"unchanged proof implementation {path}")
    sys.path.insert(0, str(PARENT))
    try:
        import audit as parent_audit
        import refine
        import run as parent_run
        import thermal
    finally:
        sys.path.pop(0)
    bound = parent_run.bind(load(PARENT / "protocol.json"))
    earlier = load(PARENT / "results/study.json")
    revision = load(PARENT / "results/refinement.json")
    revised = {(r["day"], r["extension_h"], r["boundary"]): r["status"] for r in revision["roles"]}
    need(set(revised.values()) == {"certified_nonincrease"}, "all parent day roles resolved")
    return parent_run, parent_audit, thermal, refine, bound, earlier, revised


def heating(before, after, thermal, refine, plan):
    reference, alternative = thermal.losses(before), thermal.losses(after)
    leaves = thermal.signs(reference, alternative, plan["bernstein_maximum_depth"])
    values = {a: thermal.peak(alternative, Q(a)) - thermal.peak(reference, Q(a))
              for a in plan["retention_anchors"]}
    remaining = [leaf for leaf in leaves if leaf["sign"] == "unresolved"]
    supplements = []
    if any(v > 0 for v in values.values()) or any(l["sign"] == "higher" for l in leaves):
        status = "raised"
    else:
        for leaf in remaining:
            refinement = refine.classify(reference, alternative, leaf, plan["refinement_maximum_depth"], before, after)
            supplements.append(refinement)
        statuses = {p["status"] for p in supplements}
        status = "raised" if "raised" in statuses else "unresolved" if "unresolved" in statuses else "certified_nonincrease"
    return {"status": status, "anchor_changes_kW2": values, "leaves": leaves, "refinements": supplements}


def input_roles(plan, sources):
    parent_run, _, _, _, packed, accepted, revised = sources
    _, original, decoder, hourly, dispatch = packed
    calendar, _, tape = decoder.dataset(original, decoder.read(original, hourly))
    need(tape == accepted["source_hour_tape_sha256"] == dispatch["source_hour_tape_sha256"], "unchanged meter support")
    session_windows = parent_run.module("scheduling", parent_run.EV).windows
    event = set(original["event_hours_utc"])
    for prior, witness, (label, _, measured) in zip(accepted["days"], dispatch["days"], calendar, strict=True):
        need(label == prior["day"] == witness["day"] and witness["status"] == prior["status"], "unchanged calendar")
        if witness["status"] != "analyzed":
            yield label, prior["status"], None
            continue
        ev = [record[-1] for record in measured]
        grid = [i - e for i, e, _, _ in measured]
        gross = [i - e + pv for i, e, pv, _ in measured]
        base = {k: [p - e for p, e in zip(vector, ev, strict=True)]
                for k, vector in (("gross", gross), ("grid_net", grid))}
        data = {}
        for h in plan["extensions_h"]:
            extra = str(h)
            peaks = prior["extensions"][extra]["gross_peaks_kW"]
            cap = [Q(peaks["event" if t in event else "post_event" if t > max(event) else "whole_day"][1])
                   for t in range(24)]
            old = list(map(Q, witness["extensions"][extra]["post_guarded"]["schedule_kWh"]))
            need(all(g + x <= c for g, x, c in zip(base["gross"], old, cap, strict=True)), "feasible inherited envelope")
            jobs = list(session_windows(ev, h))
            headroom = [Q(0)] * 24
            for start, _, end, _, rate in jobs:
                for j in range(start, end):
                    headroom[j] = min(rate, cap[j] - base["gross"][j])
            need(all(0 <= x <= limit for x, limit in zip(old, headroom, strict=True)), "retained hourly charger limits")
            initial = {k: revised.get((label, extra, k), value["status"])
                       for k, value in prior["extensions"][extra]["proxies"].items()}
            data[extra] = (ev, base, cap, jobs, headroom, old, initial)
        yield label, prior["status"], data


def applied(background, schedule):
    return [b + x for b, x in zip(background, schedule, strict=True)]


def magnitude(background, schedule):
    return sum(p * p for p in applied(background, schedule))


def case(data, plan, thermal, refine, cache):
    ev, base, cap, jobs, limits, old, initial = data
    minimizers = {}
    for boundary, vector in base.items():
        optimum = [Q(0)] * 24
        for start, _, end, energy, _ in jobs:
            optimum[start:end] = allocate(vector[start:end], limits[start:end], energy)
        minimizers[boundary] = optimum
    observed = {k: applied(b, ev) for k, b in base.items()}
    attempted = {}
    prior_qualified = all(value == "certified_nonincrease" for value in initial.values())
    selected = ("inherited", magnitude(base["gross"], old), old) if prior_qualified else None
    for w in plan["net_optimum_blend_fraction"]:
        ratio = Q(w)
        schedule = [(1 - ratio) * a + ratio * b for a, b in zip(minimizers["gross"], minimizers["grid_net"], strict=True)]
        need(all(0 <= x <= h for x, h in zip(schedule, limits, strict=True))
             and all(sum(schedule[start:end]) == energy for start, _, end, energy, _ in jobs),
             "exact session service and common electrical ceilings")
        after = {k: applied(b, schedule) for k, b in base.items()}
        records = {}
        for k in BOUNDARIES:
            key = tuple(observed[k]), tuple(after[k])
            if key not in cache:
                cache[key] = heating(observed[k], after[k], thermal, refine, plan)
            records[k] = cache[key]
        totals = {k: sum(p * p for p in vector) for k, vector in after.items()}
        qualifies = all(record["status"] == "certified_nonincrease" for record in records.values())
        attempted[w] = {"schedule_kWh": schedule, "thermal": records, "squared_load_sum_kW2": totals,
                        "jointly_certified": qualifies}
        if qualifies and (selected is None or totals["gross"] < selected[1]):
            selected = w, totals["gross"], schedule
    move = lambda schedule: sum(abs(x - y) for x, y in zip(schedule, ev, strict=True)) / 2
    return {"inherited_boundary_status": initial, "inherited_jointly_certified": prior_qualified,
            "electrical_ceiling_kW": cap, "variants": attempted,
            "selected": None if selected is None else selected[0],
            "inherited_moved_kWh": move(old), "selected_moved_kWh": None if selected is None else move(selected[2])}


def summary(days, extra, weights):
    counts, selected_by, variants = Counter(), Counter(), {w: Counter() for w in weights}
    old_move = new_move = Q(0)
    for d in days:
        if d["status"] != "analyzed":
            continue
        c = d["extensions"][extra]
        counts["days"] += 1
        if c["inherited_jointly_certified"]:
            counts["inherited_joint"] += 1
        for w, row in c["variants"].items():
            for b, proof in row["thermal"].items():
                variants[w][b + "_" + proof["status"]] += 1
            if row["jointly_certified"]:
                variants[w]["jointly_certified"] += 1
        if c["selected"] is None:
            counts["no_tested_certificate"] += 1
        else:
            counts["selected_joint"] += 1
            selected_by[c["selected"]] += 1
            old_move += c["inherited_moved_kWh"]
            new_move += c["selected_moved_kWh"]
            if not c["inherited_jointly_certified"]:
                counts["additional_joint_certificate"] += 1
    return {"counts": counts, "selected_by": selected_by, "variants": variants,
            "matched_inherited_moved_kWh": old_move, "selected_moved_kWh": new_move}


def study(plan, pin, sources):
    _, _, thermal, refine, _, _, _ = sources
    cache = {}
    reports = []
    for day, status, data in input_roles(plan, sources):
        row = {"day": day, "status": status}
        if status == "analyzed":
            row["extensions"] = {key: case(inputs, plan, thermal, refine, cache) for key, inputs in data.items()}
        reports.append(row)
    summaries = {k: summary(reports, k, plan["net_optimum_blend_fraction"]) for k in map(str, plan["extensions_h"])}
    return {"study": plan["study"], "freeze_sha256": pin, "unique_thermal_comparisons": len(cache),
            "summaries": summaries, "days": reports}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    args = cli.parse_args()
    plan = load(HERE / "protocol.json")
    inputs = bind(plan)
    path = HERE / "freeze.json"
    registration = {"study": plan["study"], "before_scheduling": True,
                    "files_sha256": {name: sha(HERE / name) for name in FILES}}
    if args.mode == "freeze":
        with path.open("xb") as stream:
            stream.write(encode(registration))
        print(sha(path))
        return
    pin = args.freeze_sha256
    need(sha(path) == pin and load(path) == registration, "external pin and unchanged protocol")
    target = HERE / "results"
    if args.mode == "capture":
        target.mkdir()

    def save(name, content):
        file, raw = target / name, encode(content)
        if args.mode == "capture":
            with file.open("xb") as stream:
                stream.write(raw)
        else:
            need(file.read_bytes() == raw, "byte-identical replay")

    save("first-attempt.json", {"exclusive": True, "freeze_sha256": pin})
    result = study(plan, pin, inputs)
    save("study.json", result)
    print(json.dumps({"status": "PASS", "primary_counts": result["summaries"][str(plan["primary_extension_h"])]["counts"],
                      "study_sha256": sha(target / "study.json")}))


if __name__ == "__main__":
    main()
