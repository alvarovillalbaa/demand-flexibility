"""Correct the audit's comparison of integral and fractional encodings."""

import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.with_name("workplace-ev-prefix-loss-v1")
sys.path.insert(0, str(ORIGINAL))
import run_prefix as original
from audit_prefix import crossing_direct, independent_grouping, independent_selector, reference
from run_prefix import claim, digest, encode, load, require

METHOD = ("README.md", "protocol.json", "audit_exact.py", "tests/test_audit_exact.py")
FREEZE = HERE / "freeze.json"


def bind():
    recipe = load(HERE / "protocol.json")
    *inputs, original_freeze = original.bind()
    marker = original.admit(original_freeze, recipe["original_freeze_sha256"])
    observed = original.recorded(marker, recipe["original_study_sha256"])
    freeze = {
        **recipe, "first_audit_refusal_sha256": digest(ORIGINAL / "results/first-audit-refusal.json"),
        "files_sha256": {p: digest(HERE / p) for p in METHOD},
    }
    return inputs, observed, freeze


def normalized(record):
    result = deepcopy(record)
    for row in result["policies"].values():
        energy = row["energy_ws"]
        for k, value in energy.items():
            require(type(value) in (int, str), "exact audited energy representation")
            energy[k] = str(Fraction(value))
    return result


def confirm_result(observed, reconstructed):
    require(encode(normalized(observed)) == encode(normalized(reconstructed)),
            "independent exact aggregate prefix-loss result")


def audit(inputs, result, freeze, csv_path):
    plan, old, upstream, source, prior, uniform, notice, network, accepted, arrival, recovered = inputs
    groups = original.parent.parent.grouped_roster(csv_path, upstream, source, prior, notice, accepted)
    independent_grouping(csv_path, source, upstream, prior, groups)
    counts = Counter()

    def check(*args):
        row = crossing_direct(*args)
        counts["trace_ledgers"] += 1
        counts["initial_event_terminal_bounds"] += 4
        counts["positive_growth_roots"] += 2 * (row["first_growth_s"] is not None)
        return row

    expected = original.evaluate(plan, old, upstream, uniform, network, groups, arrival, recovered,
                                 freeze["original_freeze_sha256"], check, earlier_cap=reference,
                                 select=independent_selector)
    confirm_result(result, json.loads(encode(expected)))
    return {"status": "PASS", "independent_archival_rows": 3395, **counts,
            "original_study_sha256": freeze["original_study_sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "audit"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    inputs, observed, marker = bind()
    if args.action == "seal":
        claim(FREEZE, marker)
        print(digest(FREEZE))
        return
    require(args.csv is not None and digest(FREEZE) == args.freeze_sha256 and load(FREEZE) == marker,
            "externally pinned exact-energy audit correction")
    report = audit(inputs, observed, marker, args.csv)
    print(encode(report | {"audit_freeze_sha256": args.freeze_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
