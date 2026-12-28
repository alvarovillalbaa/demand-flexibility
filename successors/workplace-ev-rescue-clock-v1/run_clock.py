"""Certify the latest recovery cut along the executed charging history."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-deadline-rescue-v1")
sys.path.insert(0, str(PARENT))
import run_deadline as parent
from run_deadline import claim, digest, encode, groups_for, load, measure, replay_days, require

RECEIPT = OWNER / "docs/results/2026/11-28/workplace-ev-deadline-rescue-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("README.md", "protocol.json", "run_clock.py", "audit_clock.py")


def bind():
    plan = load(HERE / "protocol.json")
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "pinned deadline recovery receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / path) == pin for path, pin in receipt["files_sha256"].items()),
            "unchanged deadline rescue result")
    bound, old_freeze = parent.bind()
    saved = parent.recorded(parent.admit(old_freeze, receipt["freeze_sha256"]), receipt["study_sha256"])
    old_plan = bound[0]
    require(plan["policies"] == old_plan["policies"] and plan["restorations_s"] == old_plan["deadline_restoration_s"] and
            plan["extra_cap_fractions"] == old_plan["extra_feeder_cap"] and plan["source_csv_sha256"] == old_plan["source_csv_sha256"],
            "same source, policies, deadlines and feeder arms")
    method = {"study": plan["study"], "parent_study_sha256": receipt["study_sha256"],
              "files_sha256": {name: digest(HERE / name) for name in FILES}}
    return plan, bound[1], saved, method


def delivered(jobs, trace, cut):
    work = [Q(0) for j in jobs]
    for a, b, watts in trace:
        elapsed = max(0, min(b, cut) - a)
        for i, w in watts.items():
            work[i] += w * elapsed
    require(all(0 <= e <= j.energy_ws for j, e in zip(jobs, work, strict=True)), "valid executed energy prefix")
    return work


def expiry_at(jobs, trace):
    end = max(j.end for j in jobs)
    remaining = delivered(jobs, trace, end)
    return min(j.end for j, work in zip(jobs, remaining, strict=True) if j.energy_ws > work)


def cells(jobs, trace, start, extension):
    stop = max(j.end + extension for j in jobs)
    endpoints = {start, stop, *(t for a, b, _ in trace for t in (a, b)),
                 *(t for j in jobs for t in (j.start, j.end + extension))}
    history = iter(trace)
    held = next(history, None)
    for a, b in pairwise(sorted(t for t in endpoints if start <= t <= stop)):
        while held is not None and held[1] <= a:
            held = next(history, None)
        watts = held[2] if held is not None and held[0] <= a else {}
        mask = sum(1 << i for i, j in enumerate(jobs) if j.start <= a < j.end + extension)
        yield a, b, mask, watts


def last_cut(jobs, trace, start, extension, feeder, rate):
    expiry = expiry_at(jobs, trace)
    if expiry <= start:
        return None
    remaining = [j.energy_ws - w for j, w in zip(jobs, delivered(jobs, trace, start), strict=True)]
    cap = rate * len(jobs) if feeder is None else feeder
    spans = list(cells(jobs, trace, start, extension))
    latest = Q(expiry)
    for subset in range(1, 1 << len(jobs)):
        ids = [i for i in range(len(jobs)) if subset & (1 << i)]
        possible = [min(cap, rate * (subset & mask).bit_count()) for _, _, mask, _ in spans]
        slack = sum((b - a) * p for (a, b, _, _), p in zip(spans, possible, strict=True)) - sum(remaining[i] for i in ids)
        if slack < 0:
            return None
        for (a, b, _, watts), capacity in zip(spans, possible, strict=True):
            if a >= latest:
                break
            derivative = sum(watts.get(i, 0) for i in ids) - capacity
            require(derivative <= 0, "more recovery time weakly increases subset slack")
            end = min(b, latest)
            updated = slack + derivative * (end - a)
            if updated < 0:
                latest = a + Q(slack, -derivative)
                break
            slack = updated
    return latest, latest < expiry


def admits(result, second):
    return result is not None and (second < result[0] or second == result[0] and result[1])


def distribution(values):
    return {"min": min(values), "median": median(values), "max": max(values)} if values else None


def aggregate(values, start, checkpoints):
    finite = [(bound, visible) for bound, visible in values if bound is not None]
    late = [(bound, visible) for bound, visible in finite if not admits(bound, visible)]
    earliest = min((bound[0] for bound, _ in finite), default=None)
    common = {"latest_delay_s": earliest - start,
              "endpoint_inclusive": all(bound[1] for bound, _ in finite if bound[0] == earliest)} if len(finite) == len(values) and finite else None
    return {"recoverable_at_event_end": len(finite), "recoverable_at_visible_warning": len(finite) - len(late),
            "recoverable_by_delay_s": {str(d): sum(admits(bound, start + d) for bound, _ in finite) for d in checkpoints},
            "cohort_wide_latest_start": common,
            "open_expiry_cutoffs": sum(not bound[1] for bound, _ in finite),
            "latest_start_delay_s": distribution([bound[0] - start for bound, _ in finite]),
            "warning_lag_s_on_lost_days": distribution([visible - bound[0] for bound, visible in late]),
            "days_lost_waiting_for_warning": len(late)}


def analyze(plan, inputs, saved, groups, marker, solve=last_cut, crossings=measure, training=None, selector=None):
    old, _, upstream, *_ = inputs
    event, rate, horizon = upstream["event_seconds"], old["rate_W"], old["horizon_s"]
    start = event[1]
    caps, durations = plan["extra_cap_fractions"], plan["restorations_s"]
    grid = [(cap, delta) for cap in caps for delta in durations]
    panels = {p: {key: [] for key in grid} for p in plan["policies"]}
    observations = {p: Counter() for p in panels}
    for limits, traces in replay_days(inputs, groups, training, selector):
        for policy, replay in traces.items():
            observations[policy]["scored_days"] += 1
            if not replay["energy_shortfall_ws"]:
                continue
            jobs, trace = replay["job_order"], replay["trace"]
            roots = crossings(jobs, trace, event, rate, limits, horizon)
            if roots["initial_ws"]:
                continue
            require(roots["terminal_ws"] == replay["energy_shortfall_ws"] and roots["first_arrived_only_growth_s"] is not None,
                    "same originally feasible missed prefix")
            observations[policy]["originally_feasible_misses"] += 1
            warning = max(start, roots["first_arrived_only_growth_s"])
            for f, d in grid:
                allowed = None if f == "unlimited" else limits[2] * (1 + Q(f))
                panels[policy][f, d].append((solve(jobs, trace, start, d, allowed, rate), warning))
    report = {}
    for p in panels:
        require(observations[p] == {"scored_days": saved["scored_days"], "originally_feasible_misses": saved["policies"][p]["cohort_days"]},
                "same complete training and scored cohort")
        summary = report[p] = {f: {} for f in caps}
        for f, d in grid:
            result = aggregate(panels[p][f, d], start, plan["checkpoint_delays_s"])
            earlier = saved["policies"][p]["cuts"]
            for key, label in (("recoverable_at_event_end", "event_end"), ("recoverable_at_visible_warning", "event_end_or_first_visible_deficit")):
                expected = earlier[label]["by_extra_feeder_cap"][f]["recoverable_by_restoration_s"][str(d)]
                require(result[key] == expected, "clock result reproduces both inherited time cuts")
            summary[f][str(d)] = result
    return marker | {"observations": observations, "policies": report}


def admit(method, pin):
    require(digest(FREEZE) == pin and load(FREEZE) == method, "externally pinned recovery clock method")
    return {"study": method["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    path = OUT / "study.json"
    require(load(OUT / "first-attempt.json") == marker and digest(path) == pin, "externally pinned recovery clock result")
    return load(path)


def cli(actions=False):
    parser = argparse.ArgumentParser(description=__doc__)
    if actions:
        parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--csv", type=Path, required=not actions)
    parser.add_argument("--freeze-sha256", required=not actions)
    parser.add_argument("--study-sha256", required=not actions)
    return parser.parse_args()


if __name__ == "__main__":
    args = cli(actions=True)
    plan, inputs, saved, method = bind()
    if args.action == "seal":
        claim(FREEZE, method)
        print(digest(FREEZE))
        raise SystemExit(0)
    marker = admit(method, args.freeze_sha256)
    require(args.csv is not None and digest(args.csv) == plan["source_csv_sha256"], "pinned original publisher CSV")
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    result = analyze(plan, inputs, saved, groups_for(inputs, args.csv), marker)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, result)
    else:
        require(encode(result) == path.read_bytes(), "byte-identical recovery clock replay")
    print(digest(path))
