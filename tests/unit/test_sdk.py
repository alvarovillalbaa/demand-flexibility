"""T2: original synthetic fixtures. No services, databases or real customer data."""
from copy import deepcopy
import itertools
import math
import unittest
from demand_flexibility import compose, estimate, schedule, verify
from demand_flexibility.aggregation import availability_prediction
from demand_flexibility.assets import digest, reference
from demand_flexibility.counterfactuals import realize
from demand_flexibility.envelopes import validate_envelope
from demand_flexibility.fixtures import calibration, case, disturbance, stressed_case
from demand_flexibility.scheduling import objective, optimize_asset, request_for
from demand_flexibility.verification import trajectory

PROTOCOL = {"baseline_id": "reference-v1", "minimum_recovery_s": 86400, "minimum_baseline_kw": 0.01}


def setup(c=None):
    c = c or case(1)
    s, assets = c["scenario"], c["assets"]
    p = compose([estimate(a, s, s["steps"]) for a in assets], calibration(assets))
    begin, end = s["event"]
    baseline = [s["uncontrolled_kw"][t] + sum(reference(a, s)[t] for a in assets) for t in range(s["steps"])]
    return c, p, request_for(s, max(baseline[begin:end]))


class Models(unittest.TestCase):
    def test_reference_satisfies_all_asset_classes(self):
        for i in (0, 1, 25):
            c = case(i)
            for a in c["assets"]:
                check = trajectory(a, reference(a, c["scenario"]), c["scenario"])
                self.assertTrue(check["valid"], check["violations"])
                self.assertLess(check["max_normalized_residual"], 0.001)

    def test_analytic_charger_losses_and_energy(self):
        c = case(1)
        a, s = c["assets"][2], c["scenario"]
        result = trajectory(a, reference(a, s), s)
        self.assertAlmostEqual(result["useful_input_kwh"], 3)
        self.assertAlmostEqual(result["input_kwh"], 3 / 0.9)
        self.assertAlmostEqual(result["conversion_loss_kwh"], 3 / 0.9 - 3)

    def test_noninterruptible_job_rejected_but_interruptible_allowed(self):
        c = case(1)
        a, s = c["assets"][1], c["scenario"]
        values = [0.0] * s["steps"]
        for t in (6, 7, 9, 10):
            values[t] = 2.0
        self.assertFalse(trajectory(a, values, s)["valid"])
        a["interruptible"] = True
        self.assertTrue(trajectory(a, values, s)["valid"])

    def test_pointwise_bounds_are_not_temporal_feasibility(self):
        c, p, req = setup()
        plan = schedule(req, p, temporal=False)
        self.assertGreater(len(plan["rejected_asset_ids"]), 0)
        for a in c["assets"]:
            self.assertTrue(trajectory(a, plan["power_kw"][a["asset_id"]], c["scenario"])["valid"])

    def test_dp_matches_exhaustive_small_job(self):
        c = case(1)
        a, s = deepcopy(c["assets"][1]), deepcopy(c["scenario"])
        s.update(steps=5, event=[1, 3], heat_units=[1] * 5, uncontrolled_kw=[2, 3, 4, 2, 1])
        a.update(arrival=0, deadline=5, required_units=4, available=[True] * 5)
        result = optimize_asset(a, s, s["uncontrolled_kw"], [0] * 5, 0, True)
        candidates = [list(v) for v in itertools.product((0.0, 2.0), repeat=5)
                      if trajectory(a, list(v), s)["valid"]]
        score = lambda v: objective([v[t] + s["uncontrolled_kw"][t] for t in range(5)], s)
        self.assertAlmostEqual(score(result), min(map(score, candidates)))

    def test_unavailable_period_and_deadline_rejected(self):
        c = case(1)
        a, s = c["assets"][2], c["scenario"]
        values = reference(a, s)
        a["available"][a["arrival"]] = False
        self.assertFalse(trajectory(a, values, s)["valid"])
        self.assertFalse(trajectory(a, [0] * s["steps"], s)["valid"])


class Contracts(unittest.TestCase):
    def test_duplicate_ids_and_cross_system_exports(self):
        c, p, _ = setup()
        original = p["envelopes"][0]
        with self.assertRaises(ValueError):
            compose([original, original], p["uncertainty"])
        a = deepcopy(c["assets"][0])
        a.update(asset_id="other-export", control_owner="energy-orchestration")
        alias = estimate(a, c["scenario"], c["scenario"]["steps"])
        with self.assertRaisesRegex(ValueError, "ownership"):
            compose([original, alias], p["uncertainty"])

    def test_stale_state_availability_version_and_units(self):
        _, p, _ = setup()
        for change in ("state", "availability", "version", "units", "expiry"):
            e = deepcopy(p["envelopes"][0])
            if change == "state": e["asset"]["initial_units"] = 0
            if change == "availability": e["asset"]["available"][2] = False
            if change == "version": e["schema_version"] = "2"
            if change == "units": e["units"]["power"] = "W"
            if change == "expiry": e["valid_until_utc"] = e["valid_from_utc"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_envelope(e)

    def test_time_gaps_nonfinite_and_invalid_initial_state(self):
        c = case(1)
        for change in ("gap", "nan", "initial", "timezone", "resolution"):
            cc = deepcopy(c)
            if change == "gap": cc["scenario"]["uncontrolled_kw"].pop()
            if change == "nan": cc["scenario"]["uncontrolled_kw"][0] = math.nan
            if change == "initial": cc["assets"][0]["initial_units"] = 99
            if change == "timezone": cc["scenario"]["start_utc"] = "2030-01-01T00:00:00"
            if change == "resolution": cc["scenario"]["simulator_s"] = 601
            with self.subTest(change=change), self.assertRaises(ValueError):
                estimate(cc["assets"][0], cc["scenario"], cc["scenario"]["steps"])

    def test_inputs_are_not_mutated(self):
        c, p, req = setup()
        before = digest([c, p, req])
        schedule(req, p)
        self.assertEqual(before, digest([c, p, req]))

    def test_unregistered_counterfactual_and_bad_request_rejected(self):
        _, p, req = setup()
        for key, value in (("baseline_id", "inflated"), ("interval_s", 60),
                           ("requested_reduction_kw", -1), ("notice_time_utc", "2031-01-01T00:00:00Z")):
            bad = {**req, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                schedule(bad, p)

    def test_invalid_fallback_fails_closed(self):
        c = case(1)
        c["assets"][2]["available"] = [False] * c["scenario"]["steps"]
        _, p, req = setup(c)
        with self.assertRaisesRegex(ValueError, "fallback"):
            schedule(req, p)


class Delivery(unittest.TestCase):
    def test_rule_recovers_thermal_service_after_activation(self):
        c, p, req = setup()
        plan = schedule(req, p, controller="rule")
        self.assertEqual(plan["rejected_asset_ids"], [])
        d = {"stress": "nominal"}
        result = verify(plan, {"scenario": realize(c["scenario"], d), "disturbance": d}, PROTOCOL)
        self.assertTrue(result["service_complete"])
        self.assertGreater(result["rebound_kwh"], 0)

    def test_rebound_and_preconditioning_identity(self):
        c, p, req = setup()
        plan = schedule(req, p)
        s = c["scenario"]
        d = {"stress": "nominal"}
        result = verify(plan, {"scenario": realize(s, d), "disturbance": d}, PROTOCOL)
        self.assertTrue(result["service_complete"])
        self.assertAlmostEqual(result["total_horizon_energy_change_kwh"],
                               result["preconditioning_kwh"] + result["rebound_kwh"] - result["event_reduction_kwh"])
        self.assertEqual(result["recovery_horizon_s"], 86400)
        self.assertGreater(result["event_peak_reduction_kw"], 0)

    def test_reference_is_zero_treatment_under_all_disturbances(self):
        from demand_flexibility.fixtures import STRESSES
        for stress in STRESSES:
            c, p, req = setup(stressed_case(case(1), stress))
            d = disturbance(c, stress)
            result = verify(schedule(req, p, controller="reference"),
                            {"scenario": realize(c["scenario"], d), "disturbance": d}, PROTOCOL)
            self.assertAlmostEqual(result["total_horizon_energy_change_kwh"], 0)
            self.assertAlmostEqual(result["event_peak_reduction_kw"], 0)

    def test_all_optout_withdraws_offer_and_keeps_service(self):
        c, p, req = setup()
        d = {"stress": "correlated_optout", "optout_ids": [a["asset_id"] for a in c["assets"]]}
        result = verify(schedule(req, p), {"scenario": realize(c["scenario"], d), "disturbance": d}, PROTOCOL)
        self.assertGreater(result["offered_mean_reduction_kw"], result["available_offer_kw"])
        self.assertTrue(result["availability_flags"])
        self.assertTrue(result["service_complete"])

    def test_tampered_powers_baseline_and_realization_rejected(self):
        c, p, req = setup()
        plan = schedule(req, p)
        cf = {"scenario": c["scenario"], "disturbance": {"stress": "nominal"}}
        for change in ("power", "baseline", "realization", "notice"):
            pp, cc = deepcopy(plan), deepcopy(cf)
            if change == "power": pp["power_kw"]["charge-1"] = [0] * c["scenario"]["steps"]
            if change == "baseline": pp["baseline_power_kw"]["thermal-1"][8] += 1
            if change == "realization": cc["scenario"]["heat_units"][8] += 1
            if change == "notice": pp["request"]["notice_time_utc"] = "2031-01-01T00:00:00Z"
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(pp, cc, PROTOCOL)

    def test_correlation_is_retained_not_summed_as_marginal_bounds(self):
        capacities = {"a": 1, "b": 1, "c": 1}
        rows = [{"a": False, "b": False, "c": False}] * 2 + [{"a": True, "b": True, "c": True}] * 8
        joint = availability_prediction(capacities, 1, {"method": "joint_empirical", "samples": rows})
        independent = availability_prediction(capacities, 1, {"method": "independent", "samples": rows})
        self.assertAlmostEqual(joint["probability_meeting_request"], 0.8)
        self.assertAlmostEqual(independent["probability_meeting_request"], 0.992)
        self.assertEqual(joint["reduction_interval_kw"], [0, 3])
        self.assertEqual(independent["reduction_interval_kw"], [1, 3])


if __name__ == "__main__":
    unittest.main()
