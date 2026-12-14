"""Authored analytic/conservation cases, never measured observations."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("thermal_admission", HERE/"thermal_admission.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def inputs():
    plant = {"rated_kw":16., "backup_kw":6., "pump_kw":.12, "fan_kw":.08,
             "control_kw":.02, "flow_max_kg_s":2., "storage_kwh":6.,
             "storage_power_kw":6., "loss_per_h":.01,
             "charge_efficiency":.95, "discharge_efficiency":.95,
             "heating":{"source_c":[-10.,10.], "supply_c":[30.,40.],
                        "cop":[[3.,3.],[3.,3.]]}}
    scenario = {"target_c":20., "initial_c":20., "capacitance_kwh_k":5.,
                "conductance_kw_k":.2, "supply_c":35., "return_c":30.}
    row = {"start_utc":"2026-01-01T00:00:00Z", "end_utc":"2026-01-01T01:00:00Z",
           "forecast_issued_utc":"2026-01-01T00:00:00Z", "outdoor_c":0.,
           "internal_kw":.5, "price_eur_kwh":.12}
    return plant, scenario, row


def hour_fixture():
    p, s, r = inputs()
    h = {"hour_index":0, **r, "cop":3., "required_useful_heat_kw":3.5, "edges":[]}
    for source in range(7):
        for target in range(7):
            edge = m.reconstruct(p, s, r, source, target)
            edge.pop("cop"); edge.pop("required_useful_heat_kw")
            edge["edge_id"] = m.digest(edge)
            h["edges"].append(edge)
    return p, s, r, h


def matrix_fixture():
    """Constant analytic unit matrix, distinct from registered forcing worlds."""
    p, base, _ = inputs()
    p.update(units={"power":"kW", "energy":"kWh", "temperature":"degC", "flow":"kg/s"},
             schema_version="0.1.0", heat_recovery=False)
    path = {"hours":48, "initial_state":0, "terminal_state":0,
            "initial_zone_temperature_c":20., "terminal_zone_temperature_c":20.,
            "complete_electrical_delivery_required":True}
    protocol = {"path_requirements":path, "physical_asset_id":"analytic-asset",
                "control_owner":"analytic-owner", "control_variable":"analytic-store"}
    cases = []
    for name in ("heating-mild", "heating-cold", "heating-warm"):
        s = deepcopy(base)
        s.update(scenario_id=name, units={"power":"kW", "energy":"kWh", "temperature":"degC", "time":"UTC"},
                 schema_version="0.1.0", source_timezone="UTC", source_ids=["analytic-unit-fixture"],
                 use_case="heating", sensor_bias_c=0., map_factor=1., actuator_delay=0,
                 initial_store_kwh=0., terminal_store_kwh=0., intervals=[])
        hours = []
        for i in range(48):
            _, _, row = inputs()
            start = m.instant(row["start_utc"])
            stamp = lambda t:t.isoformat().replace("+00:00", "Z")
            row.update(start_utc=stamp(start+m.timedelta(hours=i)), end_utc=stamp(start+m.timedelta(hours=i+1)), forecast_outdoor_c=0.)
            s["intervals"].append(row)
            hour = {"hour_index":i, **{k:v for k,v in row.items() if k != "forecast_outdoor_c"},
                    "cop":3., "required_useful_heat_kw":3.5, "edges":[]}
            for a in range(7):
                for b in range(7):
                    edge = m.reconstruct(p, s, row, a, b)
                    edge.pop("cop"); edge.pop("required_useful_heat_kw")
                    edge["edge_id"] = m.digest(edge); hour["edges"].append(edge)
            hours.append(hour)
        cases.append({"scenario_id":name, "plant":deepcopy(p), "scenario":s,
                      "plant_configuration_sha256":m.digest(p), "forcing_sha256":m.digest(s["intervals"]),
                      "hours":hours, **{k:protocol[k] for k in ("physical_asset_id", "control_owner", "control_variable")}})
    value = {"schema":m.SOURCE, "protocol":protocol, "protocol_sha256":m.digest(protocol),
             "source_binding":{"analytic_unit_fixture":True}, "path_requirements":path,
             "units":{"power":"kW", "electrical_energy":"kWh", "thermal_energy":"kWh_th", "temperature":"degC", "flow":"kg/s", "time":"UTC"},
             "scheduled_cases":3, "scheduled_hours":144, "scheduled_transitions":7056, "attempted_transitions":7056,
             "cases":cases, "evidence_class":"simulated", "empirical_validation":False, "control_authority":"none"}
    value["artifact_id"] = m.digest(value)
    contract = {"producer_protocol_sha256":value["protocol_sha256"], "source_binding":value["source_binding"],
                "path_requirements":path, "start_utc":"2026-01-01T00:00:00Z", "case_order":[c["scenario_id"] for c in cases],
                "cases":{c["scenario_id"]:{"scenario_sha256":m.digest(c["scenario"]), "plant_configuration_sha256":c["plant_configuration_sha256"], "forcing_sha256":c["forcing_sha256"]} for c in cases},
                **{k:protocol[k] for k in ("physical_asset_id", "control_owner", "control_variable")}}
    return value, contract


def reidentify(value):
    value["artifact_id"] = m.digest({k:v for k,v in value.items() if k != "artifact_id"})
    return value


def seal_for(raw, value):
    return {"schema":"en05-thermal-transition-input-seal/1.0.0", "source_contract_sha256":m.BINDING_SHA256,
            "producer_payload_file_sha256":hashlib.sha256(raw).hexdigest(),
            "producer_payload_canonical_sha256":m.digest(value), "producer_artifact_id":value["artifact_id"]}


class AnalyticReconstruction(unittest.TestCase):
    def test_zero_store_exact_equilibrium_and_power(self):
        p, s, r = inputs(); x = m.reconstruct(p, s, r, 0, 0)
        self.assertAlmostEqual(x["required_useful_heat_kw"], 3.5)
        self.assertEqual(x["temperature_after_c"], 20.)
        self.assertAlmostEqual(x["envelope_exchange_kwh"], -4.)
        self.assertAlmostEqual(x["electrical_kw"], 3.5/3+.22)
        self.assertAlmostEqual(x["action"]["flow_kg_s"], 3.5/20.9)
        self.assertTrue(x["valid"])

    def test_charge_efficiency_and_maintenance_are_not_idle(self):
        p, s, r = inputs(); x = m.reconstruct(p, s, r, 0, 1)
        self.assertAlmostEqual(x["action"]["charge_kw"], 20/19)
        self.assertAlmostEqual(x["loss_kwh"], 1/19)
        self.assertAlmostEqual(x["electrical_kw"], (3.5+20/19)/3+.22)
        y = m.reconstruct(p, s, r, 4, 4)
        self.assertAlmostEqual(y["action"]["charge_kw"], .04/.95)
        self.assertEqual(y["action"]["discharge_kw"], 0)
        self.assertAlmostEqual(y["store_after_kwh"], 4.)

    def test_near_zero_source_float_branch_preserves_auxiliary_on(self):
        p, s, r = inputs()
        r.update(outdoor_c=-10., internal_kw=2.238)
        x = m.reconstruct(p, s, r, 4, 0)
        algebra = .2*(20-(-10.))-2.238
        self.assertLessEqual(algebra-x["action"]["discharge_kw"], 0.)
        self.assertEqual(x["required_useful_heat_kw"], 3.7620000000000022)
        self.assertGreater(x["required_production_kw"], 0.)
        self.assertGreater(x["action"]["heat_kw"], 0.)
        self.assertEqual(x["auxiliary_kw"], .22)
        self.assertTrue(x["valid"])

    def test_discharge_and_conservation(self):
        p, s, r = inputs(); x = m.reconstruct(p, s, r, 4, 2)
        self.assertAlmostEqual(x["action"]["discharge_kw"], 1.862)
        self.assertAlmostEqual(x["required_production_kw"], 1.638)
        self.assertAlmostEqual(x["loss_kwh"], .138)
        self.assertAlmostEqual(x["store_after_kwh"], 2.)
        self.assertAlmostEqual(x["thermal_balance_residual_kwh"], 0.)
        self.assertAlmostEqual(x["zone_delta_kwh"], 0.)

    def test_backup_and_flow_capacity_and_control(self):
        p, s, r = inputs(); s["conductance_kw_k"] = 1.; r["internal_kw"] = 0.
        x = m.reconstruct(p, s, r, 0, 0)
        self.assertEqual(x["action"]["heat_kw"], 16.)
        self.assertAlmostEqual(x["backup_electrical_kw"], 4.)
        self.assertAlmostEqual(x["electrical_kw"], 16/3+4+.22)
        s["conductance_kw_k"] = 1.15
        y = m.reconstruct(p, s, r, 0, 0)
        self.assertIn("original_action_invalid", y["rejections"])
        self.assertEqual(y["original_validation_error"], "backup capacity")
        s["conductance_kw_k"] = .025; r["internal_kw"] = .5
        z = m.reconstruct(p, s, r, 0, 0)
        self.assertEqual(z["electrical_kw"], .02)
        self.assertEqual(z["action"]["flow_kg_s"], 0.)

    def test_invalid_overdelivery_retained_without_temperature_reset(self):
        p, s, r = inputs(); x = m.reconstruct(p, s, r, 6, 0)
        self.assertLess(x["required_production_kw"], 0.)
        self.assertEqual(x["action"]["heat_kw"], 0.)
        self.assertGreater(x["temperature_after_c"], 20.)
        self.assertEqual(x["rejections"], ["negative_production", "fixed_useful_service", "fixed_temperature"])
        self.assertFalse(x["valid"])
        y = m.reconstruct(p, s, r, 0, 6)
        self.assertEqual(y["original_validation_error"], "storage power")

    def test_bilinear_knots_midpoint_no_extrapolation(self):
        table = {"source_c":[-10.,10.], "supply_c":[30.,40.], "cop":[[2.,4.],[4.,6.]]}
        self.assertEqual(m.interpolate(table, -10, 30), 2.)
        self.assertEqual(m.interpolate(table, 0, 35), 4.)
        with self.assertRaises(ValueError): m.interpolate(table, -11, 35)

    def test_domain_time_nonfinite_integer_and_precision(self):
        p, s, r = inputs()
        for state in (True, 1., -1, 7):
            with self.assertRaises(ValueError): m.reconstruct(p, s, r, state, 0)
        for value in (float("nan"), float("inf"), True, 10**1000):
            with self.assertRaises(ValueError): m.number(value, "fixture")
        for stamp in ("2026-01-01T00:00:00+00:60", "2026-01-01T00:00:00.1Z", "2026-01-01T00:00:00"):
            with self.assertRaises(ValueError): m.instant(stamp)
        r["forecast_issued_utc"] = r["end_utc"]
        with self.assertRaises(ValueError): m.reconstruct(p, s, r, 0, 0)


class MatrixChecks(unittest.TestCase):
    def test_complete_hour_preserves_valid_and_refused(self):
        p, s, r, h = hour_fixture(); result = m.check_hour(p, s, r, h, 0)
        self.assertEqual(sum(result.values()), 49)
        self.assertGreater(result["valid"], 0)
        self.assertGreater(result["refused"], 0)

    def test_omitted_duplicate_reordered_or_numeric_forgery_denies(self):
        p, s, r, original = hour_fixture()
        mutations = [lambda h:h["edges"].pop(),
                     lambda h:h["edges"].__setitem__(1, deepcopy(h["edges"][0])),
                     lambda h:h["edges"].reverse(),
                     lambda h:h["edges"][0].__setitem__("electrical_kw", 0.),
                     lambda h:h["edges"][-1]["action"].__setitem__("charge_kw", 0.),
                     lambda h:h["edges"][42].__setitem__("valid", True),
                     lambda h:h.__setitem__("cop", 300.),
                     lambda h:h.__setitem__("forecast_issued_utc", r["end_utc"])]
        for mutate in mutations:
            h = deepcopy(original); mutate(h)
            # Rehash so numerical/domain tests do not merely catch a stale ID.
            for edge in h["edges"]:
                edge["edge_id"] = m.digest({k:v for k,v in edge.items() if k != "edge_id"})
            with self.assertRaises(ValueError): m.check_hour(p, s, r, h, 0)

    def test_duplicate_json_and_nonfinite_json_refused(self):
        for raw in ('{"x":1,"x":2}', '{"x":NaN}'):
            with self.assertRaises(ValueError): m.strict_json(raw)


class WholeMatrixAndPublicBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value, cls.contract = matrix_fixture()

    def test_full_analytic_matrix_and_public_seal_gate(self):
        raw = m.canonical(self.value)+b"\n"
        seal = seal_for(raw, self.value)
        # The unit-only contract is explicitly injected; it cannot be accepted
        # by the real fixed source_contract() used by production admission.
        with patch.object(m, "source_contract", return_value=self.contract):
            result = m.admit(raw, seal, m.digest(seal))
            self.assertTrue(result["admitted"])
            self.assertEqual(result["counts"]["verified_edges"], 7056)
            self.assertEqual(result["cases"], self.value["cases"])
            denied = m.admit(raw+b" ", seal, m.digest(seal))
            self.assertFalse(denied["admitted"])
            self.assertEqual(denied["cases"], self.value["cases"])
            denied = m.admit(raw, seal, "0"*64)
            self.assertFalse(denied["admitted"])

    def test_whole_matrix_missing_duplicate_and_physical_forgery_retained(self):
        mutations = [lambda v:v["cases"].pop(),
                     lambda v:v["cases"][0]["hours"].pop(),
                     lambda v:v["cases"][0]["hours"].__setitem__(1, deepcopy(v["cases"][0]["hours"][0])),
                     lambda v:v["cases"][0].__setitem__("control_owner", "other-owner"),
                     lambda v:v.__setitem__("source_binding", {"forged":True}),
                     lambda v:v.__setitem__("attempted_transitions", True)]
        for mutate in mutations:
            value = deepcopy(self.value); mutate(value); reidentify(value)
            _, issues = m.check_graph(value, self.contract)
            self.assertTrue(issues)
        value = deepcopy(self.value)
        edge = value["cases"][0]["hours"][0]["edges"][0]
        edge["electrical_kw"] = 0.
        edge["edge_id"] = m.digest({k:v for k,v in edge.items() if k != "edge_id"})
        reidentify(value); raw = m.canonical(value); seal = seal_for(raw, value)
        with patch.object(m, "source_contract", return_value=self.contract):
            result = m.admit(raw, seal, m.digest(seal))
        self.assertFalse(result["admitted"])
        self.assertEqual(result["cases"][0]["hours"][0]["edges"][0]["electrical_kw"], 0.)
        self.assertEqual(len(result["cases"][0]["hours"][0]["edges"]), 49)
        self.assertLess(result["counts"]["verified_edges"], 7056)

    def test_registered_contract_drift_and_loaded_source_refuse(self):
        self.assertEqual(m.source_contract()["case_order"], ["heating-mild", "heating-cold", "heating-warm"])
        with patch.object(m, "BINDING_SHA256", "0"*64):
            with self.assertRaises(ValueError): m.source_contract()
        with patch.object(m, "LOADED_SHA256", "0"*64):
            with self.assertRaises(ValueError): m.admit(b"{}", {}, "0"*64)

    def test_equivalent_raw_encoding_does_not_replace_registered_input(self):
        raw = m.canonical(self.value); seal = seal_for(raw, self.value)
        pretty = json.dumps(self.value, indent=1).encode()
        self.assertEqual(m.digest(json.loads(pretty)), seal["producer_payload_canonical_sha256"])
        with patch.object(m, "source_contract", return_value=self.contract):
            result = m.admit(pretty, seal, m.digest(seal))
        self.assertFalse(result["admitted"])

    def test_malformed_input_denial_can_retain_a_sidecar_without_parent(self):
        raw = b'{"x":1,"x":2}'
        seal = {"schema":"en05-thermal-transition-input-seal/1.0.0", "source_contract_sha256":m.BINDING_SHA256,
                "producer_payload_file_sha256":hashlib.sha256(raw).hexdigest(),
                "producer_payload_canonical_sha256":"0"*64, "producer_artifact_id":"0"*64}
        with patch.object(m, "source_contract", return_value=self.contract):
            result = m.admit(raw, seal, m.digest(seal))
        self.assertFalse(result["admitted"])
        self.assertIsNone(result["producer_artifact_id"])
        study_spec = importlib.util.spec_from_file_location("admission_study", HERE/"study.py")
        study = importlib.util.module_from_spec(study_spec)
        with patch.dict(sys.modules, {"thermal_admission":m}):
            study_spec.loader.exec_module(study)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"denial.json"
            m.write_new(path, result)
            sidecar = study.envelope(path, result)
        self.assertEqual(sidecar["provenance"]["parent_artifact_ids"], [])
        self.assertEqual(sidecar["payload_sha256"], hashlib.sha256(m.canonical(result)+b"\n").hexdigest())


if __name__ == "__main__":
    unittest.main()
