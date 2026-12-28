"""Compare asymmetric shared caps without retaining site-level source records."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import importlib.util
import json
from math import ceil
from pathlib import Path
import sys

from frontier import flow, frontier, least, model, zero_constraints


HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-feeder-v1")
RECEIPT = OWNER / "docs/results/2026/11-25/workplace-ev-feeder-verification.json"
FILES = ("README.md", "protocol.json", "frontier.py", "run.py", "tests/test_frontier.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(data):
    return (json.dumps(data, default=str, sort_keys=True, separators=(",", ":")) + "\n").encode()


def bind(plan):
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "pinned feeder receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS", "accepted uniform feeder study")
    for name, value in receipt["sha256"].items():
        require(digest(OWNER / name) == value, f"unchanged feeder evidence {name}")
    for name, value in load(PARENT / "freeze.json")["files_sha256"].items():
        require(digest(PARENT / name) == value, f"unchanged feeder code {name}")
    spec = importlib.util.spec_from_file_location("uniform_feeder", PARENT / "run.py")
    parent = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(PARENT))
    try:
        spec.loader.exec_module(parent)
    finally:
        sys.path.pop(0)
    return parent, load(PARENT / "protocol.json"), load(PARENT / "results/study.json")


def axis_check(day, phases, caps, axis, expected, counts):
    rated = list(caps)
    rated[axis] = day.high if expected is None else expected
    require(flow(day, phases, rated) == (expected is not None), "independent axis boundary flow")
    counts["exact_axis_flow_checks"] += 1
    if expected is not None and expected > 0:
        rated[axis] = expected - min(1, expected)
        require(not flow(day, phases, rated), "strict cut below the exact cap")
        counts["strict_cut_checks"] += 1


def zero_geometry(day, phases, subsets, reference, counts):
    cuts = zero_constraints(subsets)
    points = frontier(cuts, day.high)
    left = least(subsets, 0, (None, 0, day.high))
    if points is None:
        require(left is None and not flow(day, phases, (day.high, 0, day.high)),
                "intrinsically positive event requirement")
        counts["intrinsic_infeasibility_checks"] += 1
        return None
    require(left == points[0][0] and least(subsets, 2, (day.high, 0, None)) == points[-1][1],
            "exact independent frontier ends")
    if left:
        require(not flow(day, phases, (left - min(1, left), 0, day.high)),
                "strict cut just outside the zero-event domain")
        counts["strict_cut_checks"] += 1
    for a, b in points:
        axis_check(day, phases, (a, 0, None), 2, b, counts)
    counts["zero_frontier_vertices"] += len(points)
    counts["zero_frontier_linear_segments"] += len(points) - 1
    symmetric = max((Q(d, a + b) for (a, b), d in cuts.items()), default=Q(0))
    require(ceil(symmetric) == day.least(lambda v: (0, v), day.high),
            "exact symmetric inverse rounds to inherited whole-watt procedure")
    half = [least(subsets, 0, (None, 0, reference)), least(subsets, 2, (reference, 0, None))]
    axis_check(day, phases, (None, 0, reference), 0, half[0], counts)
    axis_check(day, phases, (reference, 0, None), 2, half[1], counts)
    return symmetric, half


def examine(selected, parent, plan, prior, notice, network, rate):
    event = plan["event_seconds"]
    case_caps, counters = {}, Counter()
    references, symmetric_inverses = [], []
    feasible_sides = Counter()
    for jobs in selected:
        day = parent.Day(jobs, event, rate, network, plan["audit_max_jobs"])
        require(day.subsets is not None, "whole job-subset basis for every sampled day")
        phases, subsets = model(day, event)
        counters.update({"site_day_roles": 1, "session_subsets": len(subsets)})
        reference = day.least(lambda v: (v, v), day.high)
        require(reference is not None, "whole-day individual rates can serve all admitted obligations")
        references.append(reference)
        extra = ceil(reference * Q(plan["outside_headroom"]))
        comparisons = {"symmetric_reference": (reference, reference), "before_only": (extra, reference),
                       "after_only": (reference, extra), "both_sides": (extra, extra)}
        for name, (a, b) in comparisons.items():
            caps = a, None, b
            exact = least(subsets, 1, caps)
            require(exact is not None and exact <= reference, "known uniform cap serves every enrolled session")
            axis_check(day, phases, caps, 1, exact, counters)
            case_caps.setdefault(name, []).append(exact)
        zero = zero_geometry(day, phases, subsets, reference, counters)
        if zero is not None:
            symmetric, (pre, post) = zero
            symmetric_inverses.append(ceil(symmetric))
            feasible_sides["before_only_can_ever_reach_zero"] += pre is not None
            feasible_sides["after_only_can_ever_reach_zero"] += post is not None
            feasible_sides["requires_both_sides_above_reference"] += pre is None and post is None

    old = prior["by_rate"][str(rate)]
    quantile = notice.quantile

    def summarise(values):
        return parent.describe(values, quantile)

    require(summarise(references) == old["minimum_caps"]["reference_W"], "same uniform reference distribution")
    require(summarise(symmetric_inverses) == old["zero_event"]["outside_cap_needed"]
            and len(selected) - len(symmetric_inverses) == old["zero_event"]["impossible_even_without_outside_competition"],
            "same zero-event feasibility and uniform inverse distribution")
    for new, ancestor in (("symmetric_reference", "reference_outside_event_W"),
                          ("both_sides", "headroom_outside_event_W")):
        require(summarise(list(map(ceil, case_caps[new]))) == old["minimum_caps"][ancestor],
                "same prior symmetric minima when rounded up")
    pre, post = case_caps["before_only"], case_caps["after_only"]
    symmetric = case_caps["symmetric_reference"]
    both = case_caps["both_sides"]
    require(all(v <= min(a, b) <= max(a, b) <= c for a, b, v, c in zip(pre, post, both, symmetric, strict=True)),
            "monotone event requirement under greater outside caps")
    return {"event_caps": {name: summarise(x) for name, x in case_caps.items()},
            "paired_one_side": {"before_lower": sum(a < b for a, b in zip(pre, post, strict=True)),
                                "after_lower": sum(a > b for a, b in zip(pre, post, strict=True)),
                                "tied": sum(a == b for a, b in zip(pre, post, strict=True)),
                                "before_only_zero": sum(a == 0 < b for a, b in zip(pre, post, strict=True)),
                                "after_only_zero": sum(b == 0 < a for a, b in zip(pre, post, strict=True)),
                                "joint_only_zero_at_25_percent": sum(
                                    d == 0 and min(a, b) > 0 for a, b, d in zip(pre, post, both, strict=True))},
            "zero_geometry": {"intrinsically_feasible": len(symmetric_inverses),
                              **feasible_sides}, "checks": dict(counters)}


def calculate(study_plan, parent, inherited, previous, pin, csv, tsv):
    notice, network, source, accepted = parent.upstream(inherited)
    selected, counts = parent.windows(inherited, notice, source, accepted, csv, tsv)
    require(len(selected) == previous["cohort"]["days"] == 414
            and sum(map(len, selected)) == previous["cohort"]["all_admitted_sessions_on_these_days"] == 1021
            and counts == previous["cohort"]["source_dispositions"], "same archived obligations and dispositions")
    results = {str(rate): examine(selected, parent, inherited, previous, notice, network, rate)
               for rate in inherited["rates_W"]}
    return {"status": "PASS", "version": study_plan["version"], "freeze_sha256": pin,
            "cohort": previous["cohort"], "by_rate": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--tsv", type=Path)
    args = cli.parse_args()
    plan = load(HERE / "protocol.json")
    parent = bind(plan)
    path = HERE / "freeze.json"
    payload = {"version": plan["version"], "before_first_asymmetric_cap_solve": True,
               "files_sha256": {name: digest(HERE / name) for name in FILES}}
    if args.action == "freeze":
        with path.open("xb") as stream:
            stream.write(encode(payload))
        print(digest(path))
        return
    pin = args.freeze_sha256
    require(pin == digest(path) and load(path) == payload, "external pin and unchanged asymmetric study")
    require(args.csv is not None and args.tsv is not None, "pinned CSV and TSV inputs")
    out = HERE / "results"
    if args.action == "capture":
        out.mkdir()

    def retain(name, value):
        target, body = out / name, encode(value)
        if args.action == "capture":
            with target.open("xb") as stream:
                stream.write(body)
        else:
            require(target.read_bytes() == body, f"exact replay of {name}")

    retain("first-attempt.json", {"exclusive": True, "freeze_sha256": pin})
    value = calculate(plan, *parent, pin, args.csv, args.tsv)
    retain("study.json", value)
    print(json.dumps({"status": "PASS", "study_sha256": digest(out / "study.json")}))


if __name__ == "__main__":
    main()
