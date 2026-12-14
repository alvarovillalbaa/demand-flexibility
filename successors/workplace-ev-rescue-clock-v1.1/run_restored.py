"""Test sensitivity of the recovery clock to the restored-window rule."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("workplace-ev-rescue-clock-v1")))
import run_clock as parent
from run_clock import claim, digest, encode, load, require
from audit_clock import certify, crossing_direct, independent_grouping, independent_selector, reference

FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("README.md", "protocol.json", "run_restored.py")


def bind():
    protocol = load(HERE / "protocol.json")
    plan, inputs, previous, freeze = parent.bind()
    marker = parent.admit(freeze, protocol["parent_freeze_sha256"])
    baseline = parent.recorded(marker, protocol["parent_study_sha256"])
    method = {"study": protocol["study"], "files_sha256": {name: digest(HERE / name) for name in FILES}}
    return protocol, plan, inputs, previous, baseline, method


def extension(jobs, added):
    return [j._replace(end=j.end + added) for j in jobs]


def compute(plan, inputs, previous, baseline, groups, marker, counters=None):
    checked = counters is not None
    network = inputs[7]

    def solve(jobs, trace, start, delta, cap, rate):
        transformed = extension(jobs, delta)
        original = parent.last_cut(jobs, trace, start, delta, cap, rate)
        if checked:
            new = certify(transformed, trace, start, 0, cap, rate, network, counters)
        else:
            new = parent.last_cut(transformed, trace, start, 0, cap, rate)
        if original is not None:
            require(parent.admits(new, original[0]) if original[1] else new is not None and new[0] >= original[0],
                    "assumed additional availability preserves earlier recovery")
        return new

    delivery = parent.analyze(plan, inputs, previous, groups, marker, solve=solve,
                              crossings=crossing_direct if checked else parent.measure,
                              training=reference if checked else None, selector=independent_selector if checked else None)
    deltas = {}
    for policy, arms in delivery["policies"].items():
        deltas[policy] = {}
        for c, rows in arms.items():
            deltas[policy][c] = {}
            for restore, case in rows.items():
                previous_arm = baseline["policies"][policy][c][restore]
                a, b = previous_arm["cohort_wide_latest_start"], case["cohort_wide_latest_start"]
                require((a is None) == (b is None), "same cohort coverage at the original event end")
                extra = Q(b["latest_delay_s"]) - Q(a["latest_delay_s"]) if b else None
                deltas[policy][c][restore] = extra
    return delivery | {"extra_cohort_wide_delay_s": deltas}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    args = parser.parse_args()
    protocol, plan, inputs, old, baseline, method = bind()
    if args.action == "seal":
        claim(FREEZE, method)
        print(digest(FREEZE))
        raise SystemExit(0)
    require(digest(FREEZE) == args.freeze_sha256 and load(FREEZE) == method, "externally pinned restored-window method")
    require(args.csv is not None and digest(args.csv) == plan["source_csv_sha256"], "pinned publisher CSV")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256,
              "parent_study_sha256": protocol["parent_study_sha256"], "exclusive_first_capture": True}
    expected = OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        require(load(OUT / "first-attempt.json") == marker and digest(expected) == args.study_sha256, "externally pinned restored-window capture")
    groups = parent.groups_for(inputs, args.csv)
    counters = Counter() if args.action == "audit" else None
    if counters is not None:
        _, _, upstream, source, source_prior, *_ = inputs
        independent_grouping(args.csv, source, upstream, source_prior, groups)
    result = compute(plan, inputs, old, baseline, groups, marker, counters)
    if args.action == "capture":
        claim(expected, result)
    else:
        require(expected.read_bytes() == encode(result), "byte-identical restored-window result")
    if counters is not None:
        require(counters["resource_clocks_checked"] == 272, "full extended-expiry resource grid")
        print(encode({"status": "PASS", "study_sha256": args.study_sha256, "freeze_sha256": args.freeze_sha256,
                      "archival_rows_independently_checked": 3395, **counters}).decode(), end="")
    else:
        print(digest(expected))
