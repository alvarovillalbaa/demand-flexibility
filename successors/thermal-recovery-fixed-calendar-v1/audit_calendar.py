"""Verify fixed calendars by command elimination and explicit exclusions."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import combinations

from audit_backup import decode, project_hour
from audit_meter import encloses, limits
from audit_two import freeze_stock, inventory_upper, literal_hours
from run_calendar import load, require


@dataclass(frozen=True)
class Plant:
    retention: Q
    top: list
    increments: list
    terminal: tuple
    opening: Q
    target: int
    adaptive: int

    def bands(self, reserved):
        after = [[(*self.terminal, False, False)] for _ in range(self.target + 1)]
        for i in reversed(range(len(self.increments))):
            paid = after if i in reserved else None
            after = [project_hour(self.retention, self.top[i], self.increments[i], after, k, paid)
                     for k in range(self.target + 1)]
        return after[self.target]

    def feasible(self, reserved):
        return encloses(self.bands(reserved), self.opening)


def reconstructed(refs, earlier, local, before):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    start, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    traces = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    plants = {}
    for case in producer["cases"]:
        name = case["scenario_id"]
        store, full = literal_hours(case)
        rows = full[start:stop]
        base, treated = (traces[name, arm] for arm in ("baseline", "treatment"))
        baseline = [Q(row["electrical_kw"]) for row in base[start:stop]]
        opening = freeze_stock(treated[start - 1]["store_kwh"])
        terminal = tuple(map(Q, earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        top = inventory_upper(rows, store, terminal[1])
        for label, record in before["scenarios"][name].items():
            for e, prior in record["cases"].items():
                increments = limits(rows, baseline, store, Q(record["cap_kW"]), Q(e) / 1000)
                plants[name, label, e] = Plant(store.retention, top, increments, terminal, opening,
                                              prior["fresh_restriction_hours"], prior["minimum_backups"])
    return plants, stop - start


def check_group(record, keys, plants, mandatory, hours, counts, exclusions):
    require([tuple(key) for key in record["members"]] == keys, "complete calendar group membership")
    selected = record["reserved_hours"]
    possible = set(selected)
    required = set().union(*(mandatory[key] for key in keys))
    lower = max(plants[key].adaptive for key in keys)
    require(selected == sorted(possible) and possible <= hours and len(selected) == record["minimum_slots"],
            "same number of distinct legal calendar slots")
    require(required == set(record["mandatory_hours"]) and record["mandatory_hours"] == sorted(required)
            and lower == record["maximum_adaptive_minimum"], "audited adaptive and mandatory lower bounds")
    for key, reported in zip(keys, record["opening_bands_kWh_th"], strict=True):
        plant = plants[key]
        exact = plant.bands(possible)
        require(exact == decode(reported) and encloses(exact, plant.opening), "attained fixed calendar opening bands")
        counts["attainment_checks"] += 1
    size = len(selected)
    floor = max(lower, len(required))
    require(size >= floor, "calendar respects the adaptive and mandatory lower bounds")
    if size > floor:
        bounded = sorted(keys, key=lambda key: (-plants[key].adaptive, key))
        for extra in combinations(sorted(hours - required), size - 1 - len(required)):
            trial = required.union(extra)
            rejection = next((key for key in bounded if not plants[key].feasible(trial)), None)
            require(rejection is not None, "explicit exclusion of every smaller calendar with mandatory hours")
            counts["smaller_calendars_excluded"] += 1
            exclusions["/".join(rejection)] += 1
    counts["groups"] += 1


def audit(plan, refs, earlier, local, before, saved, marker):
    plants, n = reconstructed(refs, earlier, local, before)
    require(all(saved[key] == v for key, v in marker.items()) and saved["recovery_hours"] == n, "pinned calendar study and horizon")
    keys = sorted(plants)
    hours = set(range(n))
    counts, exclusions = Counter(), Counter()
    mandatory = {}
    for key, plant in plants.items():
        require(plant.feasible(hours), "feasibility with all reads available")
        mandatory[key] = {i for i in hours if not plant.feasible(hours - {i})}
        counts["single_slot_omissions"] += n
    for record, key in zip(saved["case_calendars"], keys, strict=True):
        check_group(record, [key], plants, mandatory, hours, counts, exclusions)
    shared = saved["shared_by_cap_and_meter"]
    require(set(shared) == set(plan["registered_cap_labels"]), "registered feeder caps")
    for label, group in shared.items():
        require(set(group) == set(plan["meter_halfwidth_W"]), "registered error levels")
        for e, record in group.items():
            check_group(record, [key for key in keys if key[1:] == (label, e)], plants, mandatory, hours, counts, exclusions)
    check_group(saved["shared_across_all_cases"], keys, plants, mandatory, hours, counts, exclusions)
    return {"status": "PASS", "counts": dict(counts), "smaller_calendar_first_exclusions_by_case": dict(exclusions)}
