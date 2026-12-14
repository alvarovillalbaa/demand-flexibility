"""Bind the archival charging replay and measure the lost recovery options."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name("workplace-ev-recovery-guard-v1")
sys.path.insert(0, str(PARENT))
import run_guard as parent
from run_guard import OWNER, claim, digest, encode, load, require
from guard import choose, guarded
from online import execute

RECEIPT = OWNER / "docs/results/2026/11-27/workplace-ev-recovery-guard-verification.json"
METHOD = ("README.md", "protocol.json", "prefix_loss.py", "run_prefix.py", "audit_prefix.py", "tests/test_prefix_loss.py")
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["parent_receipt_sha256"]
    require(digest(RECEIPT) == pin, "pinned recovery-reserve receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in receipt["files_sha256"].items()),
            "accepted recovery-reserve evidence")
    old, _, upstream, source, prior, uniform, notice, network, accepted, arrival, marker = parent.bind()
    recovered = parent.recorded(parent.admit(marker, receipt["freeze_sha256"]),
                                receipt["files_sha256"][str((PARENT / "results/study.json").relative_to(OWNER))])
    freeze = {"study": plan["study"], "parent_receipt_sha256": pin, "original_csv_sha256": source["original_csv"]["sha256"],
              "files_sha256": {p: digest(HERE / p) for p in METHOD}}
    return plan, old, upstream, source, prior, uniform, notice, network, accepted, arrival, recovered, freeze


def admit(freeze, pin):
    require(digest(FREEZE) == pin and load(FREEZE) == freeze, "externally pinned prefix-loss method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    path = OUT / "study.json"
    require(load(OUT / "first-attempt.json") == marker, "original prefix-loss capture")
    require(digest(path) == pin, "externally pinned prefix-loss result")
    return load(path)


def observe(totals, detail, order, event, output):
    start, before, after, final = (detail[k] for k in ("initial_ws", "event_start_ws", "event_end_ws", "terminal_ws"))
    first, visible = (detail[k] for k in ("first_growth_s", "first_arrived_only_growth_s"))
    require(0 <= start <= before <= after <= final == output["energy_shortfall_ws"]
            and (first is None) == (start == final), "monotone corridor and terminal energy closure")
    require((first is None and visible is None) or (first is not None and visible is not None and first <= visible),
            "full-roster loss precedes or coincides with arrived-only loss")
    counts, energy = totals["counts"], totals["energy_ws"]
    counts["days"] += 1
    counts["complete"] += final == 0
    counts["zero_event_complete"] += final == 0 and output["event_peak_W"] == 0
    counts["initially_infeasible"] += start > 0
    for key in ("initial_ws", "event_start_ws", "event_end_ws", "terminal_ws"):
        energy[key] += detail[key]
    counts["prefix_increased_initial_shortfall"] += first is not None
    if start == 0 and final > 0:
        counts["avoidable_incomplete"] += 1
        phase = ("before_event", "during_event", "after_event")[(first >= event[0]) + (first >= event[1])]
        totals["first_avoidable_loss_by_phase"][phase] += 1
        counts["avoidables_positive_by_event_end"] += after > 0
        if first < visible:
            counts["avoidables_with_visibility_delay"] += 1
            totals["visibility_delay_s"].append(visible - first)
        latest = max(j.start for j in order)
        if first < latest:
            counts["avoidables_onset_before_last_arrival"] += 1
            totals["lead_to_last_arrival_s"].append(latest - first)
        energy["avoidable_at_event_end_ws"] += after
        energy["avoidable_at_horizon_ws"] += final


def finish(totals):
    for series in ("lead_to_last_arrival_s", "visibility_delay_s"):
        values = totals.pop(series)
        totals[series] = {"minimum": min(values), "median": median(values), "maximum": max(values)} if values else None
    return totals


def evaluate(plan, old, upstream, uniform, network, groups, arrival, recovered, pin, measure,
             earlier_cap=None, select=choose):
    event, rate = upstream["event_seconds"], plan["rate_W"]
    advance, limits = plan["deadline_advance_s"], upstream["audit_max_jobs"]
    fractions = tuple(map(Q, old["reserve_fractions"]))
    totals = {name: {"counts": Counter(), "energy_ws": Counter(), "first_avoidable_loss_by_phase": Counter(),
                     "lead_to_last_arrival_s": [], "visibility_delay_s": []} for name in plan["policies"]}
    selections = Counter({str(f): 0 for f in fractions})
    for dates in groups.values():
        trained = None
        history = {f: (0, Q(0), 0) for f in fractions}
        for _, source in dates:
            if trained is not None:
                caps = parent.parent.local_caps(trained, upstream["outside_headroom"])[plan["cap_placement"]]
                jobs = [j._replace(end=j.end - advance) for j in source]
                f = select(history, fractions)
                policies = {q: guarded(jobs, event, rate, caps, q, uniform, network, limits) for q in fractions}
                eager = execute(jobs, event, rate, caps, "eager_earliest_deadline", uniform, network, limits)
                by_policy = {"event_aware": policies[Q(0)], "selected_reserve": policies[f], "eager": eager}
                selections[str(f)] += 1
                for name, out in by_policy.items():
                    order = out["job_order"]
                    detail = measure(order, out["trace"], event, rate, caps, plan["horizon_s"])
                    observe(totals[name], detail, order, event, out)
                for q, out in policies.items():
                    incomplete, short, zero = history[q]
                    s = out["energy_shortfall_ws"]
                    history[q] = (incomplete + (s > 0), short + s, zero - (s == 0 and out["event_peak_W"] == 0))
            if earlier_cap is None:
                day = uniform.Day(source, event, rate, network, limits)
                reference = day.least(lambda p: (p, p), day.high)
            else:
                reference = earlier_cap(source, rate, event)
            trained = reference if trained is None else max(trained, reference)

    arm = str(advance), plan["cap_placement"]
    replans = recovered["by_rate"][str(rate)][arm[0]][arm[1]]
    previous = arrival["by_rate"][str(rate)]["advances_s"][arm[0]][arm[1]]
    require(selections == replans["selection_counts"], "same earlier-day reserve selections in aggregate")
    for name, (before, unsupplied) in (
        ("event_aware", (replans["fixed"]["0"], replans["fixed"]["0"]["unsupplied_kWh"])),
        ("selected_reserve", (replans["from_history"], replans["from_history"]["unsupplied_kWh"])),
        ("eager", ({k: previous["counts"]["eager_earliest_deadline_" + k]
                    for k in ("complete", "avoidable_service_failure", "zero_event_and_complete")},
                   previous["total_unsupplied_kWh"]["eager_earliest_deadline"])),
    ):
        counts = totals[name]["counts"]
        require(counts["days"] == plan["scored_days"] and counts["complete"] == before["complete"]
                and counts["initially_infeasible"] == counts["days"] - previous["counts"]["oracle_complete"]
                and counts["zero_event_complete"] == before["zero_event_and_complete"]
                and counts["avoidable_incomplete"] == before["avoidable_service_failure"]
                and totals[name]["energy_ws"]["terminal_ws"] == 3600000 * Q(unsupplied),
                "exact reproduction of prior service, physical feasibility and unsupplied energy totals")
    return {"study": plan["study"], "freeze_sha256": pin, "scored_days": plan["scored_days"],
            "selection_counts": selections, "policies": {name: finish(value) for name, value in totals.items()}}


def main():
    from prefix_loss import measure

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    args = parser.parse_args()
    plan, old, upstream, source, prior, uniform, notice, network, accepted, arrival, recovered, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh prefix-loss study")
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
    groups = parent.parent.grouped_roster(args.csv, upstream, source, prior, notice, accepted)
    outcome = evaluate(plan, old, upstream, uniform, network, groups, arrival, recovered, args.freeze_sha256, measure)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, outcome)
    else:
        require(path.read_bytes() == encode(outcome), "byte-identical prefix-loss replay")
    print(digest(path))


if __name__ == "__main__":
    main()
