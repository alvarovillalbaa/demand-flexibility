"""Seal and replay the refinement of the single pending daily peak hour."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

from peak_floor import bound

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name("ev-hourly-peak-v1")
MARKER = HERE / "results/first-attempt.json"
OUT = HERE / "results/study.json"
METHOD = ("README.md", "protocol.json", "peak_floor.py", "run_floor.py", "audit_floor.py", "tests/test_floor.py")

sys.path.insert(0, str(PARENT))
import run_peak as parent
from audit_peak import all_prefix_hulls, meter_calendar
from run_peak import claim, encode, load, need, sha
sys.path.pop(0)


def predecessor(plan):
    pin = plan["predecessor_freeze_sha256"]
    protocol = load(PARENT / "protocol.json")
    parent.pinned(protocol, pin)
    need(parent.MARKER.read_bytes() == encode(parent.marker(pin)), "predecessor exclusive first attempt")
    need(sha(parent.OUT) == plan["predecessor_study_sha256"], "predecessor study pin")
    return protocol, pin, load(parent.OUT)


def inputs(plan, bound_prior, decoder=None):
    protocol, pin, old = bound_prior
    tape, rates, panels, _ = parent.build_panels(protocol, parent.inherited(protocol), decoder)
    need(old["freeze_sha256"] == pin and old["tape_sha256"] == tape, "inherited fixed comparator study")
    target = plan["target"]
    x = old["peaks"][target["day"]][target["boundary"]]
    need(x["status"] == "unresolved", "same outstanding comparison")
    date, b, start, day_start, base, alt, opening = next(
        row for row in panels if row[:2] == (target["day"], target["boundary"]))
    i = day_start + target["hour_from_day_start"]
    others = []
    pending = set()
    for row in x["cells"]:
        for pair in row["comparators"]:
            hour = pair["alternative_hour"]
            if Q(pair["pair_upper_kW2"]) > 0:
                pending.add(hour)
            if hour != i:
                others.append(Q(pair["pair_upper_kW2"]))
    need(pending == {i} and len(others) == 24 * len(x["cells"]), "exactly one outstanding alternative hour")
    return tape, rates, start, i, base, alt, opening, max(others), Q(x["worst_peak_gap_kW2"][0])


def freeze_record(plan):
    return {"study": plan["study"], "before_first_joint_floor": True,
            "files_sha256": {f: sha(HERE / f) for f in METHOD}}


def pinned(plan, pin):
    freeze = HERE / "freeze.json"
    need(sha(freeze) == pin and load(freeze) == freeze_record(plan), "frozen peak floor method")


def marker(pin):
    return {"freeze_sha256": pin, "exclusive_first_capture": True}


def solve(plan, pin, source):
    tape, rates, start, target, base, alt, opening, other, lower = source
    polygon = all_prefix_hulls(base[:target], alt[:target], opening, rates)[-1]
    cells = bound(polygon, rates, base, target)
    local = max(c["upper_kW2"] for c in cells)
    ceiling = max(other, local)
    need(lower <= ceiling, "attainable lower bound fits below continuous ceiling")
    return {"study": plan["study"], "freeze_sha256": pin, "tape_sha256": tape, "status":
            "certified_nonincrease" if ceiling <= 0 else "unresolved", "run_start": start,
            "hour_since_run_start": target, "polygon_A_B_kW2": polygon, "floor_cells": cells,
            "target_hour_upper_kW2": local, "inherited_other_hour_upper_kW2": other,
            "worst_peak_gap_kW2": [lower, ceiling]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    old = predecessor(plan)
    if args.action == "freeze":
        need(not MARKER.exists() and not OUT.exists(), "version already attempted")
        claim(HERE / "freeze.json", freeze_record(plan))
        print(sha(HERE / "freeze.json"))
        return
    pin = args.freeze_sha256
    pinned(plan, pin)
    source = inputs(plan, old)
    if args.action == "capture":
        MARKER.parent.mkdir(exist_ok=True)
        claim(MARKER, marker(pin))
        claim(OUT, solve(plan, pin, source))
    else:
        need(MARKER.read_bytes() == encode(marker(pin)), "exclusive floor capture")
        need(OUT.read_bytes() == encode(solve(plan, pin, source)), "byte-exact joint floor")
    print(sha(OUT))


if __name__ == "__main__":
    main()
