"""Audit outage guarantees by half-plane elimination and calendar exclusions."""

from collections import Counter
from itertools import combinations, product

from audit_backup import decode, project_hour
from audit_calendar import reconstructed
from audit_meter import encloses, union
from run_loss import require


def meet(first, second):
    intervals = []
    for (a, b, l, r), (x, y, p, q) in product(first, second):
        lo, left = max((a, l), (x, p))
        hi, closed = min((b, not r), (y, not q))
        if lo < hi or (lo == hi and not left and closed):
            intervals.append((lo, hi, left, not closed))
    return union(intervals)


def step(plant, i, after, chosen):
    return [project_hour(plant.retention, plant.top[i], plant.increments[i], after, k, after if chosen else None)
            for k in range(plant.target + 1)]


def causal(plant, slots):
    n = len(plant.increments)
    terminal = [[(*plant.terminal, False, False)] for _ in range(plant.target + 1)]
    intact = [None] * n + [terminal]
    risky = terminal
    for i in reversed(range(n)):
        if i in slots:
            open_channel = step(plant, i, risky, True)
            closed_channel = step(plant, i, intact[i + 1], False)
            risky = [meet(a, b) for a, b in zip(open_channel, closed_channel, strict=True)]
            intact[i] = step(plant, i, intact[i + 1], True)
        else:
            risky = step(plant, i, risky, False)
            intact[i] = step(plant, i, intact[i + 1], False)
    return intact, risky


def guaranteed(plant, vector):
    return max(k for k, band in enumerate(vector) if encloses(band, plant.opening))


def verify_optimum(plant_cases, all_hours, inherited, result, stats):
    active = {key: plant for key, plant in plant_cases.items() if plant.adaptive}
    ceilings = {key: guaranteed(plant, causal(plant, all_hours)[1]) for key, plant in active.items()}

    def fails(key, slots):
        plant = active[key]
        intact, outage = causal(plant, slots)
        return not encloses(intact[0][plant.target], plant.opening) or not encloses(outage[ceilings[key]], plant.opening)

    def admitted(slots):
        return not any(fails(key, slots) for key in active)

    prior = set(inherited["mandatory_hours"])
    found = {int(i): tuple(key) for i, key in result["new_mandatory_witnesses"].items()}
    require(found.keys() <= all_hours - prior and all(key in active for key in found.values()), "legal reservation witnesses")
    for i in sorted(all_hours - prior):
        reduced = all_hours - {i}
        if i in found:
            require(fails(found[i], reduced), "independent mandatory reservation exclusion")
        else:
            require(admitted(reduced), "complete mandatory reservation set")
        stats["full_calendar_single_slot_withdrawals"] += 1
    mandatory = prior.union(found)
    require(sorted(mandatory) == result["mandatory_hours"], "same mandatory reservations")
    proposed = result["minimum_slots"]
    lower = max(len(mandatory), inherited["minimum_slots"])
    require(lower <= proposed <= len(all_hours), "valid hardened calendar cardinality")
    if lower < proposed:
        for extra in combinations(sorted(all_hours - mandatory), proposed - len(mandatory) - 1):
            require(not admitted(mandatory.union(extra)), "no smaller common outage calendar")
            stats["smaller_calendars_excluded"] += 1
    attainable = []
    for extra in combinations(sorted(all_hours - mandatory), proposed - len(mandatory)):
        reserved = mandatory.union(extra)
        if admitted(reserved):
            attainable.append(sorted(reserved))
        stats["candidate_optima_checked"] += 1
    require(attainable and attainable == result["optimal_calendars"], "same complete optimum outage calendars")


def study_calendar(plant, slots):
    intact, current = causal(plant, slots)
    advance = intact[0]
    omitted = {}
    for i in sorted(slots):
        line = step(plant, i, intact[i + 1], False)
        for j in reversed(range(i)):
            line = step(plant, j, line, j in slots)
        omitted[str(i)] = guaranteed(plant, line)
        advance = [meet(a, b) for a, b in zip(advance, line, strict=True)]
    summary = {"reserved_hours": sorted(slots), "nominal_hours": guaranteed(plant, intact[0]),
               "before_command_hours": guaranteed(plant, current), "before_recovery_hours": guaranteed(plant, advance),
               "omission_hours_guaranteed": omitted}
    return summary, current, advance


def audit(plan, refs, earlier, local, backup, before, saved, marker):
    plants, n = reconstructed(refs, earlier, local, backup)
    require(all(saved[key] == v for key, v in marker.items()) and saved["recovery_hours"] == n, "pinned thermal outage study and horizon")
    keys = sorted(plants)
    cap_labels, meter_errors = plan["registered_cap_labels"], plan["meter_halfwidth_W"]
    require({k[1] for k in keys} == set(cap_labels) and {k[2] for k in keys} == set(meter_errors), "registered caps and meter error levels")
    hours = set(range(n))
    common = before["shared_across_all_cases"]
    hardened = saved["hardened_common_calendar"]
    counts = Counter()
    verify_optimum(plants, hours, common, hardened, counts)
    individual = {tuple(row["members"][0]): row["reserved_hours"] for row in before["case_calendars"]}
    for key, report in zip(keys, saved["cases"], strict=True):
        plant = plants[key]
        name, label, e = key
        require(tuple(report["case"]) == key and report["restriction_target_hours"] == plant.target, "same case and restricted-hour target")
        meter = causal(plant, set())[0][0]
        metered = guaranteed(plant, meter)
        require(meter == [decode(band) for band in report["after_command_opening_kWh_th"]] and
                metered == report["after_command_hours"] == backup["scenarios"][name][label]["cases"][e]["meter_only_restriction_hours"],
                "exact post-command and meter-only equality")
        calendar = {"individual": individual[key], "shared_cap": before["shared_by_cap_and_meter"][label][e]["reserved_hours"],
                    "shared_all": common["reserved_hours"], "hardened": hardened["optimal_calendars"][0], "every_hour": sorted(hours)}
        require(set(calendar) == set(report["calendars"]), "same registered outage calendars")
        cache = {}
        for label, slot_ids in calendar.items():
            key_slots = tuple(slot_ids)
            if key_slots not in cache:
                cache[key_slots] = study_calendar(plant, set(slot_ids))
                counts["distinct_case_calendars"] += 1
                counts["announced_slot_omissions"] += len(slot_ids)
            expected, current, advance = cache[key_slots]
            shown = report["calendars"][label]
            require(all(shown[field] == value for field, value in expected.items()) and expected["nominal_hours"] == plant.target,
                    "same exact outage guarantee in each calendar and notice mode")
            require(current == [decode(band) for band in shown["before_command_opening_kWh_th"]] and
                    advance == [decode(band) for band in shown["before_recovery_opening_kWh_th"]], "same exact outage opening bands")
            counts["case_calendars"] += 1
            counts["opening_entries_per_notice_comparison"] += len(current)
            counts["strict_advance_notice_entries"] += sum(a != b for a, b in zip(current, advance, strict=True))
        counts["cases"] += 1
    return {"status": "PASS", "counts": dict(counts)}
