"""Independently verify modeled reserves, causal prefixes and service ledgers."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

from run_guard import admit, bind, encode, evaluate, parent, recorded, require
from audit_online import energies, independent_grouping, oracle, prefix, reference
from audit_reserve import basis, event_minimum, inverse
from guard import guarded


def independent_caps(jobs, now, peak, event, cap, rate, fraction):
    if not jobs:
        return cap[0], peak, cap[2]
    subsets = basis([tuple(x) for x in jobs], 0, rate, event)
    if subsets is None:
        return cap
    recovery = Q(0)
    for total, (early, during, late) in subsets:
        missing = total - sum(min(p, cap[i]) * t for i, phase in enumerate((early, during)) for p, t in phase)
        required = inverse(missing, late)
        if required is None or required > cap[2]:
            return cap
        recovery = max(recovery, required)
    retained = min(cap[2], max(recovery, cap[2] - cap[2] * fraction)) if now < event[1] else cap[2]
    event_cap = event_minimum(subsets, cap[0], retained)
    require(event_cap is not None and event_cap <= cap[1], "independent reserve relaxation keeps the visible requests feasible")
    return cap[0], max(peak, event_cap), retained


def independent_selector(totals, fractions):
    remaining = list(fractions)
    for axis in range(3):
        best = min(totals[f][axis] for f in remaining)
        remaining = [f for f in remaining if totals[f][axis] == best]
    return min(remaining)


def audit(plan, old, upstream, source, prior, uniform, notice, network, accepted, previous, study, path, pin):
    groups = parent.grouped_roster(path, upstream, source, prior, notice, accepted)
    independent_grouping(path, source, upstream, prior, groups)
    limits = upstream["audit_max_jobs"]
    counts = Counter()

    def verify(jobs, event, rate, caps, outcomes, selected, projected):
        require(projected == oracle(jobs, rate, event, caps), "independent exact full-roster feasibility")
        counts["independent_oracle_checks"] += 1
        sentinel = event[1]
        for fraction, row in outcomes.items():
            order, trace = row["job_order"], row["trace"]
            previous_end, peak = 0, Q(0)
            for a, b, powers in trace:
                require(previous_end <= a < b <= 86400 and all(not a < t < b for t in event), "chronological executed cap boundaries")
                phase = 0 if b <= event[0] else 2 if a >= sentinel else 1
                power = sum(powers.values())
                require(power <= caps[phase] and all(0 < p <= rate and order[k].start <= a < b <= order[k].end
                                                     for k, p in powers.items()), "literal service window, session and feeder bounds")
                if phase == 1:
                    peak = max(peak, power)
                previous_end = b
            total = energies(trace, len(order), 86400)
            require(all(inflow <= j.energy_ws for inflow, j in zip(total, order, strict=True))
                    and sum(j.energy_ws - inflow for inflow, j in zip(total, order, strict=True)) == row["energy_shortfall_ws"]
                    and peak == row["event_peak_W"], "literal executed energy and event-peak ledger")
            counts["audited_fixed_policy_day_ledgers"] += 1

            decisions = row["guard_decisions"]
            require([d[0] for d in decisions] == (sorted({sentinel, *(j.start for j in order)}) if fraction else []),
                    "guard replans at reveals and the known release time")
            for now, visible, prior_peak, planned in decisions:
                delivered = energies(trace, len(order), now)
                known = {k: j.energy_ws - delivered[k] for k, j in enumerate(order)
                         if j.start <= now < j.end and j.energy_ws > delivered[k]}
                require({k: energy for k, _, energy in visible} == known and all(j == order[k] for k, j, _ in visible),
                        "guard receives only visible jobs and their remaining obligations")
                active = [j._replace(start=now, energy_ws=e) for _, j, e in visible]
                s = max((sum(p.values()) for a, _, p in prefix(trace, now) if event[0] <= a < sentinel), default=Q(0))
                require(prior_peak == s and planned == independent_caps(active, now, s, event, caps, rate, fraction),
                        "independent exact planned recovery and event caps")
                counts["independent_guard_cap_checks"] += 1

        order, trace = (outcomes[selected][field] for field in ("job_order", "trace"))
        for start in sorted({job.start for job in order})[1:]:
            truncated = [job for job in order if job.start < start]
            shorter = guarded(truncated, event, rate, caps, selected, uniform, network, limits)
            require(prefix(shorter["trace"], start) == prefix(trace, start), "selected executed prefix independent of future arrivals")
            counts["selected_policy_prefix_checks"] += 1
        counts["walk_forward_selections"] += 1

    expected = evaluate(plan, old, upstream, uniform, network, groups, previous, pin,
                        verify=verify, reference_override=reference, selector=independent_selector)
    require(encode(study) == encode(expected), "independent aggregate recovery-guard result")
    return {"status": "PASS", "scored_site_days": previous["evaluated_site_days"], **counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    *inputs, freeze = bind()
    marker = admit(freeze, args.freeze_sha256)
    result = recorded(marker, args.study_sha256)
    report = audit(*inputs, result, args.csv, args.freeze_sha256)
    print(encode(report | {"study_sha256": args.study_sha256}).decode(), end="")
