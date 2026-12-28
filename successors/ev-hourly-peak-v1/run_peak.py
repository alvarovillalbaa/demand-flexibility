"""Seal and replay the outstanding daily peak comparisons."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

from peak import resolve

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-hourly-retention-v1")
RECEIPT = OWNER / "docs/results/2026/11-27/ev-hourly-retention-verification.json"
METHOD = ("README.md", "protocol.json", "peak.py", "run_peak.py", "audit_peak.py", "tests/test_peak.py")
MARKER = HERE / "results/first-attempt.json"
OUT = HERE / "results/study.json"

sys.path.insert(0, str(PARENT))
import run_hourly as hourly
from run_hourly import claim, encode, load, need, sha
sys.path.pop(0)


def inherited(plan):
    need(sha(RECEIPT) == plan["hourly_receipt_sha256"], "hourly receipt pin")
    receipt = load(RECEIPT)
    need(receipt["status"] == "PASS", "accepted hourly lineage")
    for path, digest in receipt["files_sha256"].items():
        need(sha(OWNER / path) == digest, f"hourly owner artifact {path}")
    source = load(PARENT / "protocol.json")
    pin = receipt["files_sha256"][f"successors/{PARENT.name}/freeze.json"]
    hourly.pinned(source, pin)
    need(hourly.MARKER.read_bytes() == encode(hourly.marker(pin)), "parent exclusive capture")
    return source, pin, load(hourly.OUT)


def build_panels(plan, lineage, decoder=None):
    source, pin, previous = lineage
    data, _, tape, fixed, grid, _ = hourly.inputs(source, decoder)
    need(tape == previous["source_hour_tape_sha256"] and previous["freeze_sha256"] == pin, "same hourly tape")
    limits = tuple(map(Q, source["bands"][plan["band"]]))
    need(0 < limits[0] <= limits[1] < 1, "bounded inherited hourly retention")
    policy = plan["policy"]
    boundaries = plan["boundaries"]
    starts = {row["first_day"]: row["opening_upper_kW2"] for row in fixed["runs"]}
    base = None
    panels, days, pending = [], [], []
    for (date, status, powers, options, _), row in zip(data, previous["days"], strict=True):
        need((date, status) == (row["day"], row["status"]), "same calendar")
        if powers is None:
            base = None
            continue
        if base is None:
            openings = starts[date]
            base = {b: [] for b in boundaries}
            alternative = {b: [] for b in boundaries}
            start = date
        card = row["policies"][policy]
        steps = card["steps"]
        direction = options[card["selected_direction"]] if steps else (Q(0),) * 24
        fraction = Q(steps, grid)
        day_start = len(base[boundaries[0]])
        days.append(date)
        for b in boundaries:
            base[b].extend(x*x for x in powers[b])
            alternative[b].extend((x + fraction*y)**2 for x, y in zip(powers[b], direction, strict=True))
        proof = card["bands"][plan["band"]]
        need(all(Q(proof[b]["closing_delta_kW2"]) <= 0 for b in boundaries), "only closing-certified parent repair")
        if all(proof[b]["all_hourly_differences_nonpositive"] for b in boundaries):
            continue
        pending.append(date)
        for b in boundaries:
            panels.append((date, b, start, day_start, tuple(base[b]), tuple(alternative[b]), (Q(0), Q(openings[b]))))
    need(len(days) == 95 and pending == plan["pending_dates"] and len(panels) == 4, "same open peak cohort")
    return tape, limits, panels, [day for day in days if day not in pending]


def manifest(plan):
    return {"study": plan["study"], "before_first_daily_peak": True,
            "files_sha256": {name: sha(HERE / name) for name in METHOD}}


def pinned(plan, pin):
    freeze = HERE / "freeze.json"
    need(sha(freeze) == pin and load(freeze) == manifest(plan), "frozen daily peak method")


def marker(pin):
    return {"freeze_sha256": pin, "exclusive_first_capture": True}


def solve(plan, pin, source):
    tape, limits, panels, certified = source
    rows = {}
    for date, boundary, start, day_start, base, alternative, openings in panels:
        rows.setdefault(date, {})[boundary] = resolve(
            base, alternative, day_start, openings, limits, plan["opening_bisections"]
        ) | {"run_start": start, "day_start_hour": day_start}
    return {"study": plan["study"], "freeze_sha256": pin, "tape_sha256": tape, "retention": limits,
            "inherited_certified_days": certified, "peaks": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    if args.action == "freeze":
        need(not MARKER.exists() and not OUT.exists(), "version already attempted")
        inherited(plan)
        claim(HERE / "freeze.json", manifest(plan))
        print(sha(HERE / "freeze.json"))
        return
    pin = args.freeze_sha256
    pinned(plan, pin)
    source = build_panels(plan, inherited(plan))
    if args.action == "capture":
        MARKER.parent.mkdir(exist_ok=True)
        claim(MARKER, marker(pin))
        claim(OUT, solve(plan, pin, source))
    else:
        need(MARKER.read_bytes() == encode(marker(pin)), "exclusive peak capture")
        need(OUT.read_bytes() == encode(solve(plan, pin, source)), "byte-exact peak study")
    print(sha(OUT))


if __name__ == "__main__":
    main()
