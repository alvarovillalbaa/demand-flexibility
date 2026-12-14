"""Check selected pair supports using reachable-state convex polygons."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
import sys

from run_peak import HERE, MARKER, OUT, PARENT, build_panels, encode, inherited, load, marker, need, pinned, sha

sys.path.insert(0, str(PARENT))
from audit_hourly import check as audit_parent, meter_calendar
sys.path.pop(0)


def hull(vertices):
    points = sorted(set(vertices))
    if len(points) <= 1:
        return points

    def segment(ordered):
        chain = []
        for z in ordered:
            while len(chain) >= 2:
                x, y = chain[-2:]
                cross = (y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0])
                if cross > 0:
                    break
                chain.pop()
            chain.append(z)
        return chain[:-1]

    return segment(points) + segment(reversed(points))


def transform(vertices, rates, heat_a, heat_b):
    return hull((x if heat_a is None else heat_a + a * (x - heat_a),
                 y if heat_b is None else heat_b + a * (y - heat_b))
                for a in rates for x, y in vertices)


def all_prefix_hulls(base, alt, opening, rates):
    prefixes = [hull((z, z) for z in opening)]
    for a, b in zip(alt, base, strict=True):
        prefixes.append(transform(prefixes[-1], rates, a, b))
    return prefixes


def pair_support(base, alt, rates, prefixes, i, j):
    vertex = prefixes[min(i, j)]
    for k in range(min(i, j), max(i, j)):
        vertex = transform(vertex, rates, alt[k] if k < i else None, base[k] if k < j else None)
    return max(x - y for x, y in vertex)


def check_witness(record, base, alt, day_start, opening, rates):
    z = Q(record["common_opening_kW2"])
    code = record["endpoint_bits"]
    need(opening[0] <= z <= opening[1] and len(code) == len(base) and set(code) <= {"0", "1"},
         "admissible whole-run peak witness")
    runs = []
    for forcing in (alt, base):
        states = [z]
        for bit, heat in zip(code, forcing, strict=True):
            states.append(heat + rates[int(bit)] * (states[-1] - heat))
        runs.append(states)
    i, j = record["hours_from_run_start"]
    a, b = (max(values[day_start:]) for values in runs)
    need(all(type(t) is int and day_start <= t <= len(base) for t in (i, j)) and
         runs[0][i] == a == Q(record["alternative_peak_kW2"]) and
         runs[1][j] == b == Q(record["recorded_peak_kW2"]) and
         a - b == Q(record["gap_kW2"]), "both attained daily maxima")
    return a - b


def check_panel(saved, base, alt, day_start, opening, rates, depth, stats):
    cells = saved["cells"]
    bands = [tuple(map(Q, row["opening_kW2"])) for row in cells]
    boundaries = [opening[0] + (opening[1] - opening[0]) * Q(k, 2**depth) for k in range(2**depth + 1)]
    need(bool(bands) and (bands[0][0], bands[-1][1]) == opening and all(
        a in boundaries and b in boundaries and (a < b or opening[0] == opening[1]) for a, b in bands
    ) and all(b == c for (_, b), (c, _) in pairwise(bands)), "complete common-opening cover")
    hours = list(range(day_start, len(base)+1))
    lower, upper = [], []
    for interval, row in zip(bands, cells, strict=True):
        states = all_prefix_hulls(base, alt, interval, rates)
        constraints = row["comparators"]
        need([c["alternative_hour"] for c in constraints] == hours, "one comparator per alternative hour")
        bounds = []
        for c in constraints:
            i, j = c["alternative_hour"], c["recorded_hour"]
            need(type(j) is int and j in hours, "recorded comparator in day")
            bound = pair_support(base, alt, rates, states, i, j)
            need(bound == Q(c["pair_upper_kW2"]), "exact paired upper bound from polygon")
            bounds.append(bound)
            stats["paired_support_checks"] += 1
        upper.append(max(bounds))
        lower.append(check_witness(row["lower_witness"], base, alt, day_start, interval, rates))
        need(lower[-1] <= upper[-1] == Q(row["upper_kW2"]), "certified peak enclosure")
        stats["opening_cells"] += 1
    lo, hi = max(lower), max(upper)
    status = "certified_nonincrease" if hi <= 0 else ("refuted" if lo > 0 else "unresolved")
    need((lo, hi) == tuple(map(Q, saved["worst_peak_gap_kW2"])) and status == saved["status"],
         "combined peak enclosure and disposition")
    stats[status] += 1


def check(plan, pin, observed):
    lineage = inherited(plan)
    prior_plan, prior_pin, prior_study = lineage
    upstream = audit_parent(prior_plan, prior_pin, prior_study)
    tape, limits, panels, certified = build_panels(plan, lineage, meter_calendar)
    need(observed["study"] == plan["study"] and observed["freeze_sha256"] == pin and
         observed["tape_sha256"] == tape and tuple(map(Q, observed["retention"])) == limits and
         observed["inherited_certified_days"] == certified, "bound tape, band and inherited same-hour proofs")
    need(set(observed["peaks"]) == set(plan["pending_dates"]) and all(
        set(rows) == set(plan["boundaries"]) for rows in observed["peaks"].values()), "full panel roster")
    stats = Counter()
    for day, b, start, n, base, alternative, opening in panels:
        saved = observed["peaks"][day][b]
        need(saved["run_start"] == start and saved["day_start_hour"] == n, "inherited run memory")
        check_panel(saved, base, alternative, n, opening, limits, plan["opening_bisections"], stats)
    return {"status": "PASS", "counts": stats, "rechecked_parent_same_hour_certificates": len(certified),
            "rechecked_parent_daily_boundary_bounds": upstream["counts"]["sharp_daily_boundary_bounds"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    pin = args.freeze_sha256
    pinned(plan, pin)
    need(sha(OUT) == args.study_sha256 and MARKER.read_bytes() == encode(marker(pin)), "peak study and first capture pins")
    receipt = check(plan, pin, load(OUT))
    print(encode(receipt | {"study_sha256": args.study_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
