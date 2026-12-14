"""Authored inputs only; no parent model imports or registered executions."""

from copy import deepcopy
from decimal import Context, Decimal, Inexact, ROUND_UP, localcontext
from fractions import Fraction
import unittest
from unittest.mock import patch

import execution as model


def card(n=1, checkpoints=None):
    return dict(deepcopy(model.FIXED_CARD), checkpoint_indices=checkpoints or [n])


def forcing_row(index=0, wo="0", wg="0"):
    return {"index": index, "outdoor_c": "10", "internal_kw": "1",
            "outdoor_halfwidth_K": wo, "internal_halfwidth_kw": wg}


def source_case(n=1, mode="observe_current", epsilon=".02", checkpoints=None, wo="0", wg="0"):
    """Hand-authored conservative intervals, not a cap-search result."""
    c = card(n, checkpoints)
    f = {"case_id": "authored-parent", "rows": [forcing_row(i, wo, wg) for i in range(n)]}
    pins = {"card": model.digest(c), "forcing": model.digest(f),
            "request": model.digest({"mode": mode, "epsilon_c": epsilon})}
    layers = [["19.5", "20.04"] for _ in range(n + 1)]
    for i in c["checkpoint_indices"]:
        layers[i] = [str(Decimal(20) - Decimal(epsilon)), str(Decimal(20) + Decimal(epsilon))]
    def kernel(cap):
        return {"schema": "en05-causal-thermal-kernel/1.0.0", "case_id": f["case_id"],
                "mode": mode, "epsilon_c": epsilon, "status": "certified_feasible",
                "event_cap_kw": cap, "inner": deepcopy(layers), "outer": deepcopy(layers),
                "input_sha256": pins, "source_sha256": "authored-source"}
    analysis = {"schema": "en05-causal-thermal-analysis/1.0.0", "case_id": f["case_id"],
                "mode": mode, "epsilon_c": epsilon, "status": "standby_feasible",
                "context": {"card": c, "forcing": f}, "input_sha256": pins, "source_sha256": "authored-source",
                "baseline_kernel": kernel("13"), "capped_kernel": kernel(".02"), "lower_kernel": None,
                "cap_lower_kw": ".02", "cap_upper_kw": ".02"}
    return {"case_id": "authored-contract", "parent_case_id": f["case_id"], "mode": mode,
            "epsilon_c": epsilon, "status": analysis["status"], "result": analysis,
            "physical_asset_id": "t2-heating-plant-001", "control_variable": "heat-pump-and-thermal-store"}


def select(**changes):
    args = {"card": card(), "mode": "observe_current", "index": 0,
            "temperature_c": "20", "temperature_interval_c": ["20", "20"],
            "next_inner_c": ["19.98", "20.02"], "event_cap_kw": "13", "epsilon_c": ".02",
            "forcing_row": forcing_row(), "observed_current": {"outdoor_c": "10", "internal_kw": "1"}}
    args.update(changes)
    return model.select_heat(**args)


def advance(**changes):
    args = {"card": card(), "temperature_c": "20", "temperature_interval_c": ["20", "20"],
            "heat_kw": "1", "actual_outdoor_c": "10", "actual_internal_kw": "1", "cap_kw": "13"}
    args.update(changes)
    return model.plant_step(**args)


class ExecutionTests(unittest.TestCase):
    def test_off_priority_and_finite_midpoint(self):
        off = select(next_inner_c=["19.5", "20.04"])
        self.assertEqual((off["selection"], off["heat_kw"]), ("strict_off", "0"))
        on = select()
        self.assertEqual(on["selection"], "strict_midpoint")
        lo, hi = map(Fraction, on["inner_heat_kw"])
        self.assertLessEqual(lo, Fraction(on["heat_kw"]))
        self.assertLessEqual(Fraction(on["heat_kw"]), hi)

    def test_commitment_rejects_actual_observation_and_uses_full_box(self):
        row = forcing_row(wo="1", wg=".2")
        with self.assertRaisesRegex(ValueError, "cannot receive current realized"):
            select(mode="commit_all_heat", forcing_row=row)
        common = select(mode="commit_all_heat", forcing_row=row, observed_current=None)
        self.assertEqual(common["status"], "selected")
        actual = [advance(heat_kw=common["heat_kw"], actual_outdoor_c=o, actual_internal_kw=g)
                  for o, g in (("9", ".8"), ("11", "1.2"))]
        for result in actual:
            self.assertTrue(model.subset(model.interval(result["temperature_after_interval_c"]), (Fraction("19.98"), Fraction("20.02"))))
        self.assertNotEqual(actual[0]["point_electrical_kw"], actual[1]["point_electrical_kw"])

    def test_observed_controls_may_change_after_current_revelation(self):
        row = forcing_row(wo="1", wg=".2")
        cold = select(forcing_row=row, observed_current={"outdoor_c": "9", "internal_kw": ".8"})
        warm = select(forcing_row=row, observed_current={"outdoor_c": "11", "internal_kw": "1.2"})
        self.assertNotEqual(cold["heat_kw"], warm["heat_kw"])
        with self.assertRaisesRegex(ValueError, "requires exact current"):
            select(observed_current=None)

    def test_exact_holding_preserves_state_and_zero_energy_change(self):
        result = advance()
        self.assertEqual(result["temperature_after_interval_c"], ["20", "20"])
        self.assertEqual(result["temperature_after_c"], "20")
        self.assertEqual(result["point_zone_delta_kwh"], "0")
        self.assertEqual(result["equilibrium_offset_exact"], {"numerator": "0", "denominator": "1"})
        self.assertTrue(result["balance_supported"])

    def test_positive_heat_never_uses_standby_auxiliary_branch(self):
        zero, tiny = advance(heat_kw="0"), advance(heat_kw="1e-100")
        self.assertEqual(zero["point_active_aux_kw"], "0")
        self.assertEqual(Fraction(tiny["point_active_aux_kw"]), Fraction(".2"))
        self.assertEqual(Fraction(zero["point_control_kw"]), Fraction(".02"))
        self.assertEqual(Fraction(tiny["point_active_aux_electrical_kwh"]), Fraction(".05"))

    def test_point_energy_rounding_is_distinct_from_true_physical_interval(self):
        result = advance(heat_kw="1e-100", actual_outdoor_c="15", actual_internal_kw="1")
        self.assertEqual(result["temperature_after_c"], "20")
        self.assertEqual(result["point_zone_delta_kwh"], "0")
        self.assertGreater(Fraction(result["interval_zone_delta_kwh"][0]), 0)
        self.assertEqual(Fraction(result["point_active_aux_kw"]), Fraction(".2"))

    def test_true_thermal_ledgers_enclose_independent_high_precision_solution(self):
        result = advance(heat_kw="2", temperature_c="19.9", temperature_interval_c=["19.9", "19.9"])
        ctx = Context(prec=160)
        a = Fraction(ctx.exp(Decimal("-.01")))
        theta, t, c, h, dt = Fraction(25), Fraction("19.9"), Fraction(5), Fraction(".2"), Fraction(".25")
        delta = c * (1 - a) * (theta - t)
        integral = theta * dt + (t - theta) * c / h * (1 - a)
        envelope = h * (10 * dt - integral)
        for key, value in (("zone_delta_kwh", delta), ("envelope_exchange_kwh", envelope)):
            lo, hi = map(Fraction, result["interval_" + key])
            self.assertLessEqual(lo, value)
            self.assertLessEqual(value, hi)
        self.assertEqual(delta, Fraction(2) * dt + dt + envelope)
        self.assertLess(abs(Fraction(result["point_balance_residual_kwh"])), Fraction("1e-40"))

    def test_zone_energy_interval_retains_initial_state_correlation(self):
        lo, hi = str(Decimal(20) - Decimal("1e-20")), str(Decimal(20) + Decimal("1e-20"))
        result = advance(temperature_interval_c=[lo, hi])
        zl, zh = map(Fraction, result["interval_zone_delta_kwh"])
        self.assertLess(zh - zl, Fraction("1e-20"))
        again = advance(temperature_c=result["temperature_after_c"], temperature_interval_c=result["temperature_after_interval_c"])
        self.assertNotEqual(again["temperature_after_interval_c"], ["20", "20"])

    def test_eps0_outward_support_fallback_is_checkpoint_only(self):
        result = select(temperature_c="19.9", temperature_interval_c=["19.9", "19.9"], next_inner_c=["20", "20"], epsilon_c="0")
        self.assertEqual(result["selection"], "checkpoint_support_only")
        self.assertIsNone(result["inner_heat_kw"])
        self.assertFalse(result["strict_selection"])
        self.assertTrue(result["support_only"])
        positive = select(temperature_c="19.9", temperature_interval_c=["19.9", "19.9"], next_inner_c=["20", "20"])
        self.assertEqual(positive["status"], "selection_unresolved")
        intermediate = select(card=card(2), temperature_c="19.9", temperature_interval_c=["19.9", "19.9"], next_inner_c=["20", "20"], epsilon_c="0")
        self.assertEqual(intermediate["status"], "selection_unresolved")

    def test_nominal_committed_fallback_uses_known_singleton_box(self):
        known = select(mode="commit_all_heat", observed_current=None, temperature_c="19.9",
                       temperature_interval_c=["19.9", "19.9"], next_inner_c=["20", "20"], epsilon_c="0")
        self.assertEqual(known["selection"], "checkpoint_support_only")
        uncertain = select(mode="commit_all_heat", observed_current=None, forcing_row=forcing_row(wo="1", wg=".2"),
                           temperature_c="19.9", temperature_interval_c=["19.9", "19.9"], next_inner_c=["20", "20"], epsilon_c="0")
        self.assertEqual(uncertain["status"], "selection_unresolved")

    def test_source_case_and_selected_cap_roles_are_bound(self):
        case = source_case()
        case["result"]["capped_kernel"] = deepcopy(case["result"]["baseline_kernel"])
        with self.assertRaisesRegex(ValueError, "cap/arm differs"):
            model.execute(case, "center", "capped")
        case = source_case()
        case["case_id"] = "heating-mild-nominal:observe_current:eps0"
        with self.assertRaisesRegex(ValueError, "registered source case changed"):
            model.execute(case, "center", "capped")

    def test_authored_forcing_is_not_silently_rounded_before_plant(self):
        case = source_case(mode="commit_all_heat")
        analysis = case["result"]
        forcing = analysis["context"]["forcing"]
        forcing["rows"][0]["internal_kw"] = "1." + "0" * 119 + "1"
        pins = dict(analysis["input_sha256"], forcing=model.digest(forcing))
        analysis["input_sha256"] = pins
        analysis["baseline_kernel"]["input_sha256"] = pins
        analysis["capped_kernel"]["input_sha256"] = pins
        with patch.object(model, "select_heat", side_effect=AssertionError("must refuse before action")):
            with self.assertRaisesRegex(ValueError, "not exactly representable at control precision100"):
                model.execute(case, "center", "uncapped")

    def test_causal_prefix_fork_and_plant_order(self):
        case = source_case(mode="commit_all_heat", wo="1", wg=".2")
        calls = []
        real_select, real_plant = model.select_heat, model.plant_step
        def observe_select(**kwargs):
            calls.append(("select", kwargs["observed_current"]))
            return real_select(**kwargs)
        def observe_plant(**kwargs):
            calls.append(("plant", kwargs["actual_outdoor_c"]))
            return real_plant(**kwargs)
        with patch.object(model, "select_heat", side_effect=observe_select), patch.object(model, "plant_step", side_effect=observe_plant):
            cold = model.execute(case, "cold_low", "uncapped")
            warm = model.execute(case, "warm_high", "uncapped")
        self.assertEqual([name for name, _ in calls], ["select", "plant", "select", "plant"])
        self.assertIsNone(calls[0][1])
        self.assertIsNone(calls[2][1])
        self.assertEqual(cold["trace"][0]["heat_kw"], warm["trace"][0]["heat_kw"])
        self.assertEqual(cold["trace"][0]["selection_input_sha256"], warm["trace"][0]["selection_input_sha256"])
        self.assertNotEqual(cold["trace"][0]["temperature_after_c"], warm["trace"][0]["temperature_after_c"])

    def test_complete_positive_band_is_strict_and_has_all_ledgers(self):
        result = model.execute(source_case(), "center", "uncapped")
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["completion"] and result["numeric_support"] and result["strict_path_service"])
        for key in model.POWER_FIELDS + model.ENERGY_FIELDS:
            self.assertIn("point_" + key, result["trace"][0])
            self.assertIn("interval_" + key, result["trace"][0])

    def test_exact_holding_and_excursion_audits_differ(self):
        holding = model.execute(source_case(epsilon="0"), "center", "uncapped")
        self.assertEqual(holding["checkpoint_exact_audits"][0]["conclusion"], "proved_exact_identity")
        excursion = model.execute(source_case(2, epsilon="0"), "center", "uncapped")
        self.assertEqual(excursion["status"], "completed")
        self.assertTrue(excursion["numeric_support"])
        self.assertFalse(excursion["strict_path_service"])
        self.assertEqual(excursion["checkpoint_exact_audits"][0]["conclusion"], "proved_not_exact_rational_sequence")
        self.assertEqual(excursion["checkpoint_exact_audits"][0]["coefficient_count"], 2)

    def test_raw_enclosure_is_carried_through_intermediate_checkpoint(self):
        result = model.execute(source_case(4, epsilon="0", checkpoints=[2, 4]), "center", "uncapped")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["trace"][2]["temperature_before_interval_c"], result["trace"][1]["temperature_after_interval_c"])
        self.assertTrue(result["trace"][2]["support_only_checkpoint_continuation"])
        self.assertFalse(result["strict_path_service"])
        self.assertEqual([v["index"] for v in result["checkpoint_exact_audits"]], [2, 4])

    def test_source_negative_is_unavailable_without_execution(self):
        case = source_case()
        case["status"] = case["result"]["status"] = "full_cap_infeasible"
        case["result"]["capped_kernel"] = None
        with patch.object(model, "plant_step", side_effect=AssertionError("must not execute")):
            result = model.execute(case, "center", "uncapped")
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["trace"], [])
        self.assertIsNone(result["summary"])

    def test_partial_failure_keeps_successful_prefix(self):
        case = source_case(2)
        real = model.select_heat
        def fail_second(**kwargs):
            if kwargs["index"] == 1:
                return {"status": "selection_unresolved", "reason": "authored unresolved command"}
            return real(**kwargs)
        with patch.object(model, "select_heat", side_effect=fail_second):
            result = model.execute(case, "center", "uncapped")
        self.assertEqual(result["status"], "partial_unresolved")
        self.assertEqual(len(result["trace"]), 2)
        self.assertEqual(result["prefix_summary"]["completed_steps"], 1)
        self.assertIsNone(result["summary"])

    def test_failed_committed_plant_retains_postdecision_realization(self):
        with patch.object(model, "plant_step", side_effect=ValueError("authored plant failure")):
            result = model.execute(source_case(mode="commit_all_heat"), "center", "uncapped")
        self.assertEqual(result["status"], "execution_error")
        self.assertIsNone(result["trace"][0]["observed_current_at_selection"])
        self.assertEqual(result["trace"][0]["actual_outdoor_c"], "10")
        self.assertEqual(result["trace"][0]["actual_internal_kw"], "1")

    def test_private_context_is_independent_of_hostile_caller(self):
        expected = advance(heat_kw="2")
        with localcontext() as ctx:
            ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin = 2, ROUND_UP, 2, -2
            ctx.traps[Inexact] = True
            self.assertEqual(advance(heat_kw="2"), expected)

    def test_source_and_domain_refusals(self):
        with patch.object(model, "SOURCE_CONTRACT_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "source contract drift"):
                model.execute(source_case(), "center", "uncapped")
        with patch.object(model, "SOURCE_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "source drift"):
                select()
        for key, value in (("heat_kw", "-1"), ("heat_kw", "NaN"), ("cap_kw", "20"), ("actual_outdoor_c", "-11")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                advance(**{key: value})


if __name__ == "__main__":
    unittest.main()
