"""Complete-matrix H1 analysis with paired service and no successful-case filter."""

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import statistics

VERSION = "en05-complete-analysis/1.0.1"
OWNER = Path(__file__).resolve().parents[3]
EXPECTED_OWNER_FREEZE = "94e893cdc38bb3655f19dd89160f1a2da1535eca8a3b3d2e6bbfc5c4e5d5f495"
ARMS = {"no_intervention", "rule", "pointwise", "intertemporal"}
ARM_MODELS = {"no_intervention": ("reference", True), "rule": ("rule", True),
              "pointwise": ("constrained", False), "intertemporal": ("constrained", True)}


def digest(value):
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    except (ValueError, TypeError):
        return None
    return hashlib.sha256(encoded).hexdigest()


def finite(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def nonfinite(value):
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, dict):
        return any(nonfinite(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(nonfinite(item) for item in value)
    return False


def sha256_text(value):
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def interval(values):
    rng = random.Random(61800)
    draws = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return [draws[49], draws[1949]]


def analyze_primary(rows, cases, protocol):
    if not isinstance(rows, list) or not isinstance(cases, list) or not isinstance(protocol, dict):
        raise ValueError("rows, registered cases and protocol are required")
    if set(protocol["arms"]) != ARMS or len(protocol["arms"]) != len(ARMS):
        raise ValueError("exact four registered EN-05 arms required")
    stresses = protocol["stresses"]
    if (not stresses or len(stresses) != len(set(stresses)) or "nominal" not in stresses or
            any(not isinstance(value, str) or not value for value in stresses)):
        raise ValueError("unique registered stresses including nominal required")
    days = protocol["event_days"]
    minimum = protocol["minimum_baseline_kw"]
    if (type(days) is not int or not 1 <= days <= 1000 or not finite(minimum) or minimum <= 0 or
            protocol["baseline_id"] != "reference-v1"):
        raise ValueError("supported event count, baseline and positive denominator support required")
    issues, counts = [], Counter()

    def issue(code, key=None):
        counts[code] += 1
        if len(issues) < 100:
            issues.append({"code": code, "slot": list(key) if key is not None else None})

    fingerprints = {"rows": digest(rows), "cases": digest(cases), "protocol": digest(protocol)}
    if any(value is None for value in fingerprints.values()):
        issue("nonfinite_or_unserializable_input")
    registry, groups = {}, set()
    if len(cases) != days:
        issue("registered_case_count_mismatch")
    for case in cases:
        scenario = case["scenario"]
        sid, group = scenario["scenario_id"], scenario["group_id"]
        if not all(isinstance(value, str) and value for value in (sid, group)):
            raise ValueError("nonempty registered case/unit identities required")
        n, event = scenario["steps"], scenario["event"]
        if (type(n) is not int or n < 1 or not isinstance(event, list) or len(event) != 2 or
                any(type(value) is not int for value in event) or not 0 <= event[0] < event[1] <= n):
            raise ValueError("complete case horizon and event window required")
        if sid in registry:
            issue("duplicate_registered_case")
        else:
            registry[sid] = scenario
        if group in groups:
            issue("duplicate_experimental_unit")
        groups.add(group)
    expected = {(sid, stress, arm) for sid in registry for stress in stresses for arm in ARMS}
    if len(expected) > protocol["hard_run_ceiling"] or len(rows) > 100000:
        raise ValueError("registered analysis budget exceeded")
    slots = defaultdict(list)
    errors = 0
    for row in rows:
        key = row["scenario_id"], row["stress"], row["arm"]
        if not all(isinstance(value, str) for value in key):
            raise ValueError("string slot identities required")
        slots[key].append(row)
        if key not in expected:
            issue("unexpected_slot", key)
            continue
        scenario = registry[key[0]]
        if (row.get("attempt") != 1 or type(row.get("attempt")) is not int or
                any(row.get(name) != scenario[name] for name in ("group_id", "regime", "heldout_asset_mix"))):
            issue("experimental_unit_or_attempt_mismatch", key)
        if row.get("status") != "ok":
            errors += 1
            issue("erroneous_scheduled_row", key)
            continue
        if nonfinite(row):
            issue("nonfinite_scheduled_outcome", key)
        delivery = row.get("delivery", {})
        if (delivery.get("scenario_id") != key[0] or delivery.get("stress") != key[1] or
                delivery.get("baseline_id") != protocol["baseline_id"] or
                not sha256_text(delivery.get("baseline_snapshot_sha256")) or
                not sha256_text(row.get("realization_sha256"))):
            issue("missing_or_foreign_counterfactual_binding", key)
        expected_controller, expected_temporal = ARM_MODELS[key[2]]
        if (delivery.get("controller") != expected_controller or
                type(delivery.get("temporal")) is not bool or delivery.get("temporal") is not expected_temporal):
            issue("delivery_arm_identity_mismatch", key)
        if any(type(delivery.get(name)) is not bool for name in ("service_complete", "baseline_service_complete")):
            issue("invalid_service_flag", key)
        for name in ("baseline_power_kw", "observed_power_kw"):
            values = delivery.get(name)
            if (not isinstance(values, list) or len(values) != scenario["steps"] or
                    any(not finite(value) or value < 0 for value in values)):
                issue("invalid_full_power_trace", key)
    missing = expected - set(slots)
    for key in sorted(missing):
        issue("missing_slot", key)
    for key, entries in slots.items():
        if len(entries) != 1:
            issue("duplicate_slot", key)
    effects, paired_service, baseline_service, intervention_service = [], [], [], []
    for sid, scenario in registry.items():
        for stress in stresses:
            peers = [slots.get((sid, stress, arm), []) for arm in protocol["arms"]]
            if any(len(peer) != 1 or peer[0].get("status") != "ok" for peer in peers):
                continue
            peer_rows = [peer[0] for peer in peers]
            deliveries = [row.get("delivery", {}) for row in peer_rows]
            reference = deliveries[0]
            if (any(row.get("realization_sha256") != peer_rows[0].get("realization_sha256") for row in peer_rows) or
                    any(delivery.get("baseline_snapshot_sha256") != reference.get("baseline_snapshot_sha256") or
                        delivery.get("baseline_service_complete") != reference.get("baseline_service_complete") or
                        delivery.get("baseline_power_kw") != reference.get("baseline_power_kw") for delivery in deliveries)):
                issue("unpaired_counterfactual", (sid, stress, "*"))
            control = peer_rows[protocol["arms"].index("no_intervention")].get("delivery", {})
            control_base, control_observed = control.get("baseline_power_kw"), control.get("observed_power_kw")
            if (isinstance(control_base, list) and isinstance(control_observed, list) and
                    len(control_base) == len(control_observed) == scenario["steps"] and
                    all(finite(value) for value in control_base + control_observed)):
                if any(abs(left - right) > 1e-9 for left, right in zip(control_base, control_observed)):
                    issue("no_intervention_changes_demand", (sid, stress, "no_intervention"))
            if control.get("service_complete") != control.get("baseline_service_complete"):
                issue("contradictory_reference_service", (sid, stress, "no_intervention"))
        a = slots.get((sid, "nominal", "intertemporal"), [])
        b = slots.get((sid, "nominal", "no_intervention"), [])
        if len(a) != 1 or len(b) != 1 or a[0].get("status") != "ok" or b[0].get("status") != "ok":
            continue
        treatment, control = a[0].get("delivery", {}), b[0].get("delivery", {})
        baseline_service.append(treatment.get("baseline_service_complete") is True and
                                control.get("service_complete") is True and control.get("baseline_service_complete") is True)
        intervention_service.append(treatment.get("service_complete") is True)
        paired_service.append(baseline_service[-1] and intervention_service[-1])
        begin, end = scenario["event"]
        baseline, observed = treatment.get("baseline_power_kw"), treatment.get("observed_power_kw")
        control_base, control_observed = control.get("baseline_power_kw"), control.get("observed_power_kw")
        traces = (baseline, observed, control_base, control_observed)
        if any(not isinstance(trace, list) or len(trace) != scenario["steps"] or
               any(not finite(value) or value < 0 for value in trace) for trace in traces):
            continue
        peak = max(baseline[begin:end])
        if peak <= minimum:
            issue("unsupported_primary_denominator", (sid, "nominal", "intertemporal"))
            continue
        effect = (peak - max(observed[begin:end])) / peak
        stored = treatment.get("event_peak_reduction_fraction")
        if not finite(stored) or abs(stored - effect) > 1e-12:
            issue("primary_metric_inconsistent", (sid, "nominal", "intertemporal"))
        if not finite(effect):
            issue("nonfinite_recomputed_effect", (sid, "nominal", "intertemporal"))
            continue
        effects.append(effect)
    eligible = not counts and len(effects) == days
    ci = interval(effects) if eligible else None
    service_all = len(paired_service) == days and all(paired_service)
    primary = {"status": "reported" if eligible else "not_estimated",
               "event_days": days, "metric_eligible_days": len(effects),
               "mean_peak_reduction_fraction": statistics.mean(effects) if eligible else None,
               "paired_event_day_ci95": ci, "all_service_obligations_met": bool(eligible and service_all),
               "baseline_service_completed_days": sum(baseline_service),
               "intervention_service_completed_days": sum(intervention_service),
               "target_fraction": 0.1, "target_met": bool(eligible and service_all and ci[0] >= 0.1)}
    return {"schema_version": VERSION, "scope": "H1 complete registered matrix and paired-service analysis; synthetic only",
            "input_sha256": fingerprints,
            "input_hash_limit": "A null digest means the submitted object cannot be encoded as finite canonical JSON; the corresponding invalid outcome is not estimated.",
            "matrix": {"expected_slots": len(expected), "observed_rows": len(rows),
                       "unique_slots": len(slots), "missing_slots": len(missing),
                       "duplicate_slots": sum(len(entries) != 1 for entries in slots.values()),
                       "erroneous_rows": errors, "registered_event_units": len(groups),
                       "complete_and_valid": not counts},
            "issue_counts": dict(sorted(counts.items())), "issue_examples": issues, "H1": primary,
            "claim_limit": "Declared outcome/trace consistency and unit mapping do not prove empirical independence, true counterfactuals or equipment physics. No new independent event-days."}


def load_owner():
    frozen_path = OWNER / "experiments/main-freeze.json"
    if hashlib.sha256(frozen_path.read_bytes()).hexdigest() != EXPECTED_OWNER_FREEZE:
        raise ValueError("original main freeze identity changed")
    frozen = json.loads(frozen_path.read_text())
    current = {str(path.relative_to(OWNER)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted([*OWNER.glob("src/**/*.py"), OWNER / "scripts/study.py", OWNER / "scripts/analyze.py"])}
    if current != frozen["code_files"]:
        raise ValueError("original measured source/discovery changed")
    paths = {"protocol": OWNER / "experiments/main-protocol.json", "cases": OWNER / "data/main-cases.json.gz",
             "rows": OWNER / "results/main/ledger.json.gz"}
    execution = json.loads((OWNER / "results/main/execution.json").read_text())
    expected = {"protocol": frozen["protocol_sha256"], "cases": frozen["cases_sha256"], "rows": execution["ledger_sha256"]}
    for key, path in paths.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected[key]:
            raise ValueError("original outcome/input digest mismatch: " + key)
    rows = json.loads(gzip.decompress(paths["rows"].read_bytes()))
    cases = json.loads(gzip.decompress(paths["cases"].read_bytes()))
    protocol = json.loads(paths["protocol"].read_text())
    return rows, cases, protocol, {"main_freeze_sha256": EXPECTED_OWNER_FREEZE,
                                  "original_code_files": current, "input_files_sha256": expected}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        rows, cases, protocol, binding = load_owner()
        result = analyze_primary(rows, cases, protocol)
        result["owner_binding"] = binding
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as exc:
        print(json.dumps({"schema_version": VERSION, "status": "invalid_input", "error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result["H1"]["status"] == "reported" else 1


if __name__ == "__main__":
    raise SystemExit(main())
