"""Audit the joint recorded floor by scalar supports and chord certificates."""

import argparse
from fractions import Fraction as Q
from itertools import pairwise

from run_floor import HERE, MARKER, OUT, PARENT, encode, inputs, load, marker, meter_calendar, need, pinned, predecessor, sha

from audit_peak import check as audit_predecessor


def polygon_halfplanes(polygon, alt, base, opening, rates):
    need(len(polygon) >= 3 and len(set(polygon)) == len(polygon), "nondegenerate ordered polygon")
    halfplanes = []
    for (x, y), (u, v) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        a, b = v - y, x - u
        edge = a*x + b*y
        need(all(a*s + b*t < edge for s, t in polygon if (s, t) not in ((x, y), (u, v))),
             "strictly convex counterclockwise polygon")
        z = max((a + b) * f for f in opening)
        for power_a, power_b in zip(alt, base, strict=True):
            drift = a * power_a + b * power_b
            z = max(drift + r * (z - drift) for r in rates)
        need(z == edge, "exact reachable support at polygon edge")
        halfplanes.append((a, b, edge))
    return halfplanes


def floor_at(recorded, target, hour, opening, rates):
    current = opening
    for heat in recorded[target:hour]:
        current = min(heat + rate * (current - heat) for rate in rates)
    return current


def check_cells(polygon, halfplanes, rows, base, target, rates):
    intervals = [tuple(map(Q, row["recorded_state_kW2"])) for row in rows]
    low, high = min(y for _, y in polygon), max(y for _, y in polygon)
    need(bool(intervals) and intervals[0][0] == low and intervals[-1][1] == high and
         all(a < b for a, b in intervals) and all(b == a for (_, b), (a, _) in pairwise(intervals)),
         "closed cover of projected recorded states")
    largest = []
    for (a, b), row in zip(intervals, rows, strict=True):
        j = row["recorded_hour"]
        need(type(j) is int and target <= j <= len(base), "recorded comparator includes or follows target")
        first, last = (floor_at(base, target, j, z, rates) for z in (a, b))
        need((first, last) == tuple(map(Q, row["floor_at_faces_kW2"])), "exact future minimum at both faces")
        slope = (last - first)/(b-a)
        intercept = first - slope*a
        candidates = [x - slope*y - intercept for x, y in polygon if a <= y <= b]
        for y in (a, b):
            x = min((c - v*y)/u for u, v, c in halfplanes if u > 0)
            candidates.append(x - slope*y - intercept)
        mx = max(candidates)
        need(mx == Q(row["upper_kW2"]), "exact excess over the certified floor chord")
        largest.append(mx)
    return max(largest)


def check(plan, pin, observed):
    old = predecessor(plan)
    old_audit = audit_predecessor(*old)
    tape, rates, start, target, base, alt, opening, other, lower = inputs(plan, old, meter_calendar)
    need(observed["study"] == plan["study"] and observed["freeze_sha256"] == pin and
         observed["tape_sha256"] == tape and observed["run_start"] == start and
         observed["hour_since_run_start"] == target, "same target, band lineage and run")
    polygon = [tuple(map(Q, p)) for p in observed["polygon_A_B_kW2"]]
    lines = polygon_halfplanes(polygon, alt[:target], base[:target], opening, rates)
    cells = observed["floor_cells"]
    local = check_cells(polygon, lines, cells, base, target, rates)
    hi = max(other, local)
    need(Q(observed["target_hour_upper_kW2"]) == local and Q(observed["inherited_other_hour_upper_kW2"]) == other,
         "independent bounds for target and other hours")
    need(lower <= hi and (lower, hi) == tuple(map(Q, observed["worst_peak_gap_kW2"])) and
         observed["status"] == ("certified_nonincrease" if hi <= 0 else "unresolved"), "combined enclosure")
    return {"status": "PASS", "polygon_support_checks": len(lines), "floor_chord_checks": len(cells),
            "inherited_audit": old_audit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    pin = args.freeze_sha256
    pinned(plan, pin)
    need(sha(OUT) == args.study_sha256 and MARKER.read_bytes() == encode(marker(pin)), "floor study and marker pins")
    record = check(plan, pin, load(OUT))
    print(encode(record | {"study_sha256": args.study_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
