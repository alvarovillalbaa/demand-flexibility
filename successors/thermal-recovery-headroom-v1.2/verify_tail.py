"""Verify the frozen recovery-band result with state-dependent late dispatch."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BAND = HERE.with_name("thermal-recovery-headroom-v1.1")
FAILURE = HERE.parents[1] / "docs/results/2026/12-02/thermal-recovery-headroom-band-audit-failure.json"
sys.path.insert(0, str(BAND))
from run_band import bind, claim, encode, file_hash, load, require
from audit_headroom import (cut_slack, delta, freeze_stock, inventory_upper,
                            literal_hours, replay_full, weighted_requirements)


def tail_commands(case, rows, store, actions, start, stock):
    scenario = case["scenario"]
    heat_to_flow = Q("4.18") * (Q(scenario["supply_c"]) - Q(scenario["return_c"]))
    discharge_limit = Q(case["plant"]["storage_power_kw"])
    commands = []
    for row, original in zip(rows[start:], actions[start:], strict=True):
        kept = store.retention * stock
        discharge = min(kept * store.discharge_eff, discharge_limit, row.heat)
        stock = kept - discharge / store.discharge_eff
        heat = row.heat - discharge
        require(0 <= stock <= store.capacity and row.power_floor <= heat <= row.power_ceiling,
                "late stock and heat limits")
        commands.append(original | {"heat_kw": float(heat), "backup_kw": 0.0, "charge_kw": 0.0,
                                    "discharge_kw": float(discharge), "flow_kg_s": float(heat / heat_to_flow)})
    return commands, stock


def audit(plan, refs, old, result):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    plain = load(refs["EN-04"])
    producer = {x["scenario_id"]: x for x in plain["cases"]}
    end, stop = (source["protocol"][k] for k in ("event_end_hour", "recovery_end_hour"))
    tolerance = plain["protocol"]["tolerances"]
    epsilon = Q(source["protocol"]["tolerances"][plan["terminal_tolerance_field"]])
    require(epsilon == Q(result["terminal_tolerance_kWh_th"]) == Q("0.000001")
            and (end, stop) == (result["event_end_hour"], result["recovery_end_hour"]),
            "registered recovery window and terminal tolerance")
    programs = {(p["scenario_id"], p["arm_id"]): p["response"]["trace"] for p in archive["programs"]}
    counts = Counter()
    common = {str(x): stop-end for x in plan["extra_cap_W"]}
    worst_power_error = worst_stock_error = 0.0
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = result["scenarios"][tag]
        store, full_rows = literal_hours(case)
        rows = full_rows[end:stop]
        b, t = (programs[tag, k] for k in ("baseline", "treatment"))
        start = freeze_stock(t[end-1]["store_kwh"])
        raw = Q(b[stop-1]["store_kwh"])
        low, high = max(Q(0), raw-epsilon), min(store.capacity, raw+epsilon)
        upper = inventory_upper(rows, store, high)
        baseline = [Q(x["electrical_kw"]) for x in b[end:stop]]
        local = [store.active+h.power_floor/h.cop if h.power_floor else store.idle for h in rows]
        top = max(store.active+h.power_ceiling/h.cop for h in rows)
        require(list(map(Q, row["accepted_terminal_band_kWh_th"])) == [low, high]
                and Q(row["plant_peak_kW"]) == top and min(upper) >= 0 and start <= upper[0]
                and all(a <= p for a, p in zip(local, baseline, strict=True)), "literal recovery constraints")
        original = producer[tag]
        base_program, treatment, _ = original["programs"]
        late_band = [tail_commands(case, full_rows, store, base_program["actions"], stop, x)[1] for x in (low, high)]
        terminal = Q(case["scenario"]["terminal_store_kwh"])
        require(late_band == [terminal, terminal], "every deadline-band start reaches exact end-of-day stock")
        counts["tail_band_endpoints_checked"] += 2
        nominal = Q(old["scenarios"][tag]["cases"][0]["minimum_peak_kW"])
        admitted = []
        prior = Q(0)
        for k, card in zip(plan["loss_budgets_hours"], row["cases"], strict=True):
            require(k == card["allowed_locked_hours"], "complete ordered restriction budgets")
            cert, value = card["certificate"], card["minimum_peak_kW"]
            if value is None:
                require(cert["kind"] == "stock_interval" and not card["plant_witnesses"]
                        and cut_slack(rows, baseline, store, top, start, upper, low, cert, k) < 0,
                        "one adverse placement excludes full equipment power")
                prior = top+1
                counts["full_plant_exclusions"] += 1
                continue
            cap = Q(value)
            require(max(prior, *local) <= cap <= top, "ordered equipment-feasible minima")
            prior = cap
            admitted.append((k, cap))
            for i, room in enumerate(upper[:-1]):
                bound = weighted_requirements(rows, baseline, store, cap, k, low, i)
                require(bound <= (start if i == 0 else room), "all adverse placement stock constraints")
                counts["robust_interval_cuts_checked"] += len(rows)-i
            if cert["kind"] == "local_power":
                require(local[cert["hour"]] == cap, "literal equipment lower bound")
            else:
                probe = Q(cert["lower_probe_kW"])
                require(cert["kind"] == "stock_interval" and max(local) <= probe < cap
                        and cut_slack(rows, baseline, store, probe, start, upper, low, cert, k) < 0
                        and cut_slack(rows, baseline, store, cap, start, upper, low, cert, k) == 0,
                        "necessary tight cut with a lower rejection")
                for j in range(cert["start"], cert["stop"]):
                    h = rows[j]
                    knees = {store.active, store.active+h.heat/h.cop, store.active+h.power_ceiling/h.cop}
                    if j in cert["locked_hours"]:
                        knees = {baseline[j], *(x for x in knees if x <= baseline[j])}
                    require(not any(probe < x < cap for x in knees), "necessary cut is affine at the optimum")
            tapes = sorted({tuple(range(k)), tuple(range(len(rows)-k, len(rows))), tuple(cert.get("locked_hours", []))})
            witnesses = card["plant_witnesses"]
            require([tuple(w["lock_hours"]) for w in witnesses] == (tapes if k in plan["plant_witness_budgets_hours"] else []),
                    "registered full-horizon witness tapes")
            for w in witnesses:
                path = w["path"]
                stock, heat, power = (list(map(Q, path[n])) for n in
                                      ("store_path_kWh_th", "produced_heat_kW", "electrical_path_kW"))
                require(stock[0] == start and low <= stock[-1] <= high, "literal deadline-band witness")
                remaining = k
                for i, ((a, c), q, p, h) in enumerate(zip(pairwise(stock), heat, power, rows, strict=True)):
                    locked = i in w["lock_hours"]
                    remaining -= locked
                    floor = weighted_requirements(rows, baseline, store, cap, remaining, low, i+1) if i+1 < len(rows) else low
                    minimum = a*store.retention+delta(h.power_floor, h.heat, store.charge_eff, store.discharge_eff)
                    require(remaining >= 0 and 0 <= c <= upper[i+1] and h.power_floor <= q <= h.power_ceiling
                            and p == (store.active+q/h.cop if q else store.idle)
                            and p <= (min(cap, baseline[i]) if locked else cap)
                            and c == a*store.retention+delta(q, h.heat, store.charge_eff, store.discharge_eff)
                            == max(floor, minimum), "literal causal recovery command and inventory")
                late, final = tail_commands(case, full_rows, store, base_program["actions"], stop, stock[-1])
                require(final == terminal, "witness continuation reaches end-of-day target")
                continued = base_program | {"actions": base_program["actions"][:stop]+late}
                power_err, stock_err = replay_full(original, full_rows, treatment, continued, path, end, stop, tolerance)
                worst_power_error = max(worst_power_error, power_err)
                worst_stock_error = max(worst_stock_error, stock_err)
                counts["full_plant_trajectories_checked"] += 1
            counts["minimum_peaks_verified"] += 1
        expected = {str(x): max(k for k, p in admitted if p <= nominal+Q(x, 1000)) for x in plan["extra_cap_W"]}
        require(expected == row["guaranteed_hours_by_extra_W"], "literal case headroom guarantees")
        common = {k: min(v, expected[k]) for k, v in common.items()}
    require(common == result["common_guaranteed_hours_by_extra_W"], "headroom guarantees across the three cases")
    return {"status": "PASS", **counts, "max_replay_power_error_kW": worst_power_error,
            "max_replay_deadline_stock_error_kWh_th": worst_stock_error, "common_guaranteed_hours_by_extra_W": common}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--band-freeze-sha256", required=True)
    cli.add_argument("--band-study-sha256", required=True)
    args = cli.parse_args()
    plan, refs, old, band_method = bind()
    path = BAND / "results/study.json"
    failure = load(FAILURE)
    require(failure["status"] == "FAILED"
            and failure["freeze_sha256"] == args.band_freeze_sha256 == file_hash(BAND / "freeze.json")
            and failure["study_sha256"] == args.band_study_sha256 == file_hash(path)
            and load(BAND / "freeze.json") == band_method, "pinned first band capture and audit failure")
    freeze = HERE / "freeze.json"
    method = {"study": "en05/thermal-recovery-headroom/1.2.0", "band_freeze_sha256": args.band_freeze_sha256,
              "band_study_sha256": args.band_study_sha256, "failed_audit_sha256": file_hash(FAILURE),
              "files_sha256": {p: file_hash(HERE / p) for p in ("verify_tail.py", "README.md")}}
    if args.action == "seal":
        claim(freeze, method)
        print(file_hash(freeze))
        return
    require(load(freeze) == method and file_hash(freeze) == args.freeze_sha256, "pinned continuation method")
    sys.stdout.buffer.write(encode(method | audit(plan, refs, old, load(path))))


if __name__ == "__main__":
    main()
