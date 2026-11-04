"""Paired event-day uncertainty, calibration and subgroup analysis."""
import csv
import gzip
import json
import math
from pathlib import Path
import random
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]


def mean(values):
    return statistics.mean(values) if values else None


def interval(values, seed=61800):
    if not values:
        return None
    rng = random.Random(seed)
    draws = sorted(mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return [draws[49], draws[1949]]


def summarize(rows):
    valid = [r for r in rows if r["status"] == "ok"]
    d = [r["delivery"] for r in valid]
    metrics = ["event_peak_reduction_kw", "event_peak_reduction_fraction", "event_mean_reduction_kw",
               "event_reduction_kwh", "preconditioning_kwh", "rebound_kwh", "post_event_peak_kw",
               "total_horizon_energy_change_kwh", "shifted_energy_kwh", "net_reduction_kwh"]
    return {"scheduled": len(rows), "attempted": len(rows), "unattempted": 0,
            "valid": len(valid), "errors": len(rows) - len(valid),
            "service_completed": sum(x["service_complete"] for x in d),
            "baseline_service_completed": sum(x["baseline_service_complete"] for x in d),
            "completed_over_scheduled": sum(x["service_complete"] for x in d) / len(rows),
            "proposal_rejections": sum(bool(x["proposal_rejected_assets"]) for x in d),
            "proposal_violation_count": sum(x["proposal_violation_count"] for x in d),
            "service_violation_count": sum(x["service_violation_count"] for x in d),
            "runs_with_optout": sum(any(f["reason"] == "participation_optout" for f in x["availability_flags"]) for x in d),
            "runs_with_fallback": sum(bool(x["availability_flags"] or x["proposal_rejected_assets"]) for x in d),
            "worst_rebound_kwh": max((x["rebound_kwh"] for x in d), default=None),
            "worst_unrecovered_kwh": max((abs(v) for x in d for v in x["unrecovered_kwh"].values()), default=None),
            "means_over_valid_attempts": {k: mean([x[k] for x in d if x[k] is not None]) for k in metrics}}


def calibration(rows, method):
    pairs, covers, delivered_covers = [], [], []
    for r in rows:
        if r["status"] != "ok":
            continue
        d = r["delivery"]
        pred = next(x for x in d["predictions"] if x["method"] == method)
        outcome = int(d["available_offer_kw"] >= d["requested_reduction_kw"] - 1e-9)
        pairs.append((pred["probability_meeting_request"], outcome))
        low, high = pred["reduction_interval_kw"]
        covers.append(int(low - 1e-9 <= d["available_offer_kw"] <= high + 1e-9))
        delivered_covers.append(int(low - 1e-9 <= d["event_mean_reduction_kw"] <= high + 1e-9))
    bins = []
    for i in range(5):
        selected = [(p, y) for p, y in pairs if min(4, int(p * 5)) == i]
        bins.append({"lower": i / 5, "upper": (i + 1) / 5, "count": len(selected),
                     "mean_predicted": mean([p for p, y in selected]), "observed": mean([y for p, y in selected])})
    return {"count": len(pairs), "brier": mean([(p - y) ** 2 for p, y in pairs]),
            "nominal_interval_coverage": 0.9, "available_offer_coverage": mean(covers),
            "delivered_mean_reduction_coverage": mean(delivered_covers), "reliability_bins": bins,
            "scope": "Availability-only probability and interval; not a guarantee of physical delivered peak response"}


def analysis(stage):
    rows = json.loads(gzip.decompress((ROOT / f"results/{stage}/ledger.json.gz").read_bytes()))
    by_key = {(r["scenario_id"], r["stress"], r["arm"]): r for r in rows}
    arms = ("no_intervention", "rule", "pointwise", "intertemporal")
    stresses = sorted({r["stress"] for r in rows})
    groups = sorted({r["group_id"] for r in rows})
    table = {f"{arm}/{stress}": summarize([r for r in rows if r["arm"] == arm and r["stress"] == stress])
             for arm in arms for stress in stresses}
    primary = [r for r in rows if r["arm"] == "intertemporal" and r["stress"] == "nominal"]
    effects = [r["delivery"]["event_peak_reduction_fraction"] for r in primary if r["status"] == "ok"]
    ci = interval(effects)
    service_all = all(r["status"] == "ok" and r["delivery"]["service_complete"] for r in primary)
    h1 = {"event_days": len(primary), "mean_peak_reduction_fraction": mean(effects), "paired_event_day_ci95": ci,
          "all_service_obligations_met": service_all, "target_fraction": 0.1,
          "target_met": len(effects) == len(primary) and service_all and ci is not None and ci[0] >= 0.1}
    h2diff, h3diff = [], []
    for r in primary:
        peer = by_key[r["scenario_id"], "nominal", "pointwise"]
        if r["status"] == "ok" and peer["status"] == "ok":
            h2diff.append(peer["delivery"]["proposal_violation_count"] - r["delivery"]["proposal_violation_count"])
            d = r["delivery"]
            probs = {p["method"]: p["probability_meeting_request"] for p in d["predictions"]}
            y = int(d["available_offer_kw"] >= d["requested_reduction_kw"] - 1e-9)
            h3diff.append((probs["independent"] - y) ** 2 - (probs["joint_empirical"] - y) ** 2)
    calibration_results = {f"{stress}/{method}": calibration([r for r in rows if r["arm"] == "intertemporal" and r["stress"] == stress], method)
                           for stress in stresses for method in ("joint_empirical", "independent")}
    subgroup = {}
    for key in ("regime", "heldout_asset_mix"):
        for value in sorted({r[key] for r in primary}):
            selected = [r for r in primary if r[key] == value]
            subgroup[f"{key}={value}"] = summarize(selected)
    per_asset = {}
    for kind in ("thermal", "job", "charging"):
        entries = [x for r in rows if r["arm"] == "intertemporal" and r["status"] == "ok"
                   for x in r["delivery"]["per_asset"].values() if x["type"] == kind]
        per_asset[kind] = {"asset_attempts_not_independent": len(entries),
                           "service_completed": sum(e["service_complete"] for e in entries),
                           "mean_energy_change_kwh": mean([e["energy_change_kwh"] for e in entries]),
                           "mean_event_reduction_kw": mean([e["event_mean_reduction_kw"] for e in entries])}
    # One value per day retains dependence across all stress variants.
    all_stress_day_effects = []
    for group in groups:
        selected = [r for r in rows if r["group_id"] == group and r["arm"] == "intertemporal"]
        if all(r["status"] == "ok" for r in selected):
            all_stress_day_effects.append(mean([r["delivery"]["event_peak_reduction_fraction"] for r in selected]))
    result = {"stage": stage, "scheduled": len(rows), "independent_event_days": len(groups),
              "scope": "Invented simulator distribution only. Stress variants and devices are not independent units.",
              "H1": h1, "H2": {"mean_avoided_proposal_violations": mean(h2diff), "paired_ci95": interval(h2diff),
                                   "scope": "Proposal-level temporal violations; all accepted plans pass the gate"},
              "H3": {"mean_independent_minus_joint_brier": mean(h3diff), "paired_ci95": interval(h3diff)},
              "controllers_and_stresses": table, "calibration": calibration_results,
              "nominal_subgroups": subgroup, "asset_subgroups": per_asset,
              "all_stress_event_day_mean": mean(all_stress_day_effects), "all_stress_event_day_ci95": interval(all_stress_day_effects),
              "max_normalized_energy_residual": max((r["delivery"]["max_normalized_energy_residual"] for r in rows if r["status"] == "ok"), default=None),
              "uncertainty": "2000 paired event-day bootstrap draws, seed 61800, percentile 2.5/97.5; secondary H2/H3 exploratory without multiplicity adjustment"}
    if stage == "pilot":
        sd = statistics.stdev(effects)
        result["sample_size_proposal"] = {"pilot_paired_sd": sd, "chosen_main_days": 36,
                                           "approximate_80pct_power_effect": 2.8 * sd / math.sqrt(36),
                                           "normal_95pct_halfwidth_at_36": 1.96 * sd / math.sqrt(36),
                                           "normal_approx_n_for_10pct_effect": math.ceil((2.8 * sd / 0.1) ** 2),
                                           "reason": "36 >= 30 coverage floor; 3 regimes, 12 held-out asset-mix days. Pilot sensitivity is approximate, not assurance."}
    out = ROOT / f"reports/{stage}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "analysis.json").write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    with (out / "comparison.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["arm/stress", "scheduled", "errors", "service_completed", "peak_reduction_kw", "rebound_kwh", "total_energy_change_kwh"])
        for key, summary in table.items():
            m = summary["means_over_valid_attempts"]
            writer.writerow([key, summary["scheduled"], summary["errors"], summary["service_completed"], m["event_peak_reduction_kw"], m["rebound_kwh"], m["total_horizon_energy_change_kwh"]])
    bars = []
    for i, arm in enumerate(arms):
        v = table[f"{arm}/nominal"]["means_over_valid_attempts"]["event_peak_reduction_kw"] or 0
        bars.append(f'<text x="10" y="{50+i*45}">{arm}</text><rect x="170" y="{35+i*45}" width="{max(0,v)*70}" height="22" fill="#246782"/><text x="{180+max(0,v)*70}" y="{51+i*45}">{v:.3f} kW</text>')
    (out / "peak-reduction.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="240"><title>Synthetic nominal mean event peak reduction; paired event days</title><rect width="900" height="240" fill="white"/>' + ''.join(bars) + '</svg>\n')
    print(json.dumps({"stage": stage, "H1": h1, "H2": result["H2"], "H3": result["H3"], "sample_size": result.get("sample_size_proposal")}))
    return result


if __name__ == "__main__":
    analysis(sys.argv[1])
