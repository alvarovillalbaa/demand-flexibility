from copy import deepcopy
from datetime import datetime,timedelta,timezone
import math
import unittest
from pathlib import Path
from unittest.mock import patch
import decimal
import thermal_offer

from thermal_offer import replay,cop_value,unique_controls,strict_json,digest,make_offers,SOURCE

TOL={"response_absolute":1e-8,"thermal_service_kwh":1e-6,"comfort_kh":1e-6,"terminal_kwh":1e-6,"terminal_zone_energy_kwh":1e-6,"energy_residual_kwh":1e-8}


def flat_inputs(steps=2):
    # Independent arithmetic fixture: 2.5kW useful heat at constantCOP2,
    # fixed20C room, 5Coutdoor, .5kW internal gains; not a main-study case.
    plant={"units":{"power":"kW","energy":"kWh","temperature":"degC","flow":"kg/s"},"heat_recovery":False,
           "rated_kw":16.,"backup_kw":6.,"pump_kw":.12,"fan_kw":.08,"control_kw":.02,
           "storage_kwh":6.,"storage_power_kw":6.,"loss_per_h":.01,"charge_efficiency":.95,"discharge_efficiency":.95,"flow_max_kg_s":2.,
           "heating":{"source_c":[0.,10.],"supply_c":[30.,40.],"cop":[[2.,2.],[2.,2.]]}}
    start=datetime(2026,1,1,tzinfo=timezone.utc);stamp=lambda t:t.isoformat().replace("+00:00","Z")
    rows=[{"start_utc":stamp(start+timedelta(hours=i)),"end_utc":stamp(start+timedelta(hours=i+1)),"forecast_issued_utc":stamp(start),"outdoor_c":5.,"forecast_outdoor_c":5.,"internal_kw":.5,"occupied":True} for i in range(steps)]
    scenario={"use_case":"heating","sensor_bias_c":0.,"map_factor":1.,"actuator_delay":0,
              "units":{"power":"kW","energy":"kWh","temperature":"degC","time":"UTC"},
              "capacitance_kwh_k":5.,"conductance_kw_k":.2,"initial_c":20.,"target_c":20.,"lower_c":19.5,"upper_c":20.5,
              "supply_c":35.,"return_c":30.,"initial_store_kwh":0.,"terminal_store_kwh":0.,"intervals":rows}
    actions=[{"observation_id":r["start_utc"],"end_utc":r["end_utc"],"heat_kw":2.5,"cool_kw":0.,"backup_kw":0.,"charge_kw":0.,"discharge_kw":0.,"flow_kg_s":2.5/(4.18*5),"supply_c":35.} for r in rows]
    return plant,scenario,actions


def flat_source():
    plant,scenario,actions=flat_inputs(48)
    for row in scenario["intervals"]:row["price_eur_kwh"]=.2
    reference={"trace":[{"electrical_kw":1.47,"temperature_c":20.,"store_kwh":0.,"useful_heating_kw":2.5,"required_heating_kw":2.5,"shortfall_kwh":0.,"comfort_kh":0.,"storage_loss_kwh":0.} for _ in range(48)]}
    p={"hours":48,"interval_s":3600,"event_start_hour":18,"event_end_hour":20,"recovery_end_hour":44,"selection_deadline_s":60,
       "physical_asset_id":"unit-one-plant","control_owner":"unit-owner","control_variable":"unit-thermal","start_utc":"2026-01-01T00:00:00Z","tolerances":deepcopy(TOL),
       "forcing":{"target_c":20.,"lower_c":19.5,"upper_c":20.5,"capacitance_kwh_k":5.,"conductance_kw_k":.2,"daily_outdoor_amplitude_c":0.,"day_internal_kw":.5,"night_internal_kw":.5},
       "plant":{"initial_store_kwh":0.,"terminal_store_kwh":0.,"storage_kwh":6.},
       "tariff_eur_kwh":{"night":.2,"peak":.2,"other":.2,"night_end_hour":7,"peak_hours":[16,22]},
       "information_set":"Invented flat arithmetic development fixture, not the main study",
       "arms":{"baseline":{"kind":"unit-flat"},"treatment":{"kind":"unit-flat"}},
       "cases":[{"scenario_id":name,"mean_outdoor_c":5.} for name in ("probe-a","probe-b","probe-c")]}
    cases=[]
    for spec in p["cases"]:
        s=deepcopy(scenario);s["scenario_id"]=spec["scenario_id"]
        programs=[{"arm_id":arm,"role":"matched-comparison","controller":p["arms"][arm],"actions":deepcopy(actions),"reference_response":deepcopy(reference)} for arm in ("baseline","treatment")]
        off=deepcopy(actions)
        for index in (18,19):off[index].update(heat_kw=0.,flow_kg_s=0.)
        programs.append({"arm_id":"pointwise-off","role":"registered-invalid-control-diagnostic","actions":off,"reference_response":None})
        cases.append({"scenario_id":spec["scenario_id"],"physical_asset_id":p["physical_asset_id"],"control_owner":p["control_owner"],"control_variable":p["control_variable"],"plant":plant,"plant_configuration_sha256":digest(plant),"scenario":s,"programs":programs})
    source={"schema":SOURCE,"evidence_class":"simulated","protocol":p,"protocol_sha256":digest(p),"cases":cases}
    source["artifact_id"]=digest(source);return source


class ThermalOfferTests(unittest.TestCase):
    def test_hostile_decimal_caller_does_not_change_private_balance(self):
        p,s,a=flat_inputs();expected=replay(p,s,a,TOL)
        with decimal.localcontext() as caller:
            caller.prec=2;caller.rounding=decimal.ROUND_FLOOR;caller.Emin=-2;caller.Emax=2
            for signal in caller.traps:caller.traps[signal]=True
            before=(caller.prec,caller.rounding,caller.Emin,caller.Emax,dict(caller.traps),dict(caller.flags))
            self.assertEqual(replay(p,s,a,TOL),expected)
            self.assertEqual((caller.prec,caller.rounding,caller.Emin,caller.Emax,dict(caller.traps),dict(caller.flags)),before)

    def test_loaded_consumer_source_drift_refuses_before_computing(self):
        read=Path.read_bytes;target=Path(thermal_offer.__file__).resolve()
        def changed(path):return b"edited after import" if path.resolve()==target else read(path)
        with patch.object(Path,"read_bytes",changed),self.assertRaises(ValueError):make_offers(flat_source())

    def test_whole_trajectory_offers_compute_rebound_and_retain_failed_programs(self):
        source=flat_source();before=deepcopy(source);result=make_offers(source)
        self.assertEqual(result["scheduled_programs"],9)
        self.assertEqual(len(result["offers"]),3)
        for offer in result["offers"]:
            self.assertTrue(offer["admissible"])
            self.assertEqual(offer["event_mean_reduction_kw"],0.)
            self.assertEqual(offer["signed_recovery_kwh"],0.)
        self.assertTrue(all(not p["response"]["valid"] for p in result["programs"] if p["arm_id"]=="pointwise-off"))
        self.assertEqual(source,before)

    def test_rehashed_protocol_ownership_and_forcing_mutations_are_not_admitted(self):
        for mutate in (lambda s:s["protocol"]["tolerances"].update(thermal_service_kwh=100),
                       lambda s:s["cases"][0].update(physical_asset_id="foreign"),
                       lambda s:s["cases"][0]["scenario"]["intervals"][0].update(outdoor_c=6.),
                       lambda s:s["cases"][0]["programs"][0].update(controller={"kind":"foreign"})):
            source=flat_source();mutate(source);source["protocol_sha256"]=digest(source["protocol"]);source["artifact_id"]=digest({k:v for k,v in source.items() if k!="artifact_id"})
            with self.assertRaises(ValueError):make_offers(source)

    def test_independent_closed_form_power_temperature_and_balances(self):
        p,s,a=flat_inputs();result=replay(p,s,a,TOL)
        self.assertTrue(result["valid"],result["violations"])
        self.assertAlmostEqual(result["electrical_kwh"],2*1.47,places=12)
        for row in result["trace"]:
            self.assertAlmostEqual(row["temperature_c"],20.,places=12)
            self.assertAlmostEqual(row["ambient_heat_absorbed_kw"],1.25,places=12)
            self.assertAlmostEqual(row["storage_residual_kwh"],0.,places=12)
            self.assertAlmostEqual(row["zone_residual_kwh"],0.,places=12)

    def test_event_clipping_computes_real_temperature_and_service_failure(self):
        p,s,a=flat_inputs()
        for command in a:command.update(heat_kw=0.,flow_kg_s=0.)
        result=replay(p,s,a,TOL)
        self.assertFalse(result["valid"])
        self.assertTrue(result["complete"])
        expected=7.5+(20.-7.5)*math.exp(-.2*2/5.)
        self.assertAlmostEqual(result["trace"][-1]["temperature_c"],expected,places=12)
        self.assertGreater(result["thermal_shortfall_kwh"],5.)
        self.assertGreater(result["comfort_kh"],0.)
        self.assertLess(result["terminal_zone_error_kwh"],0.)

    def test_storage_can_not_be_charged_by_nonexistent_heat(self):
        p,s,a=flat_inputs();a[0].update(heat_kw=0.,charge_kw=1.,flow_kg_s=0.)
        result=replay(p,s,a,TOL)
        self.assertFalse(result["complete"])
        self.assertEqual(result["computed_intervals"],0)
        self.assertIn("unproduced",result["violations"][0]["detail"])

    def test_terminal_storage_is_not_free_energy(self):
        p,s,a=flat_inputs();s["initial_store_kwh"]=1.
        result=replay(p,s,a,TOL)
        self.assertFalse(result["valid"])
        self.assertTrue(any(v["reason"]=="terminal_store" for v in result["violations"]))

    def test_time_and_setpoint_identity_are_not_sorted_or_repaired(self):
        for mutate in (lambda s,a:s["intervals"].reverse(),lambda s,a:a[0].update(observation_id="foreign"),lambda s,a:s["intervals"][0].update(forecast_issued_utc="2027-01-01T00:00:00Z")):
            p,s,a=flat_inputs();mutate(s,a)
            self.assertFalse(replay(p,s,a,TOL)["valid"])

    def test_complete_horizon_and_unmodeled_physics_refuse(self):
        p,s,a=flat_inputs()
        with self.assertRaises(ValueError):replay(p,s,a[:-1],TOL)
        p["heat_recovery"]=True
        with self.assertRaises(ValueError):replay(p,s,a,TOL)

    def test_cop_interpolation_and_extrapolation_are_explicit(self):
        table={"source_c":[0.,10.],"supply_c":[30.,40.],"cop":[[2.,4.],[4.,6.]]}
        self.assertEqual(cop_value(table,5.,35.),4.)
        with self.assertRaises(ValueError):cop_value(table,-1.,35.)

    def test_distinct_scenarios_do_not_create_multiple_physical_assets(self):
        offers=[{"physical_asset_id":"one-device","control_variable":"thermal","scenario_id":name} for name in ("cold","warm")]
        with self.assertRaises(ValueError):unique_controls(offers)

    def test_duplicate_json_and_nonfinite_inputs_refuse(self):
        for raw in ('{"a":1,"a":2}','{"a":NaN}','{"a":1e999}'):
            with self.assertRaises(ValueError):strict_json(raw)


if __name__=="__main__":unittest.main()
