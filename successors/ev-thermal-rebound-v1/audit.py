"""Rebuild meter evidence and verify polynomial certificates independently."""

from collections import Counter
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
from math import comb, lcm
import json

from run import EV, HERE, bind, module


def check(test, message):
    if not test:
        raise ValueError(message)


def serial(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), default=str) + "\n").encode()


def periodic(power, a):
    source = [p ** 2 for p in power]
    if a == 1:
        return sum(source) / len(source)
    driven = Q(0)
    for x in source:
        driven = a * driven + (1 - a) * x
    initial = driven / (1 - a ** len(source))
    state = initial
    peaks = []
    for x in source:
        state += (1 - a) * (x - state)
        peaks.append(state)
    check(state == initial, "exact periodic recurrence closure")
    return max(peaks)


def rotate(end, powers):
    return tuple(reversed(powers[:end + 1])) + tuple(reversed(powers[end + 1:]))


def transform(all_powers, index, depth):
    size = len(all_powers[0])
    n = size - 1
    span = 1 << depth
    scale = lcm(*(comb(n, k) for k in range(size)))
    translated = [[comb(i, k) * index ** (i - k) * span ** (n - i) for i in range(k, size)]
                  for k in range(size)]
    basis = [[comb(j, k) * (scale // comb(n, k)) for k in range(j + 1)] for j in range(size)]
    result = []
    for p in all_powers:
        terms = [sum(x * y for x, y in zip(p[k:], a, strict=True)) for k, a in enumerate(translated)]
        result.append(tuple(sum(x * y for x, y in zip(terms[:i + 1], a, strict=True)) for i, a in enumerate(basis)))
    return result


def verify_leaves(before, after, leaves, cap):
    denom = lcm(*(p.denominator for p in before + after))
    a, b = (tuple(int((p ** 2) * denom ** 2) for p in row) for row in (before, after))
    f, g = ([rotate(i, p) for i in range(len(p))] for p in (a, b))
    end = Q(0)
    counts = Counter()
    for leaf in leaves:
        index, depth, role = leaf["index"], leaf["depth"], leaf["sign"]
        check(0 <= depth <= cap and Q(index, 1 << depth) == end, "partition covers the full rate domain")
        end = Q(index + 1, 1 << depth)
        counts[role] += 1
        if role == "unresolved":
            check(depth == cap, "unresolved only at registered depth")
            continue
        if role == "equal_set":
            check(set(f) == set(g), "identical endpoint sets")
            continue
        old, new = (transform(rows, index, depth) for rows in (f, g))
        j = leaf["witness_hour"]
        check(0 <= j < len(old), "hour witness in range")
        if role == "equal_witness":
            witness = old[j]
            check(witness in new, "shared peak endpoint")
            targets, strict = old + new, False
        else:
            check(role in {"lower", "higher"}, "exact sign certificate")
            witness, targets = (old[j], new) if role == "lower" else (new[j], old)
            strict = True
        for point in targets:
            difference = [x - y for x, y in zip(witness, point, strict=True)]
            check(min(difference) >= 0 and (not strict or any(difference)), "independent shifted-coordinate dominance")
    check(end == 1 and bool(leaves), "closed rate partition")
    return counts


def main():
    plan = json.loads((HERE / "protocol.json").read_bytes())
    reports = json.loads((HERE / "results/study.json").read_bytes())
    _, seed, source, hourly, parent = bind(plan)
    independent = module("verify_ev", EV)
    observed = independent.original(seed, hourly)
    start, end = source.limit_dates(seed)
    mask = sha256()
    event = seed["event_hours_utc"]
    axes = {"whole_day": range(24), "event": event, "post_event": range(max(event) + 1, 24)}
    stat = {}
    cases = leaf_count = anchor_count = 0
    calendar = Counter()
    for i, (record, prior) in enumerate(zip(reports["days"], parent["days"], strict=True)):
        check(i < (end - start).days, "calendar in scope")
        day = start + timedelta(days=i)
        label = day.date().isoformat()
        raw = []
        for h in range(24):
            t = day + timedelta(hours=h)
            tag, row = independent.observed(observed, t)
            mask.update(serial([t.isoformat(), tag, row]))
            raw.append(row)
        state = "unavailable" if None in raw else ("boundary_censored" if raw[0][-1] or raw[-1][-1]
                else "analyzed" if any(r[-1] for r in raw) else "no_charge")
        check(label == record["day"] == prior["day"] and state == record["status"] == prior["status"],
              "independent day role")
        calendar[state] += 1
        if state != "analyzed":
            continue
        gross = [i + v - e for i, e, v, _ in raw]
        net = [i - e for i, e, _, _ in raw]
        ev = [r[-1] for r in raw]
        for ext in map(str, plan["extensions_h"]):
            role = record["extensions"][ext]
            logged = prior["extensions"][ext]["post_guarded"]
            delivered = list(map(Q, logged["schedule_kWh"]))
            eligible = set()
            for slots, energy, rate in independent.jobs(ev, int(ext)):
                check(sum(delivered[t] for t in slots) == energy
                      and all(0 <= delivered[t] <= rate for t in slots), "independent session energy and power")
                eligible.update(slots)
            check(all(v == 0 for t, v in enumerate(delivered) if t not in eligible), "observed service windows")
            offset = [s - e for s, e in zip(delivered, ev, strict=True)]
            load = [q + d for q, d in zip(gross, offset, strict=True)]
            powers = {"gross": (gross, load), "grid_net": (net, [n + d for n, d in zip(net, offset, strict=True)])}
            peaks = {key: [max(gross[t] for t in ids), max(load[t] for t in ids)] for key, ids in axes.items()}
            check(json.loads(serial(peaks)) == role["gross_peaks_kW"]
                  and all(b <= a for a, b in peaks.values()), "retained electrical peak limits")
            for boundary, (before, after) in powers.items():
                data = role["proxies"][boundary]
                check(sum(before) == sum(after), "same net or gross energy")
                paths = verify_leaves(before, after, data["leaves"], plan["maximum_dyadic_depth"])
                leaf_count += sum(paths.values())
                cases += 1
                deviations = {}
                for point in plan["anchor_retention_per_hour"]:
                    a, b = (periodic(z, Q(point)) for z in (before, after))
                    deviations[point] = b - a
                    check(data["anchors"][point] == json.loads(serial({
                        "recorded_peak_kW2": a, "shifted_peak_kW2": b, "change_kW2": b - a})), "every anchor by recurrence")
                    anchor_count += 1
                raised = paths["higher"] or any(d > 0 for d in deviations.values())
                status = "raised" if raised else "unresolved" if paths["unresolved"] else "certified_nonincrease"
                high_peak = max(map(abs, after)) > max(map(abs, before))
                check((status, high_peak) == (data["status"], data["electrical_peak_increased"]),
                      "thermal vs electrical classification")
                stats = stat.setdefault((ext, boundary), {
                    "status_counts": Counter(), "raised_without_electrical_peak_increase": 0, "unresolved_leaves": 0,
                    "anchor_signs": {k: Counter() for k in plan["anchor_retention_per_hour"]},
                    "maximum_pos_at_three_quarters": None})
                stats["status_counts"][status] += 1
                stats["raised_without_electrical_peak_increase"] += bool(raised and not high_peak)
                stats["unresolved_leaves"] += paths["unresolved"]
                for point, delta in deviations.items():
                    stats["anchor_signs"][point]["lower" if delta < 0 else "higher" if delta > 0 else "equal"] += 1
                delta = deviations["3/4"]
                old = stats["maximum_pos_at_three_quarters"]
                if delta > 0 and (old is None or delta > old["change_kW2"]):
                    stats["maximum_pos_at_three_quarters"] = {"day": label, "change_kW2": delta,
                        "gross_peaks_kW": peaks, "thermal": data["anchors"]["3/4"]}
    check(sum(calendar.values()) == (end - start).days and calendar == reports["day_status_counts"]
          and mask.hexdigest() == reports["source_hour_tape_sha256"], "complete reconstructed meter tape and admissions")
    for (ext, boundary), summary in stat.items():
        check(json.loads(serial(summary)) == reports["summaries"][ext][boundary], "independent summary")
    print(json.dumps({"status": "PASS", "scheduled_thermal_comparisons": cases,
                      "interval_certificates_checked": leaf_count, "periodic_anchors_checked": anchor_count}))


if __name__ == "__main__":
    main()
