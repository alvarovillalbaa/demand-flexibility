"""Capture and replay the chronological workplace charging comparison."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name("workplace-ev-deadline-reserve-v1")
sys.path.insert(0, str(PARENT))
import run_reserve as parent
from run_reserve import OWNER, claim, digest, encode, load, require
from online import execute, required_peak

RECEIPT = OWNER / "docs/results/2026/11-27/workplace-ev-deadline-reserve-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
METHOD = ("README.md", "protocol.json", "online.py", "run_online.py", "audit_online.py", "tests/test_online.py")


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["parent_receipt_sha256"]
    require(digest(RECEIPT) == pin, "pinned deadline-reserve verification")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in receipt["files_sha256"].items()),
            "accepted deadline-reserve evidence")
    earlier, upstream, source, _, uniform, notice, network, accepted, parent_freeze = parent.bind()
    marker = parent.admit(parent_freeze, receipt["freeze_sha256"])
    relative = str((PARENT / "results/study.json").relative_to(OWNER))
    prior = parent.recorded(marker, receipt["files_sha256"][relative])
    require(prior["study"] == earlier["study"] == receipt["study"], "same earlier measured cohort")
    freeze = {"study": plan["study"], "before_first_arrival_dispatch": True, "parent_receipt_sha256": pin,
              "original_csv_sha256": source["original_csv"]["sha256"], "files_sha256": {name: digest(HERE / name) for name in METHOD}}
    return plan, upstream, source, prior, uniform, notice, network, accepted, freeze


def admit(freeze, pin):
    require(pin == digest(FREEZE) and load(FREEZE) == freeze, "externally pinned arrival-dispatch method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    require(load(OUT / "first-attempt.json") == marker, "original arrival-dispatch attempt")
    path = OUT / "study.json"
    require(digest(path) == pin, "externally pinned arrival-dispatch outcome")
    return load(path)


def grouped_roster(path, upstream, source, prior, notice, accepted):
    raw = notice.read_original(path, source["original_csv"])
    event, screen = upstream["event_seconds"], min(upstream["rates_W"])
    overlap, counts = notice.cohort(raw, screen, event)
    all_days, _ = notice.cohort(raw, screen, (0, 86400))
    groups = defaultdict(list)
    for site, day in sorted(overlap):
        groups[site].append((day, all_days[site, day]))
    require(counts == accepted["cohort_counts"] == prior["cohort"]["source_dispositions"]
            and len(overlap) == 414 and sum(len(rows) for days in groups.values() for _, rows in days) == 1021,
            "same screened archival cohort")
    return groups


def local_caps(value, factor):
    extra = ceil(value * Q(factor))
    return {"symmetric_reference": (value, value, value), "before_only": (extra, value, value),
            "after_only": (value, value, extra), "both_sides": (extra, value, extra)}


def evaluate(plan, upstream, uniform, notice, network, groups, pin, verify=None, reference_override=None):
    event, limit = upstream["event_seconds"], upstream["audit_max_jobs"]
    outcomes = {}
    for rate in upstream["rates_W"]:
        cases, refs = {}, []
        for site, days in groups.items():
            history = None
            for date, original in days:
                if history is not None:
                    refs.append(history)
                    caps_by_arm = local_caps(history, upstream["outside_headroom"])
                    require(list(caps_by_arm) == plan["headroom_placements"], "registered cap placements")
                    for advance in plan["deadline_advances_s"]:
                        jobs = [j._replace(end=j.end - advance) for j in original]
                        approaches = cases.setdefault(str(advance), {})
                        for arm, caps in caps_by_arm.items():
                            needed = required_peak(jobs, event, rate, caps, uniform, network, limit)
                            stats, peaks, deficit = approaches.setdefault(arm, (Counter(), defaultdict(list), Counter()))
                            stats["evaluated_days"] += 1
                            stats["oracle_complete"] += needed is not None
                            stats["oracle_zero_event_and_complete"] += needed == 0
                            stats["intrinsic_rate_failure"] += any(j.energy_ws > (j.end - j.start) * rate for j in jobs)
                            for policy in plan["policies"]:
                                result = execute(jobs, event, rate, caps, policy, uniform, network, limit)
                                if verify is not None:
                                    verify(jobs, event, caps, policy, result, rate, needed)
                                short, peak = result["energy_shortfall_ws"], result["event_peak_W"]
                                require(short >= 0 and (short > 0 or needed is not None and peak >= needed),
                                        "causal service and peak cannot beat the matched oracle")
                                stats[policy + "_complete"] += short == 0
                                stats[policy + "_zero_event_and_complete"] += short == 0 and peak == 0
                                stats[policy + "_avoidable_service_failure"] += short > 0 and needed is not None
                                deficit[policy] += short
                                if not short:
                                    peaks[policy].append(peak)
                if reference_override is not None:
                    reference = reference_override(original, rate, event)
                else:
                    day = uniform.Day(original, event, rate, network, limit)
                    reference = day.least(lambda p: (p, p), day.high)
                require(reference is not None and reference > 0, "prefix training reference is feasible and positive")
                history = reference if history is None else max(history, reference)

        summary = {delay: {arm: {"counts": dict(counters),
                "complete_day_event_peaks_W": {p: uniform.describe(peaks[p], notice.quantile) if peaks[p] else None
                                                for p in plan["policies"]},
                "total_unsupplied_kWh": {p: Q(deficits[p], 3600000) for p in plan["policies"]}}
                for arm, (counters, peaks, deficits) in arms.items()} for delay, arms in cases.items()}
        outcomes[str(rate)] = {"chronological_reference_W": uniform.describe(refs, notice.quantile), "advances_s": summary}
    return {"study": plan["study"], "freeze_sha256": pin, "eligible_site_days": sum(map(len, groups.values())),
            "training_history_only_days": len(groups), "evaluated_site_days": sum(len(group) - 1 for group in groups.values()),
            "by_rate": outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    plan, upstream, source, prior, uniform, notice, network, accepted, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh arrival-dispatch version")
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    require(args.csv is not None, "pinned original CSV is required")
    marker = admit(freeze, args.freeze_sha256)
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    groups = grouped_roster(args.csv, upstream, source, prior, notice, accepted)
    study = evaluate(plan, upstream, uniform, notice, network, groups, args.freeze_sha256)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, study)
    else:
        require(path.read_bytes() == encode(study), "byte-identical arrival-dispatch replay")
    print(digest(path))


if __name__ == "__main__":
    main()
