"""Freeze or replay a daily thermal guard over the inherited EV options."""

import argparse
from collections import Counter
from fractions import Fraction as Q
import json
from math import ceil, floor
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-thermal-carry-v1")
RECEIPT = OWNER / "docs/results/2026/11-26/ev-thermal-carry-verification.json"
FILES = ("README.md", "protocol.json", "guard.py", "run_guard.py", "audit_guard.py", "tests/test_guard.py")
ARMS = ("whole_schedules", "partial_schedules")

sys.path.insert(0, str(PARENT))
import run_carry as history
from run_carry import BOUNDARIES, encode, load, need, sha
sys.path.pop(0)

from guard import baseline_room, constraints, event_peak, limit, optimum, value


def bind(plan):
    need(sha(RECEIPT) == plan["carry_receipt_sha256"], "pinned chronological receipt")
    receipt = load(RECEIPT)
    need(receipt["status"] == "PASS" and receipt["source"]["dataset"] == plan["dataset"], "same CoSSMic body")
    for name, pin in receipt["files_sha256"].items():
        need(sha(OWNER / name) == pin, f"unchanged chronological evidence {name}")
    inherited = load(PARENT / "protocol.json")
    history.check_freeze(inherited, receipt["files_sha256"][f"successors/{PARENT.name}/freeze.json"])
    return inherited, history.bind(inherited), load(PARENT / "results/study.json")


def build_inputs(plan, source, decoder=None):
    inherited, (kit, squared, residual), carry = source
    _, _, _, _, packed, _, _ = kit
    _, meter, parser, raw, dispatch = packed
    if decoder is None:
        days, _, tape_hash = parser.dataset(meter, parser.read(meter, raw))
    else:
        days, tape_hash = decoder(kit[0], meter, parser, raw)
    need(tape_hash == carry["source_hour_tape_sha256"], "same metered chronology")
    ext = str(inherited["additional_availability_h"])
    extra = {c["day"]: c["schedule_kWh"] for c in residual["rows"] if c["extension"] == ext and c["status"] == "jointly_certified"}
    events = meter["event_hours_utc"]
    rows = []
    for data, past, old, new in zip(days, carry["days"], dispatch["days"], squared["days"], strict=True):
        day, quality, observed = data
        need(day == past["day"] == old["day"] == new["day"] and quality == old["quality"] and old["status"] == past["status"],
             "same retained date and meter disposition")
        status = past["status"]
        if observed is None:
            need(status == "unavailable", "same gaps")
            rows.append((day, status, None, {}, []))
            continue
        ev = [r[-1] for r in observed]
        net = [i-e for i, e, _, _ in observed]
        recorded = {"grid_net": net, "gross": [p+v for p, (_, _, v, _) in zip(net, observed, strict=True)]}
        candidates = {}
        if status == "analyzed":
            src = new["extensions"][ext]
            parent = old["extensions"][ext]["post_guarded"]["schedule_kWh"]
            schedules = {"post_guarded": parent, **{k: v["schedule_kWh"] for k, v in src["variants"].items()}}
            if day in extra:
                schedules["residual"] = extra[day]
            need(set(schedules) <= set(plan["candidate_order"]), "complete registered candidate roster")
            candidates = {k: [Q(v)-e for v, e in zip(schedules[k], ev, strict=True)]
                          for k in plan["candidate_order"] if k in schedules}
        rows.append((day, status, recorded, candidates, ev))
    return rows, events, tape_hash


def choose_day(recorded, options, event, rooms, previous, grid, arm):
    slate = {}
    base = max(recorded["gross"][i] for i in event)
    winner = "recorded"
    best = (base, Q(0))
    tail = {k: a**24 * previous[k] for k, (_, a, _) in rooms.items()}
    for name, delta in options.items():
        matrix = {k: constraints(recorded[b], delta, a, previous[k], caps) for k, (b, a, caps) in rooms.items()}
        cells = [r for prefix in matrix.values() for r in prefix]
        if arm == "whole_schedules":
            extent = grid if all(value(r, Q(1)) <= 0 for r in cells) else 0
            picked = extent
        else:
            extent = limit(cells, grid)
            picked = optimum(recorded["gross"], delta, event, extent, grid)
        fraction = Q(picked, grid)
        objective = (event_peak(recorded["gross"], delta, event, fraction), fraction * sum(map(abs, delta))/2)
        slate[name] = {"upper_fraction_steps": extent, "event_optimum_steps": picked}
        if objective < best:
            best, winner = objective, name
            tail = {k: value(r[-1], fraction) for k, r in matrix.items()}
    need(all(x <= 0 for x in tail.values()), "closing invariant protects the following opening")
    return {"selected": winner, "best_candidates": slate,
            "peak_reduction_kW": base-best[0], "reassigned_kWh": best[1]}, tail


def summary(rows, targets):
    expected = [r for r in rows if r["status"] == "analyzed"]
    reference = sum(r["post_guarded_reduction_kW"] for r in expected)
    out = {"charging_days": len(expected), "post_guarded_mean_reduction_kW": reference/len(expected),
           "post_guarded_positive_days": sum(r["post_guarded_reduction_kW"] > 0 for r in expected), "arms": {}}
    for arm in ARMS:
        differences = [r["arms"][arm]["peak_reduction_kW"] for r in expected]
        total = sum(differences)
        out["arms"][arm] = {"positive_days": sum(x > 0 for x in differences),
            "full_benefit_days": sum(x == r["post_guarded_reduction_kW"] > 0 for x, r in zip(differences, expected, strict=True)),
            "mean_reduction_kW": total/len(expected), "fraction_of_post_guarded_reduction": total/reference,
            "reassigned_kWh": sum(r["arms"][arm]["reassigned_kWh"] for r in expected),
            "selected_counts": dict(Counter(r["arms"][arm]["selected"] for r in expected)),
            "selected_partial_days": sum(0 < r["arms"][arm]["fraction_steps"] < targets for r in expected)}
    return out


def study(plan, pin, source):
    inherited, _, archived = source
    data, event, tape_hash = build_inputs(plan, source)
    start = {r["first_day"]: r for r in archived["runs"]}
    pairs = {f"{boundary}/{tag}": (boundary, Q(tag)) for boundary in BOUNDARIES for tag in inherited["retention_per_hour"]}
    grid, scale = plan["blend_grid"], inherited["reporting_scale_per_kW2"]
    results = []
    openings = None
    for day, status, recorded, options, _ in data:
        row = {"day": day, "status": status}
        if recorded is None:
            openings = None
            results.append(row)
            continue
        if openings is None:
            openings = {k: (Q(0), Q(start[day]["opening_upper_kW2"][b])) for k, (b, _) in pairs.items()}
            tails = {arm: dict.fromkeys(pairs, Q(0)) for arm in ARMS}
        rooms = {}
        for key, (boundary, retention) in pairs.items():
            caps, openings[key] = baseline_room(recorded[boundary], retention, openings[key])
            rooms[key] = (boundary, retention, caps)
        row["arms"] = {}
        base = max(recorded["gross"][h] for h in event)
        if options:
            row["post_guarded_reduction_kW"] = base-event_peak(recorded["gross"], options["post_guarded"], event, Q(1))
        for arm in ARMS:
            card, tails[arm] = choose_day(recorded, options, event, rooms, tails[arm], grid, arm)
            selected = card["selected"]
            steps = card["best_candidates"][selected]["event_optimum_steps"] if selected != "recorded" else 0
            card["fraction_steps"] = steps
            card["closing_delta_scaled"] = {k: [floor(v*scale), ceil(v*scale)] for k, v in tails[arm].items()}
            row["arms"][arm] = card
        results.append(row)
    return {"study": plan["study"], "freeze_sha256": pin, "source_hour_tape_sha256": tape_hash,
            "runs": archived["runs"], "days": results, "summary": summary(results, grid)}


def manifest(plan):
    return {"study": plan["study"], "before_first_guard_scores": True,
            "files_sha256": {f: sha(HERE / f) for f in FILES}}


def check_freeze(plan, pin):
    file = HERE / "freeze.json"
    need(pin == sha(file) and load(file) == manifest(plan), "external pin and unchanged guard method")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "capture", "replay"))
    p.add_argument("--freeze-sha256")
    args = p.parse_args()
    plan = load(HERE / "protocol.json")
    source = bind(plan)

    def save(file, value):
        data = encode(value)
        if args.mode == "replay":
            need(file.read_bytes() == data, f"exact replay {file.name}")
        else:
            with file.open("xb") as stream:
                stream.write(data)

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
    save(out / "study.json", study(plan, pin, source))
    print(json.dumps({"status": "PASS", "study_sha256": sha(out / "study.json")}))


if __name__ == "__main__":
    main()
