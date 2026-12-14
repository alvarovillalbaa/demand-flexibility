"""Independently check hourly upper bounds and their endpoint witnesses."""

import argparse
from collections import Counter
from fractions import Fraction as Q
import sys

from run_hourly import HERE, MARKER, OUT, PARENT, POLICIES, encode, inputs, load, marker, need, pinned, sha

sys.path.insert(0, str(PARENT))
from audit_retention import certify_electrical, meter_calendar
sys.path.pop(0)

BOUNDARIES = ("gross", "grid_net")


def direct_upper(opening, differences, limits):
    states = [opening]
    for forcing in differences:
        states.append(max(forcing + a * (states[-1] - forcing) for a in limits))
    return states


def weights(opening, differences, limits, code):
    need(len(code) == len(differences) and set(code) <= {"0", "1"}, "endpoint witness code")
    remainder = Q(1)
    value = Q(0)
    for forcing, bit in zip(reversed(differences), reversed(code), strict=True):
        a = limits[int(bit)]
        value += remainder * (1 - a) * forcing
        remainder *= a
    return value + remainder * opening


def verify_day(before, forcing, limits, saved):
    states = direct_upper(before, forcing, limits)
    reported = Q(saved["closing_delta_kW2"])
    need(states[-1] == reported == weights(before, forcing, limits, saved["endpoints"]), "sharp upper closing")
    need(saved["all_hourly_differences_nonpositive"] is (max(states) <= 0), "same-hour peak certificate")
    return reported


def check_radius(spec, record, history):
    center = Q(spec["center"])
    grid, cap = spec["divisions"], spec["maximum_steps"]
    lo, hi = record["pass_steps"], record["fail_steps"]
    need(type(lo) is int and 0 <= lo <= cap and hi == (lo + 1 if lo < cap else None), "radius grid enclosure")

    def check(n):
        r = Q(n, grid)
        limits = (center - r, center + r)
        ends, forcing = {}, {}
        for line in history:
            if line is None:
                ends, forcing = {}, {}
                continue
            day, entries = line
            for b in BOUNDARIES:
                ends[b] = direct_upper(ends.get(b, Q(0)), entries[b], limits)[-1]
                forcing.setdefault(b, []).extend(entries[b])
                if ends[b] > 0:
                    return day, b, forcing[b], limits, ends[b]
        return None

    need(check(lo) is None, "lower radius certifies full cohort")
    witness = record["first_failure"]
    if hi is None:
        need(witness is None, "radius domain ceiling reached")
        return
    result = check(hi)
    need(result is not None, "upper radius is refuted")
    day, boundary, forcing, limits, observed = result
    need((witness["day"], witness["boundary"]) == (day, boundary) and
         weights(Q(0), forcing, limits, witness["endpoints_since_reset"]) == observed > 0,
         "attained first failure at upper radius")


def check(plan, pin, saved):
    data, event, tape, prior, grid, source = inputs(plan, meter_calendar)
    inherited, (kit, _, _), _ = source
    jobs = kit[0].module("verify_ev", kit[0].EV).jobs
    need(saved["study"] == plan["study"] and saved["freeze_sha256"] == pin and
         saved["source_hour_tape_sha256"] == tape and saved["blend_grid"] == grid, "study lineage")
    bands = {tag: tuple(map(Q, pair)) for tag, pair in plan["bands"].items()}
    counts = Counter()
    totals = Counter()
    prior_end = {}
    history = []
    reference = Q(0)
    for line, old, day in zip(data, prior["days"], saved["days"], strict=True):
        date, status, power, options, ev = line
        need((date, status) == (day["day"], day["status"]) == (old["day"], old["status"]), "calendar role")
        counts["calendar_roles"] += 1
        if power is None:
            need(set(day) == {"day", "status"}, "no inference on an unavailable day")
            prior_end = {}
            history.append(None)
            continue
        if not prior_end:
            counts["complete_runs"] += 1
        counts["complete_days"] += 1
        if status == "analyzed":
            ref = max(power["gross"][h] for h in event) - max(
                power["gross"][h] + options["post_guarded"][h] for h in event)
            need(ref == Q(day["reference_reduction_kW"]), "same electrical comparator")
            reference += ref
            counts["analyzed_charging_days"] += 1
        else:
            need("reference_reduction_kW" not in day, "no charging denominator addition")
        need(set(day["policies"]) == set(POLICIES), "complete policy roster")
        for name, card in day["policies"].items():
            repair = name == "hourly_repair"
            origin = old["policies"]["partial_schedules" if repair else name]
            steps, cap, selected = card["steps"], origin["fraction_steps"], origin["selected_direction"]
            need(type(steps) is int and 0 <= steps <= cap and (repair or steps == cap) and
                 card["selected_direction"] == selected and set(card["bands"]) == set(bands),
                 "same inherited lattice and direction")
            ray = options[selected] if cap else (0,) * 24

            def shifts(n):
                return [Q(n, grid) * x for x in ray]

            def heating(change):
                return {b: [x * (x + 2 * v) for x, v in zip(change, power[b], strict=True)]
                        for b in BOUNDARIES}

            change = shifts(steps)
            if any(change):
                certify_electrical(jobs, ev, power["gross"], change, event, inherited["additional_availability_h"])
                counts["changed_profile_electrical_checks"] += 1
            relief = max(power["gross"][h] for h in event) - max(power["gross"][h] + change[h] for h in event)
            need(relief == Q(card["event_reduction_kW"]), "observed electric service comparison")
            totals[name, "relief"] += relief
            totals[name, "positive"] += relief > 0
            forcing = heating(change)
            if name == plan["radius"]["policy"]:
                history.append((date, forcing))
            if repair:
                need(card["ceiling"] == cap and (card["first_rejected"] is None) == (steps == cap),
                     "exact immediate lattice successor")
                if steps < cap:
                    trial = heating(shifts(steps + 1))
                    refused = [verify_day(prior_end.get((name, "bounded_hourly", b), Q(0)), trial[b],
                                          bands["bounded_hourly"], card["first_rejected"][b]) for b in BOUNDARIES]
                    need(max(refused) > 0, "next step actually fails closing")
                    counts["refuted_successor_fractions"] += 1
            for tag, limits in bands.items():
                row = card["bands"][tag]
                need(set(row) == set(BOUNDARIES), "complete power boundary roster")
                for b in BOUNDARIES:
                    key = (name, tag, b)
                    prior_end[key] = verify_day(prior_end.get(key, Q(0)), forcing[b], limits, row[b])
                    counts["sharp_daily_boundary_bounds"] += 1
                refuted = any(prior_end[name, tag, b] > 0 for b in BOUNDARIES)
                need(not (repair and tag == "bounded_hourly" and refuted), "repair closes under primary band")
                totals[name, tag, "refuted"] += refuted
                totals[name, tag, "peak"] += all(v["all_hourly_differences_nonpositive"] for v in row.values())
    need(set(saved["summary"]) == set(POLICIES), "summary policy roster")
    for name, card in saved["summary"].items():
        need(Q(card["event_reduction_mean_kW"]) == totals[name, "relief"] / counts["analyzed_charging_days"] and
             Q(card["reference_fraction"]) == totals[name, "relief"] / reference and
             card["positive_electrical_days"] == totals[name, "positive"] and set(card["bands"]) == set(bands),
             "electrical summary and retention bands")
        for tag, row in card["bands"].items():
            need(row == {"closing_refuted_days": totals[name, tag, "refuted"],
                         "peak_certified_by_same_hour_days": totals[name, tag, "peak"]}, "all daily thermal counts")
    check_radius(plan["radius"], saved["radius"], history)
    return {"status": "PASS", "counts": counts, "independent_meter_projection": True, "radius_verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--study-sha256", required=True)
    args = parser.parse_args()
    pin = args.freeze_sha256
    plan = load(HERE / "protocol.json")
    pinned(plan, pin)
    need(sha(OUT) == args.study_sha256 and MARKER.read_bytes() == encode(marker(pin)), "study and marker pins")
    receipt = check(plan, pin, load(OUT))
    print(encode(receipt | {"study_sha256": args.study_sha256}).decode(), end="")


if __name__ == "__main__":
    main()
