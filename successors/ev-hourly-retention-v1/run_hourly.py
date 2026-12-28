"""Seal, calculate and replay the hourly retention sensitivity study."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

from hourly import advance, heat_difference, largest_passing

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-thermal-retention-v1")
RECEIPT = "docs/results/2026/11-26/ev-thermal-retention-verification.json"
METHOD = ("README.md", "protocol.json", "hourly.py", "run_hourly.py", "audit_hourly.py", "tests/test_hourly.py")
MARKER = HERE / "results/first-attempt.json"
OUT = HERE / "results/study.json"
POLICIES = ("whole_schedules", "partial_schedules", "repaired_partial", "hourly_repair")
ZERO = (Q(0),) * 24
sys.path.insert(0, str(PARENT))
import run_retention as prior
from run_retention import BOUNDARIES, encode, load, need, sha
sys.path.pop(0)


def inputs(plan, decoder=None):
    pin = plan["fixed_retention_receipt_sha256"]
    need(sha(OWNER / RECEIPT) == pin, "fixed retention receipt pin")
    receipt = load(OWNER / RECEIPT)
    need(receipt["status"] == "PASS", "accepted fixed-retention lineage")
    for path, digest in receipt["files_sha256"].items():
        need(sha(OWNER / path) == digest, f"fixed-retention artifact pin {path}")
    parent_plan = load(PARENT / "protocol.json")
    prior.frozen(parent_plan, receipt["freeze_sha256"])
    guard_plan, source, _ = prior.bind(parent_plan)
    data, event, tape = prior.parent.build_inputs(guard_plan, source, decoder=decoder)
    old = load(PARENT / "results/study.json")
    need(tape == old["source_hour_tape_sha256"] == receipt["source"]["source_hour_tape_sha256"],
         "same meter chronology")
    return data, event, tape, old, guard_plan["blend_grid"], source


def freeze_record(plan):
    return {"study": plan["study"], "before_first_hourly_retention": True,
            "files_sha256": {f: sha(HERE / f) for f in METHOD}}


def pinned(plan, pin):
    freeze = HERE / "freeze.json"
    need(sha(freeze) == pin and load(freeze) == freeze_record(plan), "frozen hourly method")


def marker(pin):
    return {"freeze_sha256": pin, "exclusive_first_capture": True}


def worst_day(power, direction, steps, grid, opening, limits):
    return {b: advance(opening[b], heat_difference(power[b], direction, Q(steps, grid)), limits)
            for b in BOUNDARIES}


def close_safe(result):
    return all(card[0] <= 0 for card in result.values())


def day_card(outcome):
    return {b: {"closing_delta_kW2": c, "all_hourly_differences_nonpositive": safe, "endpoints": word}
            for b, (c, safe, word) in outcome.items()}


def radius_case(history, center, steps, divisions):
    radius = Q(steps, divisions)
    bounds = (center - radius, center + radius)
    tails = dict.fromkeys(BOUNDARIES, Q(0))
    codes = dict.fromkeys(BOUNDARIES, "")
    for entry in history:
        if entry is None:
            tails = dict.fromkeys(BOUNDARIES, Q(0))
            codes = dict.fromkeys(BOUNDARIES, "")
            continue
        day, heat = entry
        for b in BOUNDARIES:
            tails[b], _, path = advance(tails[b], heat[b], bounds)
            codes[b] += path
            if tails[b] > 0:
                return {"day": day, "boundary": b, "endpoints_since_reset": codes[b]}
    return None


def radius_enclosure(plan, history):
    grid, cap = plan["divisions"], plan["maximum_steps"]
    center = Q(plan["center"])

    def first_failure(n):
        return radius_case(history, center, n, grid)

    need(first_failure(0) is None, "reference radius must pass")
    agreed = largest_passing(cap, lambda n: first_failure(n) is None)
    return {"pass_steps": agreed, "fail_steps": agreed + 1 if agreed < cap else None,
            "first_failure": first_failure(agreed + 1) if agreed < cap else None}


def aggregate(rows, labels):
    eligible = [r for r in rows if "reference_reduction_kW" in r]
    total_reference = sum(r["reference_reduction_kW"] for r in eligible)
    summary = {}
    for name in POLICIES:
        cards = [r["policies"][name] for r in rows if "policies" in r]
        total = sum(c["event_reduction_kW"] for c in cards)
        band_counts = {}
        for tag in labels:
            days = [c["bands"][tag] for c in cards]
            band_counts[tag] = {
                "closing_refuted_days": sum(any(Q(x["closing_delta_kW2"]) > 0 for x in row.values()) for row in days),
                "peak_certified_by_same_hour_days": sum(all(x["all_hourly_differences_nonpositive"] for x in row.values())
                                                        for row in days),
            }
        summary[name] = {"event_reduction_mean_kW": total / len(eligible), "reference_fraction": total / total_reference,
                         "positive_electrical_days": sum(c["event_reduction_kW"] > 0 for c in cards),
                         "bands": band_counts}
    return summary


def solve(plan, pin, bound):
    data, event, tape, old, grid, _ = bound
    bands = {k: tuple(map(Q, coefficients)) for k, coefficients in plan["bands"].items()}
    prior_end = None
    rows, radius_history = [], []
    for (day, status, power, directions, _), previous in zip(data, old["days"], strict=True):
        need((day, status) == (previous["day"], previous["status"]), "unchanged calendar")
        row = {"day": day, "status": status}
        rows.append(row)
        if power is None:
            prior_end = None
            radius_history.append(None)
            continue
        if prior_end is None:
            prior_end = {name: {tag: dict.fromkeys(BOUNDARIES, Q(0)) for tag in bands} for name in POLICIES}
        row["policies"] = {}
        for name in POLICIES:
            source = previous["policies"]["partial_schedules" if name == "hourly_repair" else name]
            selection = source["selected_direction"]
            ceiling = source["fraction_steps"]
            direction = directions[selection] if ceiling else ZERO
            steps, succeeding = ceiling, None
            if name == "hourly_repair":
                opening = prior_end[name]["bounded_hourly"]
                limits = bands["bounded_hourly"]

                def trial(n):
                    return worst_day(power, direction, n, grid, opening, limits)

                steps = largest_passing(ceiling, lambda n: close_safe(trial(n)))
                if steps < ceiling:
                    next_trial = trial(steps + 1)
                    need(not close_safe(next_trial), "immediate successor is refuted")
                    succeeding = day_card(next_trial)
            relief = max(power["gross"][h] for h in event) - max(
                power["gross"][h] + Q(steps, grid) * direction[h] for h in event)
            need(name == "hourly_repair" or relief == Q(source["reduction_kW"]), "inherited event relief")
            choices = {"selected_direction": selection, "steps": steps, "event_reduction_kW": relief,
                       "bands": {}}
            if name == "hourly_repair":
                choices.update(ceiling=ceiling, first_rejected= succeeding)
            for tag, limits in bands.items():
                outcome = worst_day(power, direction, steps, grid, prior_end[name][tag], limits)
                prior_end[name][tag] = {b: c[0] for b, c in outcome.items()}
                choices["bands"][tag] = day_card(outcome)
                if name == "hourly_repair" and tag == "bounded_hourly":
                    need(close_safe(outcome), "hourly repair closing invariant")
            if name == plan["radius"]["policy"]:
                radius_history.append((day, {b: heat_difference(power[b], direction, Q(steps, grid)) for b in BOUNDARIES}))
            row["policies"][name] = choices
        if status == "analyzed":
            row["reference_reduction_kW"] = Q(previous["reference_reduction_kW"])
    need(len(rows) == 366 and sum("policies" in row for row in rows) == 95 and
         sum("reference_reduction_kW" in row for row in rows) == 73, "fixed source denominators")
    return {"study": plan["study"], "freeze_sha256": pin, "source_hour_tape_sha256": tape, "blend_grid": grid,
            "days": rows, "summary": aggregate(rows, bands), "radius": radius_enclosure(plan["radius"], radius_history)}


def claim(path, card):
    with path.open("xb") as f:
        f.write(encode(card))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    if args.action == "freeze":
        need(not MARKER.exists() and not OUT.exists(), "study already attempted")
        inputs(plan)
        claim(HERE / "freeze.json", freeze_record(plan))
        print(sha(HERE / "freeze.json"))
        return
    pin = args.freeze_sha256
    pinned(plan, pin)
    bound = inputs(plan)
    if args.action == "capture":
        MARKER.parent.mkdir(exist_ok=True)
        claim(MARKER, marker(pin))
        claim(OUT, solve(plan, pin, bound))
    else:
        need(MARKER.read_bytes() == encode(marker(pin)), "exclusive first attempt")
        need(OUT.read_bytes() == encode(solve(plan, pin, bound)), "byte-exact study")
    print(sha(OUT))


if __name__ == "__main__":
    main()
