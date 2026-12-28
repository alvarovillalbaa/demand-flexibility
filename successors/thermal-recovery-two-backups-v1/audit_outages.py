"""Reconstruct the guarantees from admitted failure histories and projections."""

from collections import Counter
from functools import lru_cache
from itertools import combinations

from run_outages import require
from audit_backup import decode
from audit_calendar import reconstructed
from audit_loss import guaranteed, meet, step


def outage_patterns(slots):
    pairs = list(combinations(sorted(slots), 2))
    singles = {0, *(1 << i for i in slots)}
    return {
        "none": (0,),
        "one": tuple(sorted(singles)),
        "adjacent_two": tuple(sorted(singles | {(1 << i) | (1 << j) for i, j in pairs if j - i == 1})),
        "any_two": tuple(sorted(singles | {(1 << i) | (1 << j) for i, j in pairs})),
    }


def from_histories(plant, slots, counts):
    n = len(plant.increments)
    terminal = [[(*plant.terminal, False, False)] for _ in range(plant.target + 1)]

    @lru_cache(maxsize=None)
    def branch(i, patterns):
        if i == n:
            require(patterns == (0,), "every history ends at the terminal band")
            return terminal
        flag = 1 << i
        good = tuple(s for s in patterns if not s & flag)
        bad = tuple(s ^ flag for s in patterns if s & flag)
        children = []
        if good:
            children.append(step(plant, i, branch(i + 1, good), i in slots))
        if bad:
            require(i in slots, "outage mask addresses a booked reading only")
            children.append(step(plant, i, branch(i + 1, bad), False))
        counts["history_nodes"] += 1
        if len(children) == 1:
            return children[0]
        return [meet(a, b) for a, b in zip(*children, strict=True)]

    patterns = outage_patterns(slots)
    counts["failure_patterns"] += sum(map(len, patterns.values()))
    return {name: branch(0, masks) for name, masks in patterns.items()}


def audit(plan, refs, earlier, local, backup, before, saved, marker):
    plants, n = reconstructed(refs, earlier, local, backup)
    original = before["hardened_common_calendar"]
    old = {tuple(r["case"]): r for r in before["cases"]}
    mandatory = original["mandatory_hours"]
    require(len(plants) == 24 and set(plants) == set(old) and saved["recovery_hours"] == n
            and all(saved[k] == v for k, v in marker.items()), "verified two-outage study scope")
    require(saved["mandatory_hours"] == mandatory and original["optimal_calendars"] == [mandatory],
            "same mandatory prior calendar and lower bound")
    full = tuple(range(n))
    reference = {tuple(row["calendars"]["shared_all"]["reserved_hours"]) for row in old.values()}
    require(len(reference) == 1, "unique original no-outage shared calendar")
    short = reference.pop()
    require(saved["reference_calendars"] == {"previous_twenty": list(short), "previous_twenty_two": mandatory,
                                            "every_hour": list(full)}, "same original calendars")
    available = sorted(set(full) - set(mandatory))
    candidates = [tuple(sorted(set(mandatory) | set(extra))) for k in range(len(available) + 1)
                  for extra in combinations(available, k)]
    pool = sorted({short, *candidates}, key=lambda s: (len(s), s))
    require(saved["calendar_pool"] == [list(s) for s in pool], "every distinct reference and completion scored")
    counts = Counter()
    results = {}
    for key, row in zip(sorted(plants), saved["cases"], strict=True):
        plant = plants[key]
        require(tuple(row["case"]) == key, "same case order")
        results[key] = {}
        for slots, card in zip(pool, row["scores"], strict=True):
            vectors = from_histories(plant, frozenset(slots), counts)
            require(set(card["opening_kWh_th"]) == set(vectors) == set(plan["outage_modes"]),
                    "complete outage modes and opening sets")
            values = {mode: guaranteed(plant, vector) for mode, vector in vectors.items()}
            for mode, exact in vectors.items():
                require(exact == [decode(band) for band in card["opening_kWh_th"][mode]],
                        "independent failure histories reproduce each opening-stock band")
                counts["opening_intervals_checked"] += len(exact)
            require(card["guaranteed_hours"] == values, "independent exact restricted-hour guarantee")
            results[key][slots] = values
            counts["case_calendars"] += 1

    feasible = {name: [] for name in plan["calendar_objectives"]}
    for slots, trial in zip(candidates, saved["trials"], strict=True):
        require(trial["slots"] == list(slots) and set(trial["first_failed_case"]) == set(feasible),
                "every completion tested under all objectives")
        for name, modes in plan["calendar_objectives"].items():
            fails = [(key, mode, cards[slots][mode], cards[full][mode])
                     for key, cards in results.items() for mode in modes if cards[slots][mode] < cards[full][mode]]
            first = None
            if fails:
                key, mode, attained, target = fails[0]
                first = {"case": list(key), "mode": mode, "attained": attained, "target": target}
            else:
                feasible[name].append(slots)
            require(trial["first_failed_case"][name] == first, "independent calendar exclusion witness")
            counts["calendar_objective_trials"] += 1
    require(set(saved["optima"]) == set(feasible), "complete calendar objectives")
    for name, calendars in feasible.items():
        size = min(map(len, calendars))
        require(saved["optima"][name] == {"minimum_slots": size,
                                         "calendars": [list(s) for s in calendars if len(s) == size]},
                "independent exhaustive minimum calendar")
    return {"status": "PASS", "cases": len(plants), "counts": dict(counts)}
