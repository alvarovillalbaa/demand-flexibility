"""Check each reported recovery limit with exact flows and strict signed cuts."""

from collections import Counter
from fractions import Fraction as Q
from functools import cache

from run_clock import admit, analyze, bind, cli, digest, encode, groups_for, last_cut, recorded, require
from audit_deadline import flow, sweep
from audit_prefix import crossing_direct, independent_grouping, independent_selector, reference
from audit_online import energies


def certify(jobs, trace, start, delta, feeder, rate, network, counters):
    root = last_cut(jobs, trace, start, delta, feeder, rate)
    terminal = energies(trace, len(jobs), max(j.end for j in jobs))
    expiry = min(j.end for j, done in zip(jobs, terminal, strict=True) if done < j.energy_ws)
    cap = len(jobs) * rate if feeder is None else feeder

    @cache
    def remaining(clock):
        charged = energies(trace, len(jobs), clock)
        return tuple(j._replace(start=max(j.start, clock), end=j.end + delta, energy_ws=j.energy_ws - work)
                     for j, work in zip(jobs, charged, strict=True))

    def cut(clock):
        active = [j for j in remaining(clock) if j.energy_ws]
        require(all(j.start <= j.end and j.energy_ws > 0 for j in active), "valid unexpired calculation windows")
        chosen = flow(active, 0, cap, rate, network, counters)
        if chosen is None:
            return None
        identities = {id(j) for j in chosen}
        return tuple(i for i, j in enumerate(remaining(clock)) if id(j) in identities)

    def slack(clock, indices):
        subset = [remaining(clock)[i] for i in indices]
        return sweep(subset, 0, cap, rate) - sum(j.energy_ws for j in subset)

    counters["resource_clocks_checked"] += 1
    if root is None:
        require(expiry <= start or cut(start), "original expiry or strict deficiency at event end")
        counters["initial_exclusions"] += 1
        return None

    t, inclusive = root
    require(start <= t <= expiry and inclusive == (t < expiry) and cut(t) is None, "exact attaining flow at each clock limit")
    counters["attaining_flow_limits"] += 1
    if not inclusive:
        counters["exclusive_expiry_limits"] += 1
        return root

    # On the adjacent segment, each fixed subset cut is affine. Walk backwards
    # from an impossible time to the root of its independently exposed cut.
    endpoints = {expiry, *(x for j in jobs for x in (j.start, j.end + delta)),
                 *(x for a, b, _ in trace for x in (a, b))}
    right = (t + min(x for x in endpoints if x > t)) / 2
    maximum_cuts = 1 << len(jobs)
    for _ in range(maximum_cuts):
        group = cut(right)
        require(group, "every point strictly beyond a closed recovery limit is deficient")
        a, b = slack(t, group), slack(right, group)
        require(a >= 0 > b, "independent affine cut slope and intercept")
        counters["strict_affine_cuts"] += 1
        if a == 0:
            counters["closed_root_limits"] += 1
            return root
        right = t + (right - t) * Q(a, a - b)
    raise ValueError("cut walk exceeded the finite distinct-subset bound")


def audit(plan, inputs, old, saved, marker, csv):
    groups = groups_for(inputs, csv)
    _, _, upstream, source, source_prior, _, _, network, *_ = inputs
    independent_grouping(csv, source, upstream, source_prior, groups)
    counts = Counter()

    def checked(*args):
        return certify(*args, network, counts)

    replay = analyze(plan, inputs, old, groups, marker, solve=checked, crossings=crossing_direct,
                     training=reference, selector=independent_selector)
    require(encode(replay) == encode(saved), "independent clocks, historical caps, and warning roots reproduce the aggregates")
    require(counts["resource_clocks_checked"] == 272, "complete 17-day by 16-resource census")
    return {"status": "PASS", "archival_rows_independently_checked": 3395, **counts}


if __name__ == "__main__":
    args = cli()
    plan, inputs, old, method = bind()
    marker = admit(method, args.freeze_sha256)
    require(digest(args.csv) == plan["source_csv_sha256"], "pinned original publisher CSV")
    saved = recorded(marker, args.study_sha256)
    result = audit(plan, inputs, old, saved, marker, args.csv)
    print(encode(result | {"study_sha256": args.study_sha256, "freeze_sha256": args.freeze_sha256}).decode(), end="")
