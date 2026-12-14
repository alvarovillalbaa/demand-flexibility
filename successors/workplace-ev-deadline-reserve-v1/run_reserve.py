"""Compute deadline stress and zero-event reserve without retaining sessions."""

import argparse
from collections import Counter
from functools import cache
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name("workplace-ev-asymmetric-cap-v1")
sys.path.insert(0, str(PARENT))
import run as parent
from run import OWNER, digest, encode, load, require
from frontier import bucket, flow
from reserve import advance, headroom, minimum_event, reserve_at_most

RECEIPT = OWNER / "docs/results/2026/11-25/workplace-ev-asymmetric-cap-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
METHOD = ("README.md", "protocol.json", "reserve.py", "run_reserve.py", "audit_reserve.py", "tests/test_reserve.py")


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["parent_receipt_sha256"]
    require(digest(RECEIPT) == pin, "pinned asymmetric-cap receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS" and all(digest(OWNER / p) == h for p, h in receipt["artifacts_sha256"].items()),
            "accepted asymmetric-cap outcome")
    previous = load(PARENT / "protocol.json")
    prior = load(PARENT / "results/study.json")
    past_freeze = load(PARENT / "freeze.json")
    require(previous["version"] == prior["version"] == receipt["study"]
            and prior["freeze_sha256"] == digest(PARENT / "freeze.json") == receipt["capture"]["freeze_sha256"]
            and all(digest(PARENT / p) == h for p, h in past_freeze["files_sha256"].items()), "same asymmetric-cap method")
    uniform, upstream, _ = parent.bind(previous)
    notice, network, source, accepted = uniform.upstream(upstream)
    require(source["original_csv"]["sha256"] == receipt["source"]["original_csv_sha256"], "same original CSV pin")
    freeze = {"study": plan["study"], "before_first_deadline_reserve": True, "parent_receipt_sha256": pin,
              "original_csv_sha256": source["original_csv"]["sha256"],
              "files_sha256": {p: digest(HERE / p) for p in METHOD}}
    return plan, upstream, source, prior, uniform, notice, network, accepted, freeze


def admit(freeze, pin):
    require(pin == digest(FREEZE) and load(FREEZE) == freeze, "externally pinned deadline-reserve method")
    return {"study": freeze["study"], "freeze_sha256": pin, "exclusive_first_capture": True}


def recorded(marker, pin):
    require(load(OUT / "first-attempt.json") == marker, "original deadline-reserve attempt")
    path = OUT / "study.json"
    require(digest(path) == pin, "externally pinned deadline-reserve outcome")
    return load(path)


def roster(csv, upstream, source, prior, notice, accepted):
    rows = notice.read_original(csv, source["original_csv"])
    event, low = upstream["event_seconds"], min(upstream["rates_W"])
    overlap, counts = notice.cohort(rows, low, event)
    all_days, _ = notice.cohort(rows, low, (0, 86400))
    selected = [all_days[k] for k in overlap]
    co = prior["cohort"]
    require(len(rows) == co["source_rows"] == 3395 and len(selected) == co["days"] == 414
            and sum(map(len, selected)) == co["all_admitted_sessions_on_these_days"] == 1021
            and counts == co["source_dispositions"] == accepted["cohort_counts"], "unchanged screened site-days and obligations")
    return selected


def measure(plan, upstream, prior, uniform, notice, network, selected, rate):
    event, jobs_cap = upstream["event_seconds"], upstream["audit_max_jobs"]
    ceiling = plan["reserve_search_ceiling_s"]
    cases = {}
    delays = plan["deadline_advances_s"]
    counters = Counter()
    for jobs in selected:
        source = uniform.Day(jobs, event, rate, network, jobs_cap)
        ref = source.least(lambda v: (v, v), source.high)
        placements = headroom(ref, upstream["outside_headroom"])

        @cache
        def changed(seconds):
            short = advance(jobs, seconds, rate)
            return uniform.Day(short, event, rate, network, jobs_cap) if short is not None else None

        for arm, caps in placements.items():
            account = cases.setdefault(arm, {"advances": {s: [Counter(), []] for s in delays}, "reserve": []})
            baseline_zero = False
            for s in delays:
                day = changed(s)
                counts, peaks = account["advances"][s]
                if day is None:
                    counts["individual_rate_infeasible"] += 1
                    continue
                peak = minimum_event(day, event, caps)
                counters["event_flow_certificates"] += 1
                if peak is None:
                    counts["shared_cap_infeasible"] += 1
                else:
                    counts["zero_event" if peak == 0 else "positive_event"] += 1
                    peaks.append(peak)
                    if s == 0:
                        baseline_zero = peak == 0

            if not baseline_zero:
                continue

            def eligible(s):
                day = changed(s)
                if day is None:
                    return False
                counters["reserve_flow_certificates"] += 1
                return flow(day, tuple(bucket(x, event) for x in day.slices), (caps[0], 0, caps[1]))

            reserve = reserve_at_most(eligible, ceiling)
            require(reserve is not None and eligible(reserve) and (reserve == ceiling or not eligible(reserve + 1)),
                    "largest feasible whole-second advance and strict next-second failure")
            account["reserve"].append(reserve)

    summary = {}
    for arm, account in cases.items():
        baseline = uniform.describe(account["advances"][0][1], notice.quantile)
        require(encode(baseline) == encode(prior["by_rate"][str(rate)]["event_caps"][arm]), "original four exact peak summaries reproduced")
        reserves = account["reserve"]
        advances = {}
        for seconds, (c, peaks) in account["advances"].items():
            statuses = ["zero_event", "positive_event", "individual_rate_infeasible", "shared_cap_infeasible"]
            require(sum(c.values()) == len(selected), "no censored service outcomes")
            require(c["zero_event"] == sum(v >= seconds for v in reserves), "direct zero-event counts equal inverse reserves")
            advances[str(seconds)] = {"status_counts": {name: c[name] for name in statuses},
                                      "feasible_event_caps_W": uniform.describe(peaks, notice.quantile) if peaks else None}
        summary[arm] = {"by_deadline_advance_s": advances,
                        "original_zero_event_reserve": {"days": len(reserves), "right_censored_at_one_hour": reserves.count(ceiling),
                          "quantiles_s": {f"{n}/{d}": notice.quantile(reserves, n, d) if reserves else None
                                          for n, d in plan["reserve_quantiles"]}}}
    return {"caps": summary, "checks": dict(counters)}


def calculate(plan, upstream, source, prior, uniform, notice, network, accepted, csv, pin):
    selected = roster(csv, upstream, source, prior, notice, accepted)
    return {"study": plan["study"], "freeze_sha256": pin, "cohort": prior["cohort"],
            "by_rate": {str(rate): measure(plan, upstream, prior, uniform, notice, network, selected, rate)
                        for rate in upstream["rates_W"]}}


def claim(path, value):
    with path.open("xb") as f:
        f.write(encode(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    *inputs, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh deadline-reserve version")
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    require(args.csv is not None, "verified publisher CSV is required")
    marker = admit(freeze, args.freeze_sha256)
    if args.action == "capture":
        OUT.mkdir()
        claim(OUT / "first-attempt.json", marker)
    else:
        recorded(marker, args.study_sha256)
    result = calculate(*inputs, args.csv, args.freeze_sha256)
    path = OUT / "study.json"
    if args.action == "capture":
        claim(path, result)
    else:
        require(path.read_bytes() == encode(result), "byte-identical deadline-reserve replay")
    print(digest(path))


if __name__ == "__main__":
    main()
