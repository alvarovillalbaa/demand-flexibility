"""Replay the frozen workplace charging prefixes under discrete power steps."""

import argparse
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("workplace-ev-charger-rescue-v1")
RECEIPT = OWNER / "docs/results/2026/12-02/workplace-ev-charger-rescue-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("README.md", "protocol.json", "run_steps.py")

sys.path.insert(0, str(PARENT))
import run_charger as charger
from audit_charger import crossing_direct, flow, independent_grouping, independent_residuals, independent_selector, reference
from run_charger import claim, digest, encode, groups_for, inverse_rate, load, measure, remaining_at, replay_days, require


def bind():
    plan = load(HERE / "protocol.json")
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "pinned charger-rate receipt")
    receipt = load(RECEIPT)
    pins = receipt["files_sha256"]
    require(receipt["status"] == "PASS" and receipt["byte_identical_replay"]
            and all(digest(OWNER / p) == h for p, h in pins.items()), "unchanged charger-rate evidence")
    inherited, inputs, _, _, parent_method = charger.bind()
    parent_study = PARENT / "results/study.json"
    require(
        digest(charger.FREEZE) == receipt["freeze_sha256"] and load(charger.FREEZE) == parent_method
        and digest(parent_study) == receipt["study_sha256"]
        and load(PARENT / "results/first-attempt.json") == {
            "study": parent_method["study"], "freeze_sha256": receipt["freeze_sha256"]},
        "pinned first charger-rate outcome",
    )
    require(plan["port_rating_W"] == inherited["charger_checkpoints_W"][0] == inputs[0]["rate_W"],
            "same nominal port rating")
    freeze = {
        "study": plan["study"],
        "parent_receipt_sha256": plan["parent_receipt_sha256"],
        "parent_study_sha256": receipt["study_sha256"],
        "files_sha256": {name: digest(HERE / name) for name in FILES},
    }
    return plan, inherited, inputs, load(parent_study), freeze


def held_windows(plan, inputs, groups, observations, audit):
    original = inputs[2]
    rate, event, horizon = inputs[0]["rate_W"], original["event_seconds"], inputs[0]["horizon_s"]
    crossing = crossing_direct if audit else measure
    residuals = independent_residuals if audit else remaining_at
    for limits, traces in replay_days(inputs, groups, reference if audit else None, independent_selector if audit else None):
        for policy, archived in traces.items():
            count = observations.setdefault(policy, Counter())
            count["scored_days"] += 1
            if not archived["energy_shortfall_ws"]:
                continue
            jobs, trace = archived["job_order"], archived["trace"]
            root = crossing(jobs, trace, event, rate, limits, horizon)
            if root["initial_ws"]:
                continue
            require(root["terminal_ws"] == archived["energy_shortfall_ws"] and root["first_arrived_only_growth_s"] is not None,
                    "same originally feasible incomplete prefix")
            count["originally_feasible_misses"] += 1
            cuts = {"event_end": event[1], "fixed_15_minute_delay": event[1] + plan["fixed_delay_s"],
                    "visible_warning": max(event[1], root["first_arrived_only_growth_s"])}
            for cut in plan["cuts"]:
                residual = residuals(jobs, trace, cuts[cut])
                for added in plan["restorations_s"]:
                    yield policy, cut, added, limits[2], charger.upstream.extension(residual, added)


def rounded(power, step):
    return step * (power // step) if power is not None and step else power


def lost_by(feeder_loses, port_loses):
    if feeder_loses and port_loses:
        return "either_alone"
    if feeder_loses:
        return "feeder_only"
    return "port_only" if port_loses else "joint"


def discrete_dispatch_controls():
    checked = 0
    for ports, per_port in product(range(1, 5), range(1, 5)):
        allocations = tuple(product(range(per_port + 1), repeat=ports))
        for feeder in range(ports * per_port + 2):
            admitted = [a for a in allocations if sum(a) <= feeder]
            for subset_size in range(1, ports + 1):
                maximum = max(sum(a[:subset_size]) for a in admitted)
                require(maximum == min(per_port * subset_size, feeder), "same discrete subset support")
                checked += 1
    return checked


def evaluate(plan, inherited, inputs, baseline, csv, audit=False):
    groups = groups_for(inputs, csv)
    steps = plan["steps_W"]
    rating = plan["port_rating_W"]
    checks = Counter()
    if audit:
        _, _, original, source, prior, _, _, _, *_ = inputs
        independent_grouping(csv, source, original, prior, groups)
        checks["explicit_discrete_support_checks"] = discrete_dispatch_controls()

    counts = {}
    observations = {}
    for policy, cut, added, original_cap, jobs in held_windows(inherited, inputs, groups, observations, audit):
        by_cap = counts.setdefault(policy, {}).setdefault(cut, {}).setdefault(str(added), {})

        @cache
        def feasible(rate, cap):
            if any(j.end <= j.start for j in jobs):
                return False
            if audit:
                network = inputs[7]
                bound = len(jobs) * rate if cap is None else cap
                return flow(jobs, 0, bound, rate, network, checks) is None
            if cap == 0:
                return not jobs
            status, required = inverse_rate(jobs, cap)
            return status == "finite" and required <= rate

        for fraction in inherited["extra_feeder_fractions"]:
            cap = None if fraction == "unlimited" else original_cap * (1 + Fraction(fraction))
            arm = by_cap.setdefault(fraction, {str(q): Counter(recovered=0, feeder_only=0, port_only=0, either_alone=0, joint=0)
                                               for q in steps})
            checks["resource_cases_checked"] += 1
            outcomes = {}
            for step in steps:
                r, c = rounded(rating, step), rounded(cap, step)
                success = feasible(r, c)
                require(not success or all(previous for q, previous in outcomes.items() if q == 0 or step % q == 0),
                        "every nested finer dispatch grid contains the coarser one")
                outcomes[step] = success
                card = arm[str(step)]
                card["recovered"] += success
                if outcomes[0] and not success:
                    loss = lost_by(not feasible(rating, c), not feasible(r, cap))
                    card[loss] += 1

    require(observations == baseline["observations"], "same scored days and originally feasible missed cohorts")
    for policy, cuts in counts.items():
        for cut, restorations in cuts.items():
            for added, feeders in restorations.items():
                for fraction, quantums in feeders.items():
                    base = quantums["0"]["recovered"]
                    expected = baseline["policies"][policy][cut][added][fraction]["recovered_by_charger_W"][str(rating)]
                    require(base == expected, "continuous parity to the pinned charger-rate outcome")
                    require(all(sum(card.values()) == base for card in quantums.values()), "complete paired loss attribution")
                    checks["baseline_count_controls"] += 1
    require(checks["resource_cases_checked"] == 816 and checks["baseline_count_controls"] == 96, "complete registered coverage")
    return {"observations": observations, "policies": counts}, checks


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan, parent, inputs, baseline, freeze = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh power-step study")
        claim(FREEZE, freeze)
        print(digest(FREEZE))
        return
    require(digest(FREEZE) == args.freeze_sha256 and load(FREEZE) == freeze, "pinned power-step method")
    require(args.csv is not None and digest(args.csv) == parent["source_csv_sha256"], "pinned publisher CSV")
    marker = {"study": plan["study"], "freeze_sha256": args.freeze_sha256,
              "parent_study_sha256": freeze["parent_study_sha256"]}
    first, result = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
    else:
        require(load(first) == marker and digest(result) == args.study_sha256, "pinned first power-step outcome")
    report, checks = evaluate(plan, parent, inputs, baseline, args.csv, args.action == "audit")
    outcome = marker | report
    if args.action == "capture":
        claim(result, outcome)
    else:
        require(result.read_bytes() == encode(outcome), "byte-identical power-step aggregates")
    if args.action == "audit":
        sys.stdout.buffer.write(encode(marker | {"study_sha256": args.study_sha256, "status": "PASS", **checks}))
    else:
        print(digest(result))


if __name__ == "__main__":
    main()
