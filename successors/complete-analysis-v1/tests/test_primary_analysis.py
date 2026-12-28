"""Authored complete matrices exercise inference and independent-unit gates."""

from copy import deepcopy
import math
import unittest

from complete_flex_analysis_v1 import ARM_MODELS, analyze_primary, digest


def fixture():
    protocol = {"arms": ["no_intervention", "rule", "pointwise", "intertemporal"],
                "stresses": ["nominal", "stress"], "event_days": 2, "hard_run_ceiling": 16,
                "baseline_id": "reference-v1", "minimum_baseline_kw": .01}
    cases, rows = [], []
    for day in range(2):
        s = {"scenario_id": "day-" + str(day), "group_id": "unit-" + str(day),
             "regime": "regime-" + str(day), "heldout_asset_mix": bool(day), "steps": 4, "event": [1, 3]}
        cases.append({"scenario": s})
        for stress in protocol["stresses"]:
            for arm in protocol["arms"]:
                reduction = (.2, .4)[day] if arm == "intertemporal" else 0
                baseline = [10., 10., 10., 10.]
                observed = [10., 10 * (1 - reduction), 10 * (1 - reduction), 10.]
                rows.append({"scenario_id": s["scenario_id"], "group_id": s["group_id"],
                    "regime": s["regime"], "heldout_asset_mix": s["heldout_asset_mix"],
                    "arm": arm, "stress": stress, "attempt": 1, "status": "ok",
                    "realization_sha256": digest([day, stress]),
                    "delivery": {"scenario_id": s["scenario_id"], "baseline_id": "reference-v1",
                        "stress": stress, "controller": ARM_MODELS[arm][0], "temporal": ARM_MODELS[arm][1],
                        "service_complete": True, "baseline_service_complete": True,
                        "baseline_snapshot_sha256": digest([day, stress, baseline]),
                        "baseline_power_kw": baseline, "observed_power_kw": observed,
                        "event_peak_reduction_fraction": reduction}})
    return rows, cases, protocol


def primary_index(rows):
    return next(i for i, row in enumerate(rows) if row["arm"] == "intertemporal" and row["stress"] == "nominal")


class PrimaryAnalysisTests(unittest.TestCase):
    def assert_denied(self, result, code):
        self.assertEqual(result["H1"]["status"], "not_estimated")
        self.assertFalse(result["H1"]["target_met"])
        self.assertIsNone(result["H1"]["mean_peak_reduction_fraction"])
        self.assertIsNone(result["H1"]["paired_event_day_ci95"])
        self.assertGreater(result["issue_counts"].get(code, 0), 0)

    def test_complete_analytic_effect_and_whole_unit_interval(self):
        rows, cases, protocol = fixture()
        result = analyze_primary(rows, cases, protocol)
        self.assertEqual(result["matrix"]["expected_slots"], 16)
        self.assertEqual(result["H1"]["status"], "reported")
        self.assertAlmostEqual(result["H1"]["mean_peak_reduction_fraction"], .3)
        self.assertEqual(result["H1"]["paired_event_day_ci95"], [.2, .4])
        self.assertTrue(result["H1"]["target_met"])
        self.assertEqual(result["H1"]["event_days"], 2)

    def test_missing_day_duplicate_and_unexpected_slot_never_shrink_matrix(self):
        for mutation, code in [(lambda rows: rows.pop(primary_index(rows)), "missing_slot"),
                               (lambda rows: rows.append(deepcopy(rows[primary_index(rows)])), "duplicate_slot"),
                               (lambda rows: rows[0].update(scenario_id="foreign"), "unexpected_slot")]:
            rows, cases, protocol = fixture()
            mutation(rows)
            result = analyze_primary(rows, cases, protocol)
            with self.subTest(code=code):
                self.assert_denied(result, code)
                self.assertEqual(result["H1"]["event_days"], 2)

    def test_errors_in_any_registered_stress_deny_primary_estimate(self):
        rows, cases, protocol = fixture()
        rows[-1].update(status="error", reason="retained synthetic failure")
        rows[-1].pop("delivery")
        self.assert_denied(analyze_primary(rows, cases, protocol), "erroneous_scheduled_row")

    def test_baseline_and_intervention_service_independently_gate_success(self):
        for failure in ("intervention", "consistent_baseline"):
            rows, cases, protocol = fixture()
            for row in rows:
                if row["scenario_id"] != "day-0" or row["stress"] != "nominal":
                    continue
                if failure == "consistent_baseline":
                    row["delivery"]["baseline_service_complete"] = False
                    if row["arm"] == "no_intervention":
                        row["delivery"]["service_complete"] = False
                elif row["arm"] == "intertemporal":
                    row["delivery"]["service_complete"] = False
            result = analyze_primary(rows, cases, protocol)
            with self.subTest(failure=failure):
                self.assertEqual(result["H1"]["status"], "reported")
                self.assertAlmostEqual(result["H1"]["mean_peak_reduction_fraction"], .3)
                self.assertFalse(result["H1"]["all_service_obligations_met"])
                self.assertFalse(result["H1"]["target_met"])

    def test_nested_slot_and_peer_baseline_service_contradictions_deny_inference(self):
        rows, cases, protocol = fixture()
        row = next(row for row in rows if row["arm"] == "rule" and row["stress"] == "nominal")
        row["delivery"]["baseline_service_complete"] = False
        self.assert_denied(analyze_primary(rows, cases, protocol), "unpaired_counterfactual")
        rows, cases, protocol = fixture()
        for row in rows:
            row["delivery"]["stress"] = "different-unregistered-stress"
        self.assert_denied(analyze_primary(rows, cases, protocol), "missing_or_foreign_counterfactual_binding")
        for field, value in (("controller", "different"), ("temporal", False)):
            rows, cases, protocol = fixture()
            rows[primary_index(rows)]["delivery"][field] = value
            self.assert_denied(analyze_primary(rows, cases, protocol), "delivery_arm_identity_mismatch")
        rows, cases, protocol = fixture()
        rows[0]["delivery"]["service_complete"] = False
        self.assert_denied(analyze_primary(rows, cases, protocol), "contradictory_reference_service")

    def test_event_unit_mapping_and_case_count_are_not_inferred_from_successes(self):
        rows, cases, protocol = fixture()
        cases[1]["scenario"]["group_id"] = cases[0]["scenario"]["group_id"]
        self.assert_denied(analyze_primary(rows, cases, protocol), "duplicate_experimental_unit")
        rows, cases, protocol = fixture()
        cases.pop()
        self.assert_denied(analyze_primary(rows, cases, protocol), "registered_case_count_mismatch")
        rows, cases, protocol = fixture()
        rows[0]["group_id"] = "different-unit"
        self.assert_denied(analyze_primary(rows, cases, protocol), "experimental_unit_or_attempt_mismatch")

    def test_nonfinite_and_null_effects_are_retained_as_denial(self):
        for value in (math.nan, math.inf, None):
            rows, cases, protocol = fixture()
            rows[primary_index(rows)]["delivery"]["event_peak_reduction_fraction"] = value
            result = analyze_primary(rows, cases, protocol)
            with self.subTest(value=value):
                self.assert_denied(result, "primary_metric_inconsistent")
                if value is not None:
                    self.assertIsNone(result["input_sha256"]["rows"])

    def test_registered_small_denominator_is_not_silently_excluded(self):
        rows, cases, protocol = fixture()
        for row in rows:
            if row["scenario_id"] == "day-0":
                row["delivery"].update(baseline_power_kw=[.01] * 4, observed_power_kw=[.01] * 4,
                                       event_peak_reduction_fraction=None)
        result = analyze_primary(rows, cases, protocol)
        self.assert_denied(result, "unsupported_primary_denominator")
        self.assertEqual(result["H1"]["event_days"], 2)

    def test_unpaired_baseline_and_realization_are_rejected(self):
        for field in ("baseline_snapshot_sha256", "baseline_power_kw", "realization_sha256"):
            rows, cases, protocol = fixture()
            row = rows[1]
            if field == "realization_sha256":
                row[field] = "0" * 64
            elif field == "baseline_power_kw":
                row["delivery"][field] = [11.] * 4
            else:
                row["delivery"][field] = "0" * 64
            with self.subTest(field=field):
                self.assert_denied(analyze_primary(rows, cases, protocol), "unpaired_counterfactual")

    def test_metric_recomputed_from_trace_and_reference_does_not_intervene(self):
        rows, cases, protocol = fixture()
        rows[primary_index(rows)]["delivery"]["event_peak_reduction_fraction"] = .9
        self.assert_denied(analyze_primary(rows, cases, protocol), "primary_metric_inconsistent")
        rows, cases, protocol = fixture()
        rows[0]["delivery"]["observed_power_kw"][0] = 9.
        self.assert_denied(analyze_primary(rows, cases, protocol), "no_intervention_changes_demand")

    def test_reference_consistency_applies_to_every_registered_stress(self):
        for field in ("service", "power"):
            rows, cases, protocol = fixture()
            row = next(row for row in rows if row["scenario_id"] == "day-0" and row["stress"] == "stress" and row["arm"] == "no_intervention")
            if field == "service":
                row["delivery"]["service_complete"] = False
                code = "contradictory_reference_service"
            else:
                row["delivery"]["observed_power_kw"][0] += .1
                code = "no_intervention_changes_demand"
            with self.subTest(field=field):
                self.assert_denied(analyze_primary(rows, cases, protocol), code)

    def test_input_immutability_and_complete_input_hash_binding(self):
        rows, cases, protocol = fixture()
        before = deepcopy((rows, cases, protocol))
        result = analyze_primary(rows, cases, protocol)
        self.assertEqual((rows, cases, protocol), before)
        self.assertEqual(result["input_sha256"]["rows"], digest(rows))
        self.assertEqual(result["input_sha256"]["cases"], digest(cases))
        self.assertEqual(result["input_sha256"]["protocol"], digest(protocol))

    def test_nonfinite_registry_and_unserializable_extras_cannot_receive_success(self):
        rows, cases, protocol = fixture()
        cases[0]["unmodeled_metadata"] = math.nan
        self.assert_denied(analyze_primary(rows, cases, protocol), "nonfinite_or_unserializable_input")
        rows, cases, protocol = fixture()
        rows[0]["unmodeled_metadata"] = {"not_json"}
        self.assert_denied(analyze_primary(rows, cases, protocol), "nonfinite_or_unserializable_input")


if __name__ == "__main__":
    unittest.main()
