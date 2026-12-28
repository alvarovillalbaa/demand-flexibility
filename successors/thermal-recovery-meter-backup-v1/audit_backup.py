"""Audit the backup budgets with command elimination and literal plant replay."""

from collections import Counter
from fractions import Fraction as Q
from itertools import product

from audit_meter import encloses, limits, project, union, viable
from audit_two import freeze_stock, inventory_upper, literal_hours, replay_full, tail_commands
from run_backup import load, require


def project_hour(retention, top, bounds, exact, remaining, paid=None):
    floor, clip, high, cut = bounds
    box = [(-1, 0, Q(0), False), (1, 0, top, False), (0, -1, -floor, False)]
    common_cap = (0, 1, clip if remaining else high, False)
    bands = []
    for lo, hi, left, right in exact[remaining]:
        normal = [(retention, 1, hi, right), (-retention, -1, -lo, left)]
        bands.append(project(box + normal + [common_cap]))
    if remaining:
        alternatives = [(cut, high, exact)]
        if paid is not None:
            alternatives.append((clip, min(cut, high), paid))
        for lower, upper, after in alternatives:
            if lower >= upper:
                continue
            command = [(0, -1, -lower, True), (0, 1, upper, False)]
            for (lo, hi, left, right), (a, b, l, r) in product(after[remaining], after[remaining - 1]):
                children = [(retention, 1, hi, right), (-retention, -1, -lo, left),
                            (retention, 0, b - clip, r), (-retention, 0, clip - a, l)]
                bands.append(project(box + command + children))
    return union(bands)


def paid_layer(store, top, increments, maximum, previous):
    table = [None] * len(increments) + [previous[-1]]
    for i in reversed(range(len(increments))):
        table[i] = [project_hour(store.retention, top[i], increments[i], table[i + 1], k, previous[i + 1])
                    for k in range(maximum + 1)]
    return table


def fixed_slot(store, top, increments, maximum, base, slot):
    table = base[slot + 1]
    for i in reversed(range(slot + 1)):
        paid = table if i == slot else None
        table = [project_hour(store.retention, top[i], increments[i], table, k, paid)
                 for k in range(maximum + 1)]
    return table[maximum]


def decode(band):
    return [(Q(lo), Q(hi), left, right) for lo, hi, left, right in band]


def verify_witness(example, rows, store, baseline, cap, error, increments, layers, opening, maximum, minimum):
    restricted = set(example["restricted_hours"])
    stock = list(map(Q, example["path"]["store_path_kWh_th"]))
    power = list(map(Q, example["path"]["electrical_path_kW"]))
    remaining, backups = maximum, minimum
    require(len(stock) == len(rows) + 1 and stock[0] == opening, "pinned witness stock path")
    for i, (h, bounds, record, shown_power) in enumerate(zip(rows, increments, example["trace"], power, strict=True)):
        floor, clip, high, _ = bounds
        command = Q(record["command_increment_kWh_th"])
        require(floor <= command <= high and record["restrictions_before"] == remaining
                and record["backups_before"] == backups, "legal command and remaining witness budgets")
        outcomes = {command, min(clip, command)} if remaining else {command}
        report = Q(record["meter_report_kW"])
        after = {}
        for increment in outcomes:
            heat = h.heat + (increment / store.charge_eff if increment >= 0 else increment * store.discharge_eff)
            draw = store.active + heat / h.cop if heat else store.idle
            if abs(draw - report) <= error:
                after[increment] = draw
        actual = min(clip, command) if i in restricted else command
        capped = min(cap, baseline[i]) if i in restricted else cap
        require(actual in after and after[actual] == shown_power <= capped, "literal metered power satisfies the physical cap")
        observed = record["backup_stock_kWh_th"]
        closing = store.retention * stock[i] + actual
        if len(after) > 1:
            require(observed is not None and Q(observed) == closing, "ambiguous power report requires one exact backup")
            backups -= 1
        else:
            require(observed is None, "uniquely decoded report uses no backup")
        remaining -= actual < command
        require(min(remaining, backups) >= 0 and stock[i + 1] == closing
                and encloses(layers[backups][i + 1][remaining], closing), "audited witness continuation")
    require(example["backup_reads_used"] == minimum - backups, "audited witness backup count")


def audit(plan, refs, earlier, local, before, saved, marker):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    original = {case["scenario_id"]: case for case in plain["cases"]}
    start, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    n = stop - start
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    require(all(saved[key] == v for key, v in marker.items()) and saved["scenarios"].keys() == original.keys()
            and saved["recovery_hours"] == n, "registered study, scenarios and recovery duration")
    counts = Counter()
    worst_power, worst_stock = 0.0, 0.0
    for case in producer["cases"]:
        name = case["scenario_id"]
        store, full = literal_hours(case)
        rows = full[start:stop]
        base, treated = (programs[name, arm] for arm in ("baseline", "treatment"))
        baseline = [Q(row["electrical_kw"]) for row in base[start:stop]]
        opening = freeze_stock(treated[start - 1]["store_kwh"])
        terminal = tuple(map(Q, earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        top = inventory_upper(rows, store, terminal[1])
        base_program, treatment, _ = original[name]["programs"]
        require(set(saved["scenarios"][name]) == set(plan["registered_cap_labels"]), "registered feed caps")
        for label, recorded in saved["scenarios"][name].items():
            reference = before["scenarios"][name][label]
            cap = Q(recorded["cap_kW"])
            maximum = reference["fresh_maximum_restrictions"]
            require(cap == Q(reference["cap_kW"]) and set(recorded["cases"]) == set(plan["meter_halfwidth_W"]),
                    "pinned feeder cap and meter errors")
            for error_W, result in recorded["cases"].items():
                error = Q(error_W) / 1000
                minimum = result["minimum_backups"]
                require(result["fresh_restriction_hours"] == maximum and isinstance(minimum, int)
                        and 0 <= minimum <= min(n, plan["stock_read_cap"]), "pinned guarantee and finite backup threshold")
                increments = limits(rows, baseline, store, cap, error)
                base_table = viable(rows, baseline, store, terminal, top, cap, error, maximum)
                credit = max(k for k, band in enumerate(base_table[0]) if encloses(band, opening))
                require(credit == result["meter_only_restriction_hours"] == reference["probes"][str(error)]["maximum_restrictions"],
                        "pinned meter-only guarantee independently recovered")
                layers = [base_table]
                for _ in range(minimum):
                    layers.append(paid_layer(store, top, increments, maximum, layers[-1]))
                opening_bands = [layer[0][maximum] for layer in layers]
                require(opening_bands == [decode(band) for band in result["adaptive_opening_by_backup_budget_kWh_th"]]
                        and [encloses(band, opening) for band in opening_bands] == [False] * minimum + [True],
                        "minimal adaptive backup budget and opening bands")
                fixed = result["one_fixed_slot_opening_kWh_th"]
                if minimum == 1:
                    audited = [fixed_slot(store, top, increments, maximum, base_table, slot) for slot in range(n)]
                    require(audited == [decode(band) for band in fixed], "all fixed single-slot opening bands")
                    slots = [slot for slot, band in enumerate(audited) if encloses(band, opening)]
                    counts["fixed_slot_opening_bands"] += n
                else:
                    require(fixed is None, "single-slot classification by inclusion")
                    slots = [] if minimum else list(range(n))
                require(slots == result["viable_single_fixed_slots"], "single-slot eligibility")
                expected_tapes = [list(range(maximum)), list(range(n - maximum, n))]
                for example, tape in zip(result["sample_policies"], expected_tapes, strict=True):
                    require(example["restricted_hours"] == tape, "registered restriction tape")
                    verify_witness(example, rows, store, baseline, cap, error, increments, layers, opening, maximum, minimum)
                    closing = Q(example["path"]["store_path_kWh_th"][-1])
                    tail, final = tail_commands(case, full, store, base_program["actions"], stop, closing)
                    require(final == Q(case["scenario"]["terminal_store_kwh"]), "remaining plant continuation closes inventory")
                    continued = base_program | {"actions": base_program["actions"][:stop] + tail}
                    p, s = replay_full(original[name], full, treatment, continued, example["path"], start, stop,
                                       plain["protocol"]["tolerances"])
                    worst_power, worst_stock = max(p, worst_power), max(s, worst_stock)
                    counts["full_plant_trajectories"] += 1
                    counts["witness_backup_reads"] += example["backup_reads_used"]
                counts["cases"] += 1
                counts["adaptive_opening_bands"] += len(layers)
    return {"status": "PASS", "counts": dict(counts), "maximum_power_error_kW": worst_power,
            "maximum_stock_error_kWh_th": worst_stock}
