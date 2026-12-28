"""Solve two directions of the feeder-power and deadline tradeoff."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
from pathlib import Path
from statistics import median
import sys

from deadlines import inverse_time

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-rescue-cap-v1")
sys.path.insert(0, str(PARENT))
import run_rescue as rescue
from run_rescue import claim, digest, encode, groups_for, load, measure, replay_days, require, summarize
from rescue import inverse, remaining_at

RECEIPT = OWNER / "docs/results/2026/11-27/workplace-ev-rescue-cap-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
METHOD = ("README.md", "protocol.json", "deadlines.py", "run_deadline.py", "audit_deadline.py", "tests/test_deadlines.py")


def bind():
    plan = load(HERE / "protocol.json")
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "pinned rescue-cap receipt")
    evidence = load(RECEIPT)
    require(evidence["status"] == "PASS" and all(digest(OWNER / file) == pin
            for file, pin in evidence["files_sha256"].items()), "unchanged accepted rescue-cap evidence")
    prior_plan, inputs, prefix, prior_freeze = rescue.bind()
    marker = rescue.admit(prior_freeze, evidence["freeze_sha256"])
    prior_result = str(PARENT.relative_to(OWNER) / "results/study.json")
    prior = rescue.recorded(marker, evidence["files_sha256"][prior_result])
    require(plan["policies"] == prior_plan["policies"] and plan["cuts"] == prior_plan["rescue_starts"]
            and plan["source_csv_sha256"] == prior_plan["source_csv_sha256"]
            and plan["extra_feeder_cap"] == prior_plan["additional_cap_fractions"] + ["unlimited"]
            and plan["deadline_restoration_s"] == [0, 300, 600, inputs[0]["deadline_advance_s"]],
            "fixed recovery roster with only the prior deadline advance restored")
    freeze = {"study": plan["study"], "parent_receipt_sha256": plan["parent_receipt_sha256"],
              "source_csv_sha256": plan["source_csv_sha256"], "files_sha256": {p: digest(HERE / p) for p in METHOD}}
    return (plan, inputs, prefix, prior), freeze


def time_summary(values, choices):
    feasible = [d for d in values if d is not None]
    positive = [d for d in feasible if d > 0]
    return {"recoverable_by_restoration_s": {str(t): sum(d <= t for d in feasible) for t in choices},
            "infeasible_at_recorded_departure": len(values) - len(feasible),
            "positive_restoration_s": {"count": len(positive), "min": min(positive),
                                       "max": max(positive), "median": median(positive)} if positive else None}


def analyze(bound, groups, marker, time_solver=inverse_time, feeder_solver=inverse, crossings=measure,
            historical_cap=None, selector=None, residuals=remaining_at):
    plan, inputs, prefix, prior = bound
    old, _, upstream, *_ = inputs
    event, rate, horizon = upstream["event_seconds"], old["rate_W"], old["horizon_s"]
    times = plan["deadline_restoration_s"]
    cap_choices = plan["extra_feeder_cap"]
    observed = {name: Counter() for name in plan["policies"]}
    pools = {name: {cut: [] for cut in plan["cuts"]} for name in observed}
    for caps, traces in replay_days(inputs, groups, historical_cap, selector):
        require(list(traces) == plan["policies"], "same fixed policy roles")
        for name, policy in traces.items():
            counts = observed[name]
            counts["days"] += 1
            if not policy["energy_shortfall_ws"]:
                counts["complete"] += 1
                counts["zero_event_complete"] += policy["event_peak_W"] == 0
                continue
            jobs, trace = policy["job_order"], policy["trace"]
            loss = crossings(jobs, trace, event, rate, caps, horizon)
            if loss["initial_ws"]:
                counts["initially_infeasible"] += 1
                continue
            counts["avoidable_incomplete"] += 1
            require(loss["terminal_ws"] == policy["energy_shortfall_ws"] and loss["first_arrived_only_growth_s"] is not None,
                    "same originally feasible missed charging traces")
            inherited = caps[2]
            feeder_caps = [inherited * (1 + Q(k)) if k != "unlimited" else None for k in cap_choices]
            by_cut = []
            for label, cut in zip(plan["cuts"], (event[1], max(event[1], loss["first_arrived_only_growth_s"])), strict=True):
                pending = residuals(jobs, trace, cut)
                require(all(j.start < j.end for j in pending), "unfinished sessions retain their original shortened window")
                length = [time_solver(pending, limit, rate, times[-1]) for limit in feeder_caps]
                powers = [feeder_solver([j._replace(end=j.end + delta) for j in jobs], trace, cut, inherited, rate)
                          for delta in times]
                require(all(not expired for _, expired in powers), "no expired obligation reopened by restoring time")
                for restore, (extra, _) in zip(times, powers, strict=True):
                    for cap, answer in zip(feeder_caps, length, strict=True):
                        require((answer is not None and answer <= restore) == (
                            extra is not None and (cap is None or inherited + extra <= cap)), "time and power inversions agree at all registered corners")
                pools[name][label].append((length, powers, inherited))
                by_cut.append(length)
            for a, b in zip(*by_cut, strict=True):
                require(b is None or a is not None and a <= b, "a later prefix cannot improve the minimum restoration")
    results = {}
    for name, counts in observed.items():
        require(counts["days"] == prefix["scored_days"] == prior["scored_days"]
                and all(counts[k] == v for k, v in prefix["policies"][name]["counts"].items() if k in counts)
                and counts["avoidable_incomplete"] == prior["policies"][name]["cohort_days"], "original scored and missed cohorts")
        cards = {}
        for cut, values in pools[name].items():
            grid = {str(delta): summarize([(row[1][i][0], row[2], row[1][i][1]) for row in values], cap_choices[:-1])
                    for i, delta in enumerate(times)}
            require(encode(grid["0"]) == encode(prior["policies"][name]["cuts"][cut]), "original minimum feeder results at unchanged deadlines")
            continuous = {cap: time_summary([row[0][j] for row in values], times) for j, cap in enumerate(cap_choices)}
            cards[cut] = {"cohort_days": len(values), "by_deadline_restoration_s": grid, "by_extra_feeder_cap": continuous}
        results[name] = {"cohort_days": counts["avoidable_incomplete"], "cuts": cards}
    return marker | {"scored_days": prior["scored_days"], "policies": results}


def admit(freeze, pin):
    require(digest(FREEZE) == pin and load(FREEZE) == freeze, "externally pinned unchanged deadline recovery method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    target = OUT / "study.json"
    require(load(OUT / "first-attempt.json") == marker and digest(target) == pin, "externally pinned first deadline recovery result")
    return load(target)


def cli(actions=False):
    parser = argparse.ArgumentParser(description=__doc__)
    if actions:
        parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--csv", type=Path, required=not actions)
    parser.add_argument("--freeze-sha256", required=not actions)
    parser.add_argument("--study-sha256", required=not actions)
    return parser.parse_args()


def main():
    args = cli(actions=True)
    bound, freeze = bind()
    if args.action == "seal":
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    marker = admit(freeze, args.freeze_sha256)
    require(args.csv is not None and digest(args.csv) == freeze["source_csv_sha256"], "pinned original publisher CSV")
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    report = analyze(bound, groups_for(bound[1], args.csv), marker)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, report)
    else:
        require(path.read_bytes() == encode(report), "byte-identical deadline recovery replay")
    print(digest(path))


if __name__ == "__main__":
    main()
