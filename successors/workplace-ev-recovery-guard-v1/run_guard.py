"""Capture and replay the fixed and walk-forward recovery reserves."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name("workplace-ev-arrival-dispatch-v1")
sys.path.insert(0, str(PARENT))
import run_online as parent
from run_online import OWNER, claim, digest, encode, load, require
from guard import choose, guarded
from online import required_peak

RECEIPT = OWNER / "docs/results/2026/11-27/workplace-ev-arrival-dispatch-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
METHOD = ("README.md", "protocol.json", "guard.py", "run_guard.py", "audit_guard.py", "tests/test_guard.py")


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["parent_receipt_sha256"]
    require(digest(RECEIPT) == pin, "pinned arrival-dispatch receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in receipt["files_sha256"].items()),
            "accepted causal dispatch outcome")
    old, upstream, source, prior, uniform, notice, network, accepted, old_freeze = parent.bind()
    marker = parent.admit(old_freeze, receipt["freeze_sha256"])
    target = str((PARENT / "results/study.json").relative_to(OWNER))
    precedent = parent.recorded(marker, receipt["files_sha256"][target])
    require(precedent["study"] == old["study"] == receipt["study"], "same earlier prospective replay")
    freeze = {"study": plan["study"], "before_first_recovery_guard": True, "parent_receipt_sha256": pin,
              "original_csv_sha256": source["original_csv"]["sha256"],
              "files_sha256": {name: digest(HERE / name) for name in METHOD}}
    return plan, old, upstream, source, prior, uniform, notice, network, accepted, precedent, freeze


def admit(freeze, pin):
    require(pin == digest(FREEZE) and load(FREEZE) == freeze, "externally pinned recovery-guard method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    require(load(OUT / "first-attempt.json") == marker, "original recovery-guard attempt")
    path = OUT / "study.json"
    require(digest(path) == pin, "externally pinned recovery-guard result")
    return load(path)


def metric(account, output, baseline, feasible):
    short = output["energy_shortfall_ws"]
    complete = short == 0
    zero = complete and output["event_peak_W"] == 0
    other = baseline["energy_shortfall_ws"] == 0
    other_zero = other and baseline["event_peak_W"] == 0
    account["site_days"] += 1
    account["complete"] += complete
    account["zero_event_and_complete"] += zero
    account["avoidable_service_failure"] += not complete and feasible
    account["recovered_service_vs_zero"] += complete and not other
    account["lost_service_vs_zero"] += other and not complete
    account["gained_zero_success_vs_zero"] += zero and not other_zero
    account["lost_zero_success_vs_zero"] += other_zero and not zero
    account["unsupplied_ws"] += short


def evaluate(plan, old, upstream, uniform, network, groups, previous, pin, verify=None,
             reference_override=None, selector=choose):
    event, size = upstream["event_seconds"], upstream["audit_max_jobs"]
    fractions = tuple(map(Q, plan["reserve_fractions"]))
    require(fractions == tuple(sorted(set(fractions))) and fractions[0] == 0 and fractions[-1] < 1, "registered reserve grid")
    outcomes = {}
    for rate in upstream["rates_W"]:
        cases = {}
        for dates in groups.values():
            past_cap, training = None, {}
            for _, source in dates:
                if past_cap is not None:
                    caps_by_arm = parent.local_caps(past_cap, upstream["outside_headroom"])
                    for advance in old["deadline_advances_s"]:
                        jobs = [j._replace(end=j.end - advance) for j in source]
                        for arm, caps in caps_by_arm.items():
                            totals = training.setdefault((advance, arm), {f: (0, Q(0), 0) for f in fractions})
                            selected = selector(totals, fractions)
                            oracle = required_peak(jobs, event, rate, caps, uniform, network, size)
                            result = {f: guarded(jobs, event, rate, caps, f, uniform, network, size) for f in fractions}
                            scenario = cases.setdefault(str(advance), {}).setdefault(arm, {
                                "fixed": {str(f): Counter() for f in fractions}, "from_history": Counter(),
                                "selection_counts": Counter({str(f): 0 for f in fractions})})
                            if verify is not None:
                                verify(jobs, event, rate, caps, result, selected, oracle)
                            baseline = result[Q(0)]
                            for f, outcome in result.items():
                                complete = outcome["energy_shortfall_ws"] == 0
                                require(not complete or oracle is not None and outcome["event_peak_W"] >= oracle,
                                        "guard service cannot beat the matched full-roster bound")
                                metric(scenario["fixed"][str(f)], outcome, baseline, oracle is not None)
                            metric(scenario["from_history"], result[selected], baseline, oracle is not None)
                            scenario["selection_counts"][str(selected)] += 1
                            for f, outcome in result.items():
                                incomplete, energy, zero = totals[f]
                                deficit = outcome["energy_shortfall_ws"]
                                totals[f] = (incomplete + (deficit > 0), energy + deficit,
                                             zero - (deficit == 0 and outcome["event_peak_W"] == 0))
                if reference_override is None:
                    day = uniform.Day(source, event, rate, network, size)
                    reference = day.least(lambda p: (p, p), day.high)
                else:
                    reference = reference_override(source, rate, event)
                past_cap = reference if past_cap is None else max(past_cap, reference)

        for delay, arms in cases.items():
            for arm, row in arms.items():
                before = previous["by_rate"][str(rate)]["advances_s"][delay][arm]
                for details in [*row["fixed"].values(), row["from_history"]]:
                    details["unsupplied_kWh"] = Q(details.pop("unsupplied_ws"), 3600000)
                baseline = row["fixed"]["0"]
                for k in ("complete", "zero_event_and_complete", "avoidable_service_failure"):
                    require(baseline[k] == before["counts"]["event_aware_replan_" + k], "zero guard exactly matches inherited policy counts")
                require(baseline["unsupplied_kWh"] == Q(before["total_unsupplied_kWh"]["event_aware_replan"]),
                        "zero guard exactly matches inherited unmet energy")
        outcomes[str(rate)] = cases
    return {"study": plan["study"], "freeze_sha256": pin, "scored_site_days": previous["evaluated_site_days"],
            "reserve_fractions": plan["reserve_fractions"], "by_rate": outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    args = parser.parse_args()
    plan, old, upstream, source, prior, uniform, notice, network, accepted, previous, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh recovery-guard version")
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    require(args.csv is not None, "pinned original CSV required")
    marker = admit(freeze, args.freeze_sha256)
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    groups = parent.grouped_roster(args.csv, upstream, source, prior, notice, accepted)
    result = evaluate(plan, old, upstream, uniform, network, groups, previous, args.freeze_sha256)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, result)
    else:
        require(path.read_bytes() == encode(result), "byte-identical recovery-guard replay")
    print(digest(path))


if __name__ == "__main__":
    main()
