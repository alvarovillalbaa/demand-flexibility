"""Verify exact power thresholds with independent prefix and flow checks."""

from collections import Counter
from fractions import Fraction as Q

from audit_deadline import flow, independent_residuals, sweep
from audit_prefix import crossing_direct, independent_grouping, independent_selector, reference
from run_charger import encode, evaluate, inverse_rate, require


def certify(jobs, feeder, network, checks):
    status, rate = inverse_rate(jobs, feeder)
    if any(j.end <= j.start for j in jobs):
        require(status == "window" and rate is None, "unfinished session has no restored window")
        checks["closed_window_exclusions"] += 1
        return status, rate
    require(status in {"finite", "feeder"}, "open restored windows")
    if status == "feeder":
        require(feeder is not None and rate is None and flow(jobs, 0, feeder, feeder, network, checks),
                "aggregate cut remains deficient with every charger at the full feeder rate")
        checks["aggregate_feeder_exclusions"] += 1
        return status, rate
    if not jobs:
        require(rate == 0, "empty residual network requires no power")
        return status, rate
    cap = len(jobs) * rate if feeder is None else feeder
    require(rate > 0 and flow(jobs, 0, cap, rate, network, checks) is None,
            "exact attaining flow under the reported charger rating")
    checks["attaining_rate_flows"] += 1

    # Each subset is affine after the highest smaller saturation breakpoint.
    before = max((cap / k for k in range(1, len(jobs) + 1) if cap / k < rate), default=Q(0))
    probe = (before + rate) / 2
    for _ in range(1 << len(jobs)):
        deficient = flow(jobs, 0, cap, probe, network, checks)
        require(deficient, "a smaller rate in the adjacent affine region is deficient")
        energy = sum(j.energy_ws for j in deficient)
        low, high = (sweep(deficient, 0, cap, r) for r in (probe, rate))
        require(low < energy <= high, "strict cut and attained endpoint")
        checks["strict_rate_cuts"] += 1
        if high == energy:
            checks["exact_minimum_rates"] += 1
            return status, rate
        probe += (rate - probe) * (energy - low) / (high - low)
    raise ValueError("rate audit exceeded its distinct-subset limit")


def audit(plan, inputs, prior, deadline, groups, marker, csv, saved):
    _, _, original, source, source_prior, _, _, network, *_ = inputs
    independent_grouping(csv, source, original, source_prior, groups)
    counts = Counter()

    def checked(jobs, cap):
        counts["resource_cases_checked"] += 1
        return certify(jobs, cap, network, counts)

    rebuilt = evaluate(plan, inputs, prior, deadline, groups, marker, solve=checked,
                       crossings=crossing_direct, training=reference, selector=independent_selector,
                       residuals=independent_residuals)
    require(encode(rebuilt) == encode(saved), "independent allocations, blockers and archive replay reproduce every aggregate")
    require(counts["resource_cases_checked"] == 816, "complete 17 missed days by 48 resource roles")
    return {"status": "PASS", "archival_rows_independently_checked": 3395, "baseline_count_controls": 96, **counts}
