"""Capture the exact headroom needed after two matched charging cuts."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from statistics import median
import sys

from rescue import inverse

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-prefix-loss-v1.0.1")
sys.path.insert(0, str(PARENT))
import audit_exact as parent
from audit_exact import claim, digest, encode, load, require
from prefix_loss import measure

RECEIPT = OWNER / "docs/results/2026/11-27/workplace-ev-prefix-loss-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
METHOD = ("README.md", "protocol.json", "rescue.py", "run_rescue.py", "audit_rescue.py", "tests/test_rescue.py")


def bind():
    plan = load(HERE / "protocol.json")
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "pinned prefix-loss release")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in receipt["files_sha256"].items()),
            "unchanged prefix-loss evidence")
    inputs, saved, parent_freeze = parent.bind()
    correction = PARENT / "freeze.json"
    require(digest(correction) == receipt["audit_freeze_sha256"] and load(correction) == parent_freeze
            and parent_freeze["original_study_sha256"] == receipt["study_sha256"]
            and inputs[3]["original_csv"]["sha256"] == plan["source_csv_sha256"] == receipt["source"]["original_csv_sha256"],
            "pinned audit correction, original capture and publisher CSV")
    freeze = {"study": plan["study"], "parent_receipt_sha256": plan["parent_receipt_sha256"],
              "parent_study_sha256": receipt["study_sha256"], "source_csv_sha256": plan["source_csv_sha256"],
              "files_sha256": {p: digest(HERE / p) for p in METHOD}}
    return plan, inputs, saved, freeze


def admit(freeze, pin):
    require(digest(FREEZE) == pin and load(FREEZE) == freeze, "externally pinned rescue-cap method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    path = OUT / "study.json"
    require(load(OUT / "first-attempt.json") == marker, "original rescue-cap capture")
    require(digest(path) == pin, "externally pinned rescue-cap study")
    return load(path)


def replay_days(inputs, groups, historical_cap=None, selector=None):
    from run_prefix import choose, guarded

    plan, old, upstream, _, _, uniform, _, network, _, _, _ = inputs
    event, rate = upstream["event_seconds"], plan["rate_W"]
    size = upstream["audit_max_jobs"]
    fractions = tuple(map(Q, old["reserve_fractions"]))
    select = choose if selector is None else selector
    for dates in groups.values():
        trained = None
        history = {f: (0, Q(0), 0) for f in fractions}
        for _, source in dates:
            if trained is not None:
                caps = parent.original.parent.parent.local_caps(trained, upstream["outside_headroom"])[plan["cap_placement"]]
                jobs = [j._replace(end=j.end - plan["deadline_advance_s"]) for j in source]
                choice = select(history, fractions)
                policies = {q: guarded(jobs, event, rate, caps, q, uniform, network, size) for q in fractions}
                yield caps, {"event_aware": policies[Q(0)], "selected_reserve": policies[choice]}
                for q, out in policies.items():
                    incomplete, short, zero = history[q]
                    missed = out["energy_shortfall_ws"]
                    history[q] = (incomplete + (missed > 0), short + missed, zero - (missed == 0 and out["event_peak_W"] == 0))
            if historical_cap is None:
                day = uniform.Day(source, event, rate, network, size)
                reference = day.least(lambda p: (p, p), day.high)
            else:
                reference = historical_cap(source, rate, event)
            trained = reference if trained is None else max(trained, reference)


def summarize(values, fractions):
    extras = [extra for extra, _, _ in values if extra is not None]
    return {
        "cohort_days": len(values), "recoverable_with_unlimited_feeder": len(extras),
        "unrecoverable_even_with_unlimited_feeder": len(values) - len(extras),
        "expired_unmet_session_days": sum(expired for _, _, expired in values),
        "individual_rate_blocks_without_expiry_days": sum(extra is None and not expired for extra, _, expired in values),
        "recoverable_at_extra_cap_fraction": {
            text: sum(extra is not None and extra <= cap * Q(text) for extra, cap, _ in values) for text in fractions
        },
        "required_positive_extra_power_W": {
            "count": len(positive), "min": min(positive), "median": median(positive), "max": max(positive)
        } if (positive := [p for p in extras if p]) else None,
    }


def analyze(plan, inputs, previous, groups, pin, invert=inverse, crossings=measure, historical_cap=None, selector=None):
    old, _, upstream, *_ = inputs
    event, rate, horizon = upstream["event_seconds"], old["rate_W"], old["horizon_s"]
    policies = {name: Counter() for name in plan["policies"]}
    evidence = {name: {cut: [] for cut in plan["rescue_starts"]} for name in policies}
    latest = Counter()
    for caps, traces in replay_days(inputs, groups, historical_cap, selector):
        require(list(traces) == plan["policies"], "same ordered policy roster")
        for name, trace in traces.items():
            counts = policies[name]
            counts["days"] += 1
            if not trace["energy_shortfall_ws"]:
                counts["complete"] += 1
                counts["zero_event_complete"] += trace["event_peak_W"] == 0
                continue
            jobs, charging = trace["job_order"], trace["trace"]
            loss = crossings(jobs, charging, event, rate, caps, horizon)
            if loss["initial_ws"]:
                counts["initially_infeasible"] += 1
                continue
            require(loss["terminal_ws"] == trace["energy_shortfall_ws"] and loss["first_arrived_only_growth_s"] is not None,
                    "fixed originally feasible missed history")
            counts["avoidable_incomplete"] += 1
            visibility = loss["first_arrived_only_growth_s"]
            latest[name] += visibility > event[1]
            cut0, cut1 = event[1], max(event[1], visibility)
            early, late = (invert(jobs, charging, cut, caps[2], rate) for cut in (cut0, cut1))
            require((early[0] is not None or late[0] is None)
                    and (late[0] is None or early[0] <= late[0])
                    and (early[0] == 0) == (loss["event_end_ws"] == 0),
                    "later executed prefix cannot reduce the required emergency feeder boost")
            for key, (premium, expired) in zip(plan["rescue_starts"], (early, late), strict=True):
                evidence[name][key].append((premium, caps[2], expired))
    output = {}
    for name, values in evidence.items():
        expected = previous["policies"][name]["counts"]
        counts = policies[name]
        require(all(counts[k] == expected[k] for k in counts) and counts["days"] == previous["scored_days"],
                "same accepted policy accounting and scored dates")
        output[name] = {"cohort_days": counts["avoidable_incomplete"], "warning_after_event_days": latest[name],
                        "cuts": {key: summarize(data, plan["additional_cap_fractions"]) for key, data in values.items()}}
    return {"study": plan["study"], "freeze_sha256": pin, "scored_days": previous["scored_days"], "policies": output}


def groups_for(inputs, path):
    _, _, upstream, source, prior, _, notice, _, accepted, _, _ = inputs
    return parent.original.parent.parent.grouped_roster(path, upstream, source, prior, notice, accepted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    args = parser.parse_args()
    plan, inputs, previous, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh rescue-cap study")
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    require(args.csv is not None and digest(args.csv) == plan["source_csv_sha256"], "pinned external CSV")
    marker = admit(freeze, args.freeze_sha256)
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    document = analyze(plan, inputs, previous, groups_for(inputs, args.csv), args.freeze_sha256)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, document)
    else:
        require(path.read_bytes() == encode(document), "byte-identical rescue-cap replay")
    print(digest(path))


if __name__ == "__main__":
    main()
