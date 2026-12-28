"""Independently check meter roles, thermal constraints, and each daily choice."""

import argparse
from collections import Counter
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import ceil, floor
import sys

from run_guard import ARMS, HERE, PARENT, bind, build_inputs, check_freeze, encode, load, need, sha

sys.path.insert(0, str(PARENT))
from audit_carry import active_breaks
sys.path.pop(0)


def meter_calendar(tool, meter, parser, raw):
    decoder = tool.module("verify_ev", tool.EV)
    grid = decoder.original(meter, raw)
    first, stop = parser.limit_dates(meter)
    counts, digest = [], sha256()
    for n in range((stop-first).days):
        start = first+timedelta(days=n)
        cells, status = [], Counter()
        for h in range(24):
            t = start+timedelta(hours=h)
            role, row = decoder.observed(grid, t)
            status[role] += 1
            cells.append(row)
            digest.update(encode([t.isoformat(), role, row]))
        counts.append((start.date().isoformat(), dict(status), None if None in cells else cells))
    return counts, digest.hexdigest()


def day_bounds(power, a, before):
    low, high = before
    track = [(Q(1), low)]
    b = low
    for h, p in enumerate(power, start=1):
        b += (1-a)*(p**2 - b)
        track.append((a**h, b))
    width = high-low
    edges = [Q(0), width, *active_breaks(track, width)]
    rights = [max(m*x+y for m, y in track) for x in edges]
    allowance = [min(v - (m*x+y) for v, x in zip(rights, edges, strict=True)) for m, y in track[1:]]
    return allowance, (b, b+a**24*width)


def during(power, delta, ratio, a, difference, allowance):
    for old, v, headroom in zip(power, delta, allowance, strict=True):
        new = old + ratio*v
        difference = a*difference + (1-a)*(new**2-old**2)
        if difference > headroom:
            return None
    return difference if difference <= 0 else None


def certify_electrical(job_method, ev, record, change, event, extra):
    slots = set()
    for box, energy, rate in job_method(ev, extra):
        need(not slots.intersection(box), "nonoverlapping sessions")
        slots.update(box)
        applied = [ev[h]+change[h] for h in box]
        need(sum(applied) == energy and all(0 <= x <= rate for x in applied), "exact AC service and charger rate")
    need(all(not s or h in slots for h, s in enumerate(change)), "no change outside a qualified session")
    for indices in (range(24), event, range(max(event)+1, 24)):
        need(max(record[h] + change[h] for h in indices) <= max(record[h] for h in indices), "observed envelope of gross electrical peaks")


def audit(plan, source, saved):
    inherited, (kit, _, _), parent = source
    data, event, digest = build_inputs(plan, source, meter_calendar)
    need(saved["runs"] == parent["runs"] and saved["source_hour_tape_sha256"] == digest, "same common opening intervals")
    axes = {f"{b}/{a}": (b,Q(a)) for b in ("gross", "grid_net") for a in inherited["retention_per_hour"]}
    jobs = kit[0].module("verify_ev", kit[0].EV).jobs
    ceiling = {r["first_day"]: r["opening_upper_kW2"] for r in saved["runs"]}
    grid = plan["blend_grid"]
    scale = inherited["reporting_scale_per_kW2"]
    stats = Counter({"candidate_electrical_checks": 0, "candidate_fraction_limits": 0, "thermal_days": 0, "endpoint_lanes": 0})
    opening = None
    charging = []
    for (day, status, power, options, ev), row in zip(data, saved["days"], strict=True):
        need(row["day"] == day and row["status"] == status, "complete calendar ledger")
        if power is None:
            need("arms" not in row, "no inference over missing days")
            opening = None
            continue
        if opening is None:
            opening = {k: (Q(0), Q(ceiling[day][b])) for k, (b, _) in axes.items()}
            imbalances = {arm: dict.fromkeys(axes, Q(0)) for arm in ARMS}
        heat = {}
        for k, (boundary, a) in axes.items():
            allowance, opening[k] = day_bounds(power[boundary], a, opening[k])
            heat[k] = power[boundary], a, allowance
        for c in options.values():
            certify_electrical(jobs, ev, power["gross"], c, event, inherited["additional_availability_h"])
            stats["candidate_electrical_checks"] += 1
        base = max(power["gross"][h] for h in event)
        if options:
            benchmark = base-max(power["gross"][h]+options["post_guarded"][h] for h in event)
            need(Q(row["post_guarded_reduction_kW"]) == benchmark, "same post-guarded reduction")
            charging.append(row)
        need(set(row["arms"]) == set(ARMS), "both requested policy arms")
        for arm, card in row["arms"].items():
            outcomes = {"recorded": (base, Q(0))}
            tails = {"recorded": {k: a**24*imbalances[arm][k] for k, (_, a) in axes.items()}}
            spec = card["best_candidates"]
            need(spec.keys() == options.keys(), "all options attempted")
            for tag, delta in options.items():
                upper, picked = (spec[tag][key] for key in ("upper_fraction_steps", "event_optimum_steps"))
                need(type(upper) is int and type(picked) is int and 0 <= picked <= upper <= grid, "integer fraction domain")

                def response(n):
                    ratio = Q(n, grid)
                    tail = {}
                    for k, (values, a, cap) in heat.items():
                        z = during(values, delta, ratio, a, imbalances[arm][k], cap)
                        if z is None:
                            return None
                        tail[k] = z
                    return tail

                def peak(n):
                    return max(power["gross"][h] + Q(n,grid)*delta[h] for h in event)

                if arm == "whole_schedules":
                    need(picked == upper and upper in (0, grid) and (response(grid) is not None) == (upper == grid),
                         "whole-schedule verdict")
                else:
                    need(response(upper) is not None and (upper == grid or response(upper+1) is None),
                         "largest feasible lattice fraction")
                    need((picked == 0 or peak(picked-1) > peak(picked)) and
                         (picked == upper or peak(picked+1) >= peak(picked)), "first least event peak")
                stats["candidate_fraction_limits"] += 1
                outcomes[tag] = peak(picked), sum(abs(v)*Q(picked,grid) for v in delta)/2
                if picked:
                    tails[tag] = response(picked)
                else:
                    tails[tag] = tails["recorded"]
            winner = min(outcomes, key=outcomes.get)
            steps = 0 if winner == "recorded" else spec[winner]["event_optimum_steps"]
            score = outcomes[winner]
            need((card["selected"], card["fraction_steps"], Q(card["peak_reduction_kW"]), Q(card["reassigned_kWh"])) ==
                 (winner, steps, base-score[0], score[1]), "best candidate and stable tie order")
            tail = tails[winner]
            need(tail is not None and all(x <= 0 for x in tail.values()), "actual day and terminal guard")
            need(card["closing_delta_scaled"] == {k: [floor(v*scale), ceil(v*scale)] for k, v in tail.items()}, "propagated closing difference")
            stats["endpoint_lanes"] += len(tail)
            imbalances[arm] = tail
        stats["thermal_days"] += 1

    post = [Q(row["post_guarded_reduction_kW"]) for row in charging]
    total = sum(post)
    expected = {"charging_days": len(charging), "post_guarded_mean_reduction_kW": total/len(charging),
                "post_guarded_positive_days": sum(x > 0 for x in post), "arms": {}}
    for arm in ARMS:
        arms = [r["arms"][arm] for r in charging]
        changes = [Q(r["peak_reduction_kW"]) for r in arms]
        expected["arms"][arm] = {"positive_days": sum(x > 0 for x in changes),
            "full_benefit_days": sum(x == y > 0 for x, y in zip(post, changes, strict=True)),
            "mean_reduction_kW": sum(changes)/len(changes), "fraction_of_post_guarded_reduction": sum(changes)/total,
            "reassigned_kWh": sum(Q(r["reassigned_kWh"]) for r in arms),
            "selected_counts": Counter(r["selected"] for r in arms),
            "selected_partial_days": sum(0 < r["fraction_steps"] < grid for r in arms)}
    need(json.loads(encode(expected)) == saved["summary"], "aggregate retained peak reduction and allocation")
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze-sha256", required=True)
    args = p.parse_args()
    plan = load(HERE / "protocol.json")
    pin = args.freeze_sha256
    check_freeze(plan, pin)
    source = bind(plan)
    path = HERE / "results/study.json"
    saved = load(path)
    need(load(path.with_name("first-attempt.json")) == {"exclusive": True, "freeze_sha256": pin}
         and (saved["study"], saved["freeze_sha256"]) == (plan["study"], pin), "pinned exclusive capture")
    counts = audit(plan, source, saved)
    print(json.dumps({"status": "PASS", "study_sha256": sha(path), **counts}))


if __name__ == "__main__":
    main()
