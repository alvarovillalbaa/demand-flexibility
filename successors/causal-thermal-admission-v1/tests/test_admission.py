"""Authored analytic fixtures only; no registered parent case is evaluated."""

from copy import deepcopy
from decimal import Context, Decimal, Inexact, ROUND_UP, localcontext
from fractions import Fraction
import unittest
from unittest.mock import patch

import admission as model


def card(n=1, checkpoints=None):
    answer = deepcopy(model.FIXED_CARD)
    answer["checkpoint_indices"] = checkpoints or [n]
    return answer


def forcing(n=1, outdoor="10", gain="1", wo="0", wg="0"):
    return {"case_id": "authored-constant", "rows": [
        {"index": i, "outdoor_c": outdoor, "internal_kw": gain,
         "outdoor_halfwidth_K": wo, "internal_halfwidth_kw": wg} for i in range(n)]}


class AdmissionTests(unittest.TestCase):
    def test_exp_and_beta_enclose_independent_high_precision_values(self):
        exponent, beta = model._numerics()
        own = Context(prec=160)
        e = Fraction(own.exp(Decimal(".01")))
        b = Fraction(own.divide(own.subtract(Decimal(1), own.exp(Decimal("-.01"))), Decimal(".2")))
        self.assertLess(exponent[0], e)
        self.assertGreater(exponent[1], e)
        self.assertLess(beta[0], b)
        self.assertGreater(beta[1], b)

    def test_sharp_single_quarter_width_threshold(self):
        f = forcing(wo="1", wg=".2")
        below = model.kernel(card(), f, "commit_all_heat", ".0199", "13")
        above = model.kernel(card(), f, "commit_all_heat", ".02", "13")
        self.assertEqual(below["status"], "certified_infeasible")
        self.assertEqual(below["width_witnesses"][0]["outer_width_gate"], "fail")
        self.assertEqual(above["status"], "certified_feasible")
        self.assertEqual(above["width_witnesses"][0]["inner_width_gate"], "pass")
        lo, hi = map(Fraction, above["width_witnesses"][0]["required_spread_c"])
        self.assertLess(Fraction(".0398"), lo)
        self.assertLess(hi, Fraction(".04"))

    def test_quantifier_order_changes_exact_checkpoint_feasibility(self):
        f = forcing(wo="1", wg=".2")
        recourse = model.kernel(card(), f, "observe_current", "0", "13")
        common = model.kernel(card(), f, "commit_all_heat", "0", "13")
        self.assertEqual(recourse["status"], "certified_feasible")
        self.assertEqual(common["status"], "certified_infeasible")
        self.assertIsNone(common["outer"][0])
        self.assertEqual(common["width_gate_counts"]["outer"], {"fail": 1})

    def test_width_bound_overlap_is_unresolved_not_infeasible(self):
        _, beta = model._numerics()
        epsilon = model.dec((beta[0] + beta[1]) * Fraction(".8") / 4)
        result = model.kernel(card(), forcing(wo="1", wg=".2"), "commit_all_heat", epsilon, "13")
        self.assertEqual(result["width_witnesses"][0]["inner_width_gate"], "fail")
        self.assertEqual(result["width_witnesses"][0]["outer_width_gate"], "pass")
        self.assertEqual(result["status"], "numerically_unresolved")

    def test_width_diagnostics_preserve_high_precision_decimal_inputs(self):
        width = ".200000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001"
        result = model.kernel(card(), forcing(wo="1", wg=width), "commit_all_heat", ".05", "13")
        self.assertEqual(Fraction(result["width_witnesses"][0]["disturbance_width_kw"]), Fraction(".4") + 2 * Fraction(width))
        self.assertEqual(Fraction(result["width_witnesses"][0]["inner_next_width_c"]), Fraction(".1"))

    def test_nominal_forcing_has_identical_timing_kernels(self):
        f = forcing(3)
        results = [model.kernel(card(3), f, mode, "0", "13") for mode in model.MODES]
        for result in results[1:]:
            self.assertEqual(result["inner"], results[0]["inner"])
            self.assertEqual(result["outer"], results[0]["outer"])

    def test_hybrid_mask_is_first_day_event_only(self):
        self.assertEqual([i for i in range(192) if model.committed("commit_event_heat", i)], list(range(72, 80)))
        self.assertFalse(model.committed("commit_event_heat", 168))
        result = model.kernel(card(81), forcing(81, wo="1", wg=".2"), "commit_event_heat", ".05", "13")
        self.assertEqual([r["index"] for r in result["width_witnesses"] if r["committed"]], list(range(72, 80)))
        self.assertEqual(result["width_witnesses"][80]["outer_width_gate"], "not_required")

    def test_checkpoints_are_applied_inside_the_horizon(self):
        result = model.kernel(card(3, [1, 3]), forcing(3), "observe_current", ".02", "13")
        self.assertEqual(result["inner"][1], ["19.98", "20.02"])
        self.assertEqual(result["inner"][3], ["19.98", "20.02"])
        self.assertLessEqual(Fraction(result["inner"][0][0]), 20)

    def test_auxiliary_discontinuity_and_heat_capacity_projection(self):
        p = model._parameters(card())
        self.assertIsNone(model._maximum(p, Fraction(10), Fraction(".019")))
        self.assertEqual(model._maximum(p, Fraction(10), Fraction(".02")), 0)
        self.assertEqual(model._maximum(p, Fraction(10), Fraction(".22")), 0)
        self.assertEqual(model._maximum(p, Fraction(10), Fraction(".23")), Fraction(".034"))
        self.assertEqual(model._maximum(p, Fraction(-10), Fraction(13)), 22)
        self.assertEqual(model._cop(p, Fraction(0)), Fraction("2.9"))

    def test_full_cap_cannot_repair_forced_overheating(self):
        result = model.minimum_cap(card(), forcing(outdoor="16", gain="1.2"), "observe_current", "0")
        self.assertEqual(result["status"], "full_cap_infeasible")
        self.assertEqual(len(result["cap_tests"]), 1)
        self.assertIsNone(result["cap_upper_kw"])

    def test_authored_bisection_is_certified_on_both_sides(self):
        result = model.minimum_cap(card(81), forcing(81, outdoor="0", gain=".5"), "observe_current", "0")
        self.assertEqual(result["status"], "certified_bracket")
        self.assertLessEqual(Fraction(result["cap_upper_kw"]) - Fraction(result["cap_lower_kw"]), Fraction(".0001"))
        self.assertEqual(result["lower_kernel"]["status"], "certified_infeasible")
        self.assertEqual(result["capped_kernel"]["status"], "certified_feasible")
        self.assertGreater(len(result["cap_tests"]), 2)

    def test_private_context_and_exact_endpoint_serialization(self):
        f = forcing(wo="1", wg=".2")
        expected = model.kernel(card(), f, "commit_all_heat", ".02", "13")
        with localcontext() as ctx:
            ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin = 3, ROUND_UP, 3, -3
            ctx.traps[Inexact] = True
            actual = model.kernel(card(), f, "commit_all_heat", ".02", "13")
        self.assertEqual(expected, actual)
        tiny_band = model.kernel(card(), forcing(), "observe_current", "1e-150", "13")
        self.assertEqual(model._decode(tiny_band["checkpoint_band_c"]), (20 - Fraction("1e-150"), 20 + Fraction("1e-150")))

    def test_registered_names_cannot_launder_authored_forcing(self):
        f = forcing()
        f["case_id"] = "heating-cold-box"
        with self.assertRaisesRegex(ValueError, "registered parent forcing changed"):
            model.kernel(card(), f, "observe_current", "0", "13")
        result = model.kernel(card(), forcing(), "observe_current", "0", "13")
        self.assertEqual(result["source_identity"]["input_origin"], "authored_input")

    def test_source_contract_and_loaded_source_are_pinned(self):
        with patch.object(model, "CONTRACT_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "fixed source contract drift"):
                model.kernel(card(), forcing(), "observe_current", "0", "13")
        with patch.object(model, "SOURCE_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "loaded admission source drift"):
                model.kernel(card(), forcing(), "observe_current", "0", "13")

    def test_invalid_domains_and_incomplete_chronology_are_refused(self):
        variants = [("NaN", "13"), ("-.1", "13"), (".50001", "13"), ("0", "13.01")]
        for epsilon, cap in variants:
            with self.subTest(epsilon=epsilon, cap=cap), self.assertRaises(ValueError):
                model.kernel(card(), forcing(), "observe_current", epsilon, cap)
        for mutation in ("outdoor", "index", "gain", "card"):
            c, f = card(), forcing()
            if mutation == "outdoor":
                f["rows"][0]["outdoor_c"] = "-11"
            elif mutation == "index":
                f["rows"][0]["index"] = 1
            elif mutation == "gain":
                f["rows"][0]["internal_halfwidth_kw"] = "2"
            else:
                c["hp_max_kw"] = "17"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                model.kernel(c, f, "observe_current", "0", "13")

    def test_observation_contract_is_mode_specific(self):
        observed = model.minimum_cap(card(), forcing(), "observe_current", ".02")
        self.assertEqual(model.heat_window(observed, 0, "20")["status"], "requires_current_observation")
        common = model.minimum_cap(card(), forcing(wo="1", wg=".2"), "commit_all_heat", ".02")
        self.assertEqual(model.heat_window(common, 0, "20", {"outdoor_c": "10", "internal_kw": "1"})["status"], "forbidden_current_observation")
        window = model.heat_window(common, 0, "20")
        self.assertEqual(window["status"], "admitted_window")
        self.assertFalse(window["finite_commands_emitted"])
        self.assertEqual(window["quantifier"], "exists_one_current_heat_for_all_current_forcing")
        with self.assertRaisesRegex(ValueError, "outside registered rectangle"):
            model.heat_window(observed, 0, "20", {"outdoor_c": "11", "internal_kw": "1"})

    def test_exact_symbolic_window_and_remaining_horizon_scope(self):
        solution = model.minimum_cap(card(), forcing(), "observe_current", "0")
        obs = {"outdoor_c": "10", "internal_kw": "1"}
        exact = model.heat_window(solution, 0, "20", obs)
        self.assertEqual(exact["inner_heat_kw"], ["1", "1"])
        self.assertEqual(exact["status"], "admitted_window")
        symbolic = model.heat_window(solution, 0, "19.9", obs)
        self.assertEqual(symbolic["status"], "numerically_unresolved")
        self.assertTrue(symbolic["mathematical_policy_exists"])
        self.assertTrue(symbolic["symbolic_only"])
        self.assertIsNone(symbolic["inner_heat_kw"])
        self.assertEqual(symbolic["query_scope"], "remaining_horizon_conditional")

    def test_exact_zero_heat_window_has_no_invented_positive_heat(self):
        solution = model.minimum_cap(card(), forcing(outdoor="15", gain="1"), "observe_current", "0")
        result = model.heat_window(solution, 0, "20", {"outdoor_c": "15", "internal_kw": "1"})
        self.assertEqual(result["status"], "admitted_window")
        self.assertEqual(result["inner_heat_kw"], ["0", "0"])
        self.assertFalse(result["finite_commands_emitted"])

    def test_outer_only_state_is_unresolved_not_infeasible(self):
        exponent = Fraction("1.005"), Fraction("1.015")
        beta = tuple((1 - 1 / e) / Fraction(".2") for e in exponent)
        with patch.object(model, "_numerics", return_value=(exponent, beta)):
            solution = model.minimum_cap(card(), forcing(), "observe_current", "0")
            result = model.heat_window(solution, 0, "20.05", {"outdoor_c": "10", "internal_kw": "1"})
        self.assertEqual(result["status"], "numerically_unresolved")
        self.assertIsNone(result["mathematical_policy_exists"])
        self.assertFalse(result["symbolic_only"])

    def test_refusal_is_universal_state_admission_not_realization_impossibility(self):
        solution = model.minimum_cap(card(), forcing(outdoor="16", gain="1.2"), "observe_current", "0")
        result = model.heat_window(solution, 0, "20", {"outdoor_c": "16", "internal_kw": "1.2"})
        self.assertEqual(result["status"], "certified_refused")
        self.assertFalse(result["mathematical_policy_exists"])
        self.assertEqual(result["refusal_scope"], "universal_pre_observation_state_domain")
        self.assertTrue(result["realization_specific_feasibility_not_evaluated"])

    def test_forged_kernel_and_context_are_recomputed(self):
        solution = model.minimum_cap(card(), forcing(), "observe_current", ".02")
        solution["capped_kernel"]["inner"][0] = ["19.5", "20.5"]
        with self.assertRaisesRegex(ValueError, "kernel differs"):
            model.heat_window(solution, 0, "20", {"outdoor_c": "10", "internal_kw": "1"})
        solution = model.minimum_cap(card(), forcing(), "observe_current", ".02")
        solution["context"]["forcing"]["rows"][0]["internal_kw"] = ".9"
        with self.assertRaisesRegex(ValueError, "identity differs"):
            model.heat_window(solution, 0, "20", {"outdoor_c": "10", "internal_kw": ".9"})

    def test_selected_kernel_cap_must_match_declared_bracket_role(self):
        solution = model.minimum_cap(card(), forcing(), "observe_current", ".02")
        self.assertEqual(solution["cap_upper_kw"], ".02")
        solution["capped_kernel"] = deepcopy(solution["baseline_kernel"])
        with self.assertRaisesRegex(ValueError, "selected cap differs"):
            model.heat_window(solution, 0, "20", {"outdoor_c": "10", "internal_kw": "1"})
        solution = model.minimum_cap(card(), forcing(), "observe_current", ".02")
        solution["cap_lower_kw"] = solution["cap_upper_kw"] = "13"
        solution["capped_kernel"] = deepcopy(solution["baseline_kernel"])
        with self.assertRaisesRegex(ValueError, "standby analysis differs"):
            model.heat_window(solution, 0, "20", {"outdoor_c": "10", "internal_kw": "1"})


if __name__ == "__main__":
    unittest.main()
