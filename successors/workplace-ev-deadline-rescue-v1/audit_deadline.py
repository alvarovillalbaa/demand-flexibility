"""Check the continuous recovery roots against independently constructed flows."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise

from run_deadline import admit, analyze, bind, cli, digest, encode, groups_for, recorded, require
from audit_rescue import network_minimum
from audit_prefix import crossing_direct, independent_grouping, independent_selector, reference
from audit_online import energies
from deadlines import inverse_time


def independent_residuals(jobs, trace, cut):
    delivered = energies(trace, len(jobs), cut)
    require(all(0 <= ws <= j.energy_ws for j, ws in zip(jobs, delivered, strict=True)), "balanced prefix delivery by session")
    return [j._replace(start=max(cut, j.start), energy_ws=Q(j.energy_ws) - ws)
            for j, ws in zip(jobs, delivered, strict=True) if ws != j.energy_ws]


def flow(jobs, extension, cap, rate, network, counts):
    closing = sorted({clock for j in jobs for clock in (j.start, j.end + extension)})
    spans = tuple(pairwise(closing))
    first_slot = len(jobs) + 1
    sink = first_slot + len(spans)
    graph = network(sink + 1)
    for k, (a, b) in enumerate(spans, first_slot):
        graph.add(k, sink, cap * (b - a))
    allocations = []
    for i, job in enumerate(jobs, 1):
        graph.add(0, i, job.energy_ws)
        edges = []
        for k, (a, b) in enumerate(spans, first_slot):
            if job.start <= a and b <= job.end + extension:
                upper = (b - a) * rate
                edges.append((k, upper, graph.add(i, k, upper)))
        allocations.append(edges)
    total = sum(j.energy_ws for j in jobs)
    served, reachable = graph.maximize(0, sink, total)
    counts["deadline_flow_solves"] += 1
    if served == total:
        usage = Counter()
        for j, edges in zip(jobs, allocations, strict=True):
            require(all(0 <= arc[2] <= upper for _, upper, arc in edges)
                    and sum(upper - arc[2] for _, upper, arc in edges) == j.energy_ws, "witness supplies each residual inside its window")
            for k, upper, arc in edges:
                usage[k] += upper - arc[2]
        require(all(usage[k] <= (b - a) * cap for k, (a, b) in enumerate(spans, first_slot)), "witness respects the feeder cap")
        return None
    require(sink not in reachable, "proper deficient cut")
    selected = [j for i, j in enumerate(jobs, 1) if i in reachable]
    known_energy = sum(j.energy_ws for j in jobs if j not in selected)
    require(selected and served == known_energy + sweep(selected, extension, cap, rate) < total,
            "reachable subset attains the deficient min cut")
    return selected


def sweep(jobs, extension, cap, rate):
    transitions = Counter()
    for j in jobs:
        transitions[j.start] += 1
        transitions[j.end + extension] -= 1
    connected = energy = 0
    for t, next_clock in pairwise(sorted(transitions)):
        connected += transitions[t]
        energy += min(cap, connected * rate) * (next_clock - t)
    return energy


def certify(jobs, feeder, rate, maximum, network, counts):
    chosen = inverse_time(jobs, feeder, rate, maximum)
    cap = feeder if feeder is not None else rate * len(jobs)
    counts["deadline_minima_checked"] += 1
    if chosen is None:
        require(flow(jobs, maximum, cap, rate, network, counts), "deficient cut at recorded departure")
        counts["deadline_upper_exclusions"] += 1
        return None
    require(0 <= chosen <= maximum and flow(jobs, chosen, cap, rate, network, counts) is None, "exact attaining extension")
    counts["deadline_attaining_flows"] += 1
    if chosen > 0:
        before = max((x.start - y.end for x in jobs for y in jobs if 0 < x.start - y.end < chosen), default=Q(0))
        earlier = (before + chosen) / 2
        while earlier < chosen:
            deficient = flow(jobs, earlier, cap, rate, network, counts)
            require(deficient is not None, "strict deficit inside the immediately preceding affine segment")
            demand = sum(j.energy_ws for j in deficient)
            left, right = (sweep(deficient, t, cap, rate) for t in (earlier, chosen))
            require(left < demand <= right, "affine cut imposes a higher necessary extension")
            earlier += (chosen - earlier) * (demand - left) / (right - left)
            counts["deadline_strict_lower_cuts"] += 1
    return chosen


def audit(bound, marker, saved, csv_path):
    inputs = bound[1]
    _, _, upstream, source, prior, _, _, network, *_ = inputs
    groups = groups_for(inputs, csv_path)
    independent_grouping(csv_path, source, upstream, prior, groups)
    counts = Counter()

    def checked_time(*args):
        return certify(*args, network, counts)

    def checked_cap(*args):
        counts["fixed_extension_cap_arms"] += 1
        return network_minimum(*args, network, counts)

    checked = analyze(bound, groups, marker, time_solver=checked_time, feeder_solver=checked_cap,
                      crossings=crossing_direct, historical_cap=reference, selector=independent_selector,
                      residuals=independent_residuals)
    require(encode(saved) == encode(checked), "independently checked deadline and power inversions reproduce all aggregates")
    return {"status": "PASS", "archival_rows_independently_checked": 3395, **counts}


if __name__ == "__main__":
    args = cli()
    bound, freeze = bind()
    marker = admit(freeze, args.freeze_sha256)
    require(digest(args.csv) == freeze["source_csv_sha256"], "pinned original publisher CSV")
    result = audit(bound, marker, recorded(marker, args.study_sha256), args.csv)
    print(encode(result | {"study_sha256": args.study_sha256, "freeze_sha256": args.freeze_sha256}).decode(), end="")
