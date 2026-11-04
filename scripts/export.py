"""Portable, immutable payloads, consumer arguments and FND-01 evidence envelopes."""
import gzip
import hashlib
import json
from pathlib import Path
from demand_flexibility import compose, estimate, schedule, verify
from demand_flexibility.assets import reference, timestamp
from demand_flexibility.counterfactuals import realize
from demand_flexibility.fixtures import calibration, case
from demand_flexibility.scheduling import request_for
from study import ROOT, write_json

LIMITS = ["Original invented T2 assets, weather and participation; no empirical validation.",
          "Availability intervals are not physical capacity guarantees. No market or customer-control qualification.",
          "Charging input power is exclusively owned by this export; reject duplicate physical controls."]


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def export():
    out = ROOT / "results/contracts"
    out.mkdir(parents=True, exist_ok=True)
    protocol = json.loads((ROOT / "experiments/main-protocol.json").read_text())
    freeze = json.loads((ROOT / "experiments/main-freeze.json").read_text())
    execution = json.loads((ROOT / "results/main/execution.json").read_text())
    c = case(25, "main", protocol["scenario_seed"])
    s, assets = c["scenario"], c["assets"]
    # Public records add explicit evidence metadata to the frozen physics inputs.
    # These fields do not change any equipment equation or controller action.
    for a in assets:
        a["state"] = {"at_utc": timestamp(s, 0),
                      "initial_thermal_kwh": a.get("initial_units", 0) * a["quantum_kwh"],
                      "remaining_useful_kwh": a.get("required_units", 0) * a["quantum_kwh"]}
        a["uncertainty"] = {"physical_parameters": "Fixed invented values; no empirical parameter distribution",
                            "participation": "Joint calibration samples keyed by asset_id in portfolio.uncertainty",
                            "calibration_split": "calibration-only-77000"}
    p = compose([estimate(a, s, s["steps"]) for a in assets], calibration(assets))
    begin, end = s["event"]
    base = [s["uncontrolled_kw"][t] + sum(reference(a, s)[t] for a in assets) for t in range(s["steps"])]
    req = request_for(s, max(base[begin:end]))
    plan = schedule(req, p)
    cf = {"scenario": realize(s, {"stress": "nominal"}), "disturbance": {"stress": "nominal"}}
    delivery = verify(plan, cf, protocol)
    for name, value in {"asset": assets[0], "envelope": p["envelopes"][0], "portfolio": p,
                        "request": req, "schedule": plan, "delivery": delivery}.items():
        write_json(ROOT / f"examples/{name}.json", value)
    for name, value in {"estimate": {"asset_state": assets[0], "scenario": s, "horizon": s["steps"]},
                        "compose": {"envelopes": p["envelopes"], "uncertainty_model": p["uncertainty"]},
                        "schedule": {"request": req, "envelope": p},
                        "verify": {"schedule": plan, "counterfactual": cf, "protocol": protocol}}.items():
        write_json(ROOT / f"examples/{name}-args.json", value)
    paths = {"portfolio": "examples/portfolio.json", "schedule": "examples/schedule.json", "delivery": "examples/delivery.json",
             "cases": "data/main-cases.json.gz", "ledger": "results/main/ledger.json.gz", "analysis": "reports/main/analysis.json"}
    def ref(name, path, scope="payload"):
        return {"artifact_id": f"en05-{name}-v1", "sha256": sha(path), "hash_scope": scope, "locator": path}
    for name, path in paths.items():
        doc = {"schema_version": "0.1.0", "artifact_id": f"en05-{name}-v1", "project_id": "EN-05",
               "artifact_type": f"Flex{name.title()}", "producer_version": "1.0.0", "payload_path": path,
               "payload_sha256": sha(path), "payload_schema": "urn:en05:flex:1.0.0" if name in ("portfolio", "schedule", "delivery") else f"urn:en05:{name}:1.0.0",
               "evidence_class": "synthetic_fixture" if name == "cases" else "simulated",
               "units": {"power": "kW", "energy": "kWh", "thermal_energy": "kWh_th", "time": "s"},
               "provenance": {"source_refs": ["EN-05-spec-2026-10-28", "original-discrete-equipment-fixtures-v1"],
                              "created_at": execution["finished_at_utc"], "producer_revision": freeze["git_base_revision"],
                              "parent_artifact_ids": [] if name == "cases" else ["en05-cases-v1"]},
               "limitations": LIMITS}
        write_json(out / f"{name}.artifact.json", doc)
    cases = json.loads(gzip.decompress((ROOT / "data/main-cases.json.gz").read_bytes()))
    dataset = {"schema_version": "0.1.0", "dataset_id": "en05-synthetic-days-v1", "project_id": "EN-05",
               "payload": ref("cases", paths["cases"]), "source_url": "urn:en05:original-synthetic-event-days:v1",
               "source_version": "1.0.0", "accessed_on": "2026-11-04", "evidence_class": "synthetic_fixture",
               "rights": {"status": "permission_confirmed", "basis": "Original invented fixtures for user-authorized private research development",
                          "allowed_uses": ["private research", "offline verification"], "redistribution": "requires_review"},
               "sensitivity": "synthetic_only", "row_count": len(cases),
               "splits": [{"name": label, "record_ids": [r["scenario"]["scenario_id"] for r in cases if r["scenario"]["heldout_asset_mix"] == holdout]}
                          for label, holdout in (("standard-mix", False), ("heldout-mix", True))],
               "split_policy": {"grouping_key": "whole event-day, including every device and stress variant",
                                "time_policy": protocol["split"], "deduplication_policy": "Disjoint generator seeds/dates; exact disturbance fingerprints independently checked",
                                "holdout_access_policy": "Materialized after pilot decisions and main protocol; no main-outcome tuning"},
               "parent_dataset_ids": [], "limitations": LIMITS}
    write_json(out / "dataset.json", dataset)
    arms = []
    for arm in ("no_intervention", "rule", "pointwise", "intertemporal"):
        path = f"configs/{arm}.json"
        write_json(ROOT / path, {"arm": arm, "baseline": "reference-v1", "environment": "configs/environment.json",
                                "temporal": arm != "pointwise", "coordinate_sweeps": 4 if arm in ("pointwise", "intertemporal") else 0})
        arms.append({"arm_id": arm, "kind": "classical", "configuration_ref": path, "configuration_sha256": sha(path),
                     "budget": {"max_model_calls": 0, "max_tool_calls": 0, "max_input_tokens": 0,
                                "max_output_tokens": 0, "max_wall_time_ms": 60000, "max_spend": {"amount": 0, "currency": "EUR"}}})
    experiment = {"schema_version": "0.1.0", "experiment_id": "en05-synthetic-main-v1", "project_id": "EN-05",
                  "study_stage": "fixture", "protocol_id": protocol["protocol_id"], "protocol_sha256": sha("experiments/main-protocol.json"),
                  "code_revision": freeze["git_base_revision"], "dependency_lock_sha256": sha("configs/environment.json"),
                  "input_artifacts": [ref("cases", paths["cases"])],
                  "input_manifests": [ref("cases", "results/contracts/cases.artifact.json", "manifest"),
                                      {"artifact_id": dataset["dataset_id"], "sha256": sha("results/contracts/dataset.json"), "hash_scope": "manifest", "locator": "results/contracts/dataset.json"}],
                  "arms": arms, "scenario_ids": [r["scenario"]["scenario_id"] for r in cases],
                  "seed_policy": protocol["split"], "repetitions_per_scenario": 8,
                  "independent_unit": "Invented event-day; its eight stress variants and devices are dependent",
                  "split_policy": protocol["split"],
                  "metrics": [{"metric_id": "event-peak-reduction", "definition": "Fixed counterfactual peak minus delivered event peak; separately retain all service/failure counts",
                               "unit": "kW", "direction": "maximize", "denominator": "All scheduled whole event-days within declared stress subset",
                               "aggregation": "Mean only if every selected row is valid and service-complete; paired bootstrap and fractions in analysis payload"}],
                  "primary_metric_id": "event-peak-reduction", "failure_policy": protocol["failure_policy"],
                  "analysis_plan": protocol["analysis"], "stopping_rule": protocol["stopping"], "limitations": LIMITS}
    write_json(out / "experiment.json", experiment)
    rows = json.loads(gzip.decompress((ROOT / paths["ledger"]).read_bytes()))
    for arm in arms:
        for stress in ("nominal", "all"):
            selected = [r for r in rows if r["arm"] == arm["arm_id"] and (stress == "all" or r["stress"] == stress)]
            valid = [r for r in selected if r["status"] == "ok" and r["delivery"]["service_complete"]]
            failed = len(selected) - len(valid)
            result = {"schema_version": "0.1.0", "result_id": f"en05-{arm['arm_id']}-{stress}-v1", "project_id": "EN-05",
                      "experiment_id": experiment["experiment_id"], "arm_id": arm["arm_id"], "metric_id": "event-peak-reduction", "evidence_class": "simulated",
                      "scheduled_count": len(selected), "unattempted_count": 0, "unattempted_reasons": [], "attempted_count": len(selected),
                      "valid_count": len(valid), "failed_count": failed, "independent_unit_count": len({r["group_id"] for r in selected}),
                      "estimate": {"status": "not_estimated" if failed else "reported", "value": None if failed else sum(r["delivery"]["event_peak_reduction_kw"] for r in valid) / len(valid),
                                   "unit": "kW", "method": f"{stress}: service-complete descriptive mean; no favorable estimate when any selected service fails"},
                      "failures": [{"type": "service-or-execution-failure", "count": failed}] if failed else [],
                      "analysis_artifact": ref("analysis", paths["analysis"]), "limitations": LIMITS}
            write_json(out / f"{arm['arm_id']}-{stress}.result.json", result)
    bundle = {"dataset": dataset, "experiment": experiment,
              "result": json.loads((out / "intertemporal-nominal.result.json").read_text()),
              "bindings": {"protocol": {"locator": "experiments/main-protocol.json", "sha256": sha("experiments/main-protocol.json")},
                           "dependency_lock": {"locator": "configs/environment.json", "sha256": sha("configs/environment.json")}}}
    write_json(out / "bundle.json", bundle)
    print(json.dumps({"FND01_envelopes": 16, "linked_bundle": 1, "domain_examples": 6}))


if __name__ == "__main__":
    export()
