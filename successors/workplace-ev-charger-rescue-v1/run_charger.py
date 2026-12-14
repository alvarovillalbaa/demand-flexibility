"""Invert individual charger power after a fixed executed prefix."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-rescue-clock-v1.1")
sys.path.insert(0, str(PARENT))
import run_restored as upstream
from run_restored import claim, digest, encode, load, require
from run_clock import distribution, groups_for, measure, replay_days
from rescue import remaining_at

RECEIPT = OWNER / "docs/results/2026/11-28/workplace-ev-rescue-clock-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("README.md", "protocol.json", "run_charger.py", "audit_charger.py")


def bind():
    plan = load(HERE / "protocol.json")
    require(digest(RECEIPT) == plan["restored_clock_receipt_sha256"], "pinned restored-window receipt")
    receipt = load(RECEIPT)
    pins = receipt["files_sha256"]
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in pins.items()),
            "unchanged restored-window result and proof")
    protocol, inherited, inputs, deadline, _, frozen = upstream.bind()
    prefix = f"successors/{PARENT.name}/"
    pin = pins[prefix + "freeze.json"]
    marker = {"study": frozen["study"], "freeze_sha256": pin,
              "parent_study_sha256": protocol["parent_study_sha256"], "exclusive_first_capture": True}
    require(digest(upstream.FREEZE) == pin and load(upstream.FREEZE) == frozen and
            load(upstream.OUT / "first-attempt.json") == marker, "same first restored-window capture")
    prior = load(upstream.OUT / "study.json")
    require(plan["restorations_s"] == inherited["restorations_s"] and plan["extra_feeder_fractions"] == inherited["extra_cap_fractions"]
            and plan["fixed_delay_s"] in inherited["checkpoint_delays_s"] and
            plan["source_csv_sha256"] == inherited["source_csv_sha256"] and plan["charger_checkpoints_W"][0] == inputs[0]["rate_W"],
            "same source, interventions and baseline charger rate")
    method = {"study": plan["study"], "restored_clock_receipt_sha256": plan["restored_clock_receipt_sha256"],
              "files_sha256": {name: digest(HERE / name) for name in FILES}}
    return plan, inputs, prior, deadline, method


def rate_for_cut(need, durations, feeder):
    """First rate supplying the energy of one nonempty subset."""
    if need > feeder * sum(durations.values()):
        return None
    rate = work = Q(0)
    slope = sum(count * time for count, time in durations.items())
    for count, time in sorted(durations.items(), reverse=True):
        saturates = feeder / count
        upper = work + (saturates - rate) * slope
        if need <= upper:
            return rate + (need - work) / slope
        slope -= count * time
        rate, work = saturates, upper
    raise ValueError("feeder-saturating capacity did not reach a feasible subset")


def inverse_rate(jobs, feeder):
    if any(j.end <= j.start for j in jobs):
        return "window", None
    if not jobs:
        return "finite", Q(0)
    if feeder is None:
        return "finite", max(Q(j.energy_ws, j.end - j.start) for j in jobs)
    require(feeder > 0, "positive learned feeder limit")
    points = sorted({t for j in jobs for t in (j.start, j.end)})
    slots = [(b - a, sum(1 << i for i, j in enumerate(jobs) if j.start <= a < j.end)) for a, b in pairwise(points)]
    best = Q(0)
    for subset in range(1, 1 << len(jobs)):
        energy = sum(j.energy_ws for i, j in enumerate(jobs) if subset & (1 << i))
        spans = Counter()
        for duration, available in slots:
            count = (subset & available).bit_count()
            if count:
                spans[count] += duration
        rate = rate_for_cut(energy, spans, feeder)
        if rate is None:
            return "feeder", None
        best = max(best, rate)
    return "finite", best


def evaluate(plan, inputs, prior, deadline, groups, marker, solve=inverse_rate, crossings=measure,
             training=None, selector=None, residuals=remaining_at):
    old, _, original, *_ = inputs
    event, rate, horizon = original["event_seconds"], old["rate_W"], old["horizon_s"]
    restoration = plan["restorations_s"]
    arms = [(label, d, f) for label in plan["cuts"] for d in restoration for f in plan["extra_feeder_fractions"]]
    cohorts = {p: {arm: [] for arm in arms} for p in prior["policies"]}
    counts = {p: Counter() for p in cohorts}
    for limits, traces in replay_days(inputs, groups, training, selector):
        for p, replay in traces.items():
            counts[p]["scored_days"] += 1
            if replay["energy_shortfall_ws"] == 0:
                continue
            jobs, trace = replay["job_order"], replay["trace"]
            root = crossings(jobs, trace, event, rate, limits, horizon)
            if root["initial_ws"]:
                continue
            require(root["terminal_ws"] == replay["energy_shortfall_ws"] and root["first_arrived_only_growth_s"] is not None,
                    "same originally feasible incomplete replay")
            counts[p]["originally_feasible_misses"] += 1
            times = event[1], event[1] + plan["fixed_delay_s"], max(event[1], root["first_arrived_only_growth_s"])
            for label, t in zip(plan["cuts"], times, strict=True):
                remaining = residuals(jobs, trace, t)
                for d in restoration:
                    windows = upstream.extension(remaining, d)
                    for f in plan["extra_feeder_fractions"]:
                        cap = None if f == "unlimited" else limits[2] * (1 + Q(f))
                        cohorts[p][label, d, f].append(solve(windows, cap))

    report = {}
    for p, arms_by_policy in cohorts.items():
        require(counts[p] == prior["observations"][p] and counts[p]["scored_days"] == deadline["scored_days"],
                "same full replay and missed cohort")
        report[p] = {}
        for (label, d, f), values in arms_by_policy.items():
            blockers = Counter(s for s, _ in values)
            finite = [r for s, r in values if s == "finite"]
            levels = {str(r): sum(x <= r for x in finite) for r in plan["charger_checkpoints_W"]}
            before = prior["policies"][p][f][str(d)]
            expected = {"event_end": before["recoverable_at_event_end"],
                        "fixed_15_minute_delay": before["recoverable_by_delay_s"][str(plan["fixed_delay_s"])],
                        "visible_warning": before["recoverable_at_visible_warning"]}[label]
            require(levels[str(rate)] == expected, "restored clock parity at the original 6.6 kW charger rate")
            card = {"recovered_by_charger_W": levels, "blocked_by_closed_window": blockers["window"],
                    "blocked_by_feeder": blockers["feeder"], "finite_minimum_rate_W": distribution(finite),
                    "whole_cohort_rate_W": max(finite) if finite and len(finite) == len(values) else None}
            report[p].setdefault(label, {}).setdefault(str(d), {})[f] = card
    return marker | {"observations": counts, "policies": report}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan, inputs, prior, deadline, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh charger-rate experiment")
        claim(FREEZE, method)
        print(digest(FREEZE))
        return
    pin = args.freeze_sha256
    require(digest(FREEZE) == pin and load(FREEZE) == method, "pinned charger-rate method")
    require(args.csv is not None and digest(args.csv) == plan["source_csv_sha256"], "pinned publisher CSV")
    marker = {"study": method["study"], "freeze_sha256": pin}
    first, result = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
    else:
        require(load(first) == marker and digest(result) == args.study_sha256, "pinned first charger-rate outcome")
    groups = groups_for(inputs, args.csv)
    if args.action == "audit":
        from audit_charger import audit
        report = audit(plan, inputs, prior, deadline, groups, marker, args.csv, load(result))
        sys.stdout.buffer.write(encode(report | marker | {"study_sha256": args.study_sha256}))
    else:
        capture = evaluate(plan, inputs, prior, deadline, groups, marker)
        if args.action == "capture":
            claim(result, capture)
        else:
            require(result.read_bytes() == encode(capture), "byte-identical charger-rate replay")
        print(digest(result))


if __name__ == "__main__":
    main()
