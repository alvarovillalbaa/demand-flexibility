"""Independent heating RC/storage replay and whole-trajectory thermal offers.

No producing repository is imported. This model-conditional consumer checks
actual numerical responses, not just a producer's feasibility label.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext, Context, ROUND_HALF_EVEN, InvalidOperation, DivisionByZero, Overflow
import hashlib
import json
import math
from pathlib import Path
import re

VERSION="en05-thermal-offer-exchange/1.0.0"
SOURCE="en04-thermal-response-exchange/1.0.0"
HERE=Path(__file__).resolve().parent
LOADED_SHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def implementation():
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=LOADED_SHA256:raise ValueError("loaded thermal-offer source changed")
    return LOADED_SHA256


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError("duplicate JSON field")
            result[key]=value
        return result
    value=json.loads(raw,object_pairs_hook=pairs)
    canonical(value)
    return value


def require(value,message):
    if not value:raise ValueError(message)


def number(value,name,low=-1e6,high=1e6):
    require(type(value) in (int,float) and low<=value<=high,"unsupported numeric "+name)
    return value


def utc(value):
    require(isinstance(value,str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",value),"canonical second UTC required")
    return datetime.fromisoformat(value.replace("Z","+00:00"))


def cop_value(record,outside,supply):
    xs,ys,table=record["source_c"],record["supply_c"],record["cop"]
    require(len(xs)>=2 and len(ys)>=2 and len(table)==len(xs) and all(len(r)==len(ys) for r in table),"map shape")
    for axis in (xs,ys):
        require(all(type(x) in (int,float) and -273.15<x<1000 for x in axis) and all(b>a for a,b in zip(axis,axis[1:])),"map axis")
    require(xs[0]<=outside<=xs[-1] and ys[0]<=supply<=ys[-1],"map extrapolation")
    require(all(type(x) in (int,float) and 1.01<=x<=1000 for row in table for x in row),"map values")
    i=next(i for i in range(len(xs)-1) if outside<=xs[i+1]);j=next(j for j in range(len(ys)-1) if supply<=ys[j+1])
    a=(outside-xs[i])/(xs[i+1]-xs[i]);b=(supply-ys[j])/(ys[j+1]-ys[j])
    return sum(weight*value for weight,value in (((1-a)*(1-b),table[i][j]),((1-a)*b,table[i][j+1]),(a*(1-b),table[i+1][j]),(a*b,table[i+1][j+1])))


def replay(plant,scenario,actions,tolerances):
    require(scenario["use_case"]=="heating" and not plant["heat_recovery"] and scenario["sensor_bias_c"]==0 and scenario["map_factor"]==1 and scenario["actuator_delay"]==0,"heating-only nominal plant required")
    require(plant["units"]=={"power":"kW","energy":"kWh","temperature":"degC","flow":"kg/s"},"plant units")
    require(scenario["units"]=={"power":"kW","energy":"kWh","temperature":"degC","time":"UTC"},"scenario units")
    for key in ("rated_kw","backup_kw","pump_kw","fan_kw","control_kw","storage_kwh","storage_power_kw","loss_per_h"):
        number(plant[key],key,0)
    for key in ("charge_efficiency","discharge_efficiency"):number(plant[key],key,1e-9,1)
    c=number(scenario["capacitance_kwh_k"],"C",1e-9);h=number(scenario["conductance_kw_k"],"H",1e-9)
    temperature=number(scenario["initial_c"],"initial temperature",-100,150);initial_t=temperature
    store=number(scenario["initial_store_kwh"],"initial store",0,plant["storage_kwh"])
    rows=scenario["intervals"];require(isinstance(actions,list) and len(actions)==len(rows),"complete action horizon required")
    trace=[];violations=[];physical_error=None;previous=None
    for index,(row,command) in enumerate(zip(rows,actions)):
        try:
            start,end=utc(row["start_utc"]),utc(row["end_utc"]);dt=(end-start).total_seconds()/3600
            require(dt==1 and (previous is None or start==previous),"unaligned hourly intervals");previous=end
            require(utc(row["forecast_issued_utc"])<=start and row["forecast_outdoor_c"]==row["outdoor_c"],"scheduled known forcing required")
            require(command["observation_id"]==row["start_utc"] and command["end_utc"]==row["end_utc"],"stale dispatched setpoint")
            outside=number(row["outdoor_c"],"outdoor",-100,150);gain=number(row["internal_kw"],"internal")
            a={key:number(command[key],key,0) for key in ("heat_kw","cool_kw","backup_kw","charge_kw","discharge_kw","flow_kg_s")}
            q,b,charge,discharge=a["heat_kw"],a["backup_kw"],a["charge_kw"],a["discharge_kw"]
            require(a["cool_kw"]==0 and command["supply_c"]==scenario["supply_c"],"unsupported setpoint")
            require(q<=plant["rated_kw"]+1e-9 and b<=plant["backup_kw"]+1e-9,"equipment capacity")
            require(not(charge and discharge) and max(charge,discharge)<=plant["storage_power_kw"]+1e-9,"storage command")
            require(dt*plant["loss_per_h"]<1,"loss step domain")
            delta_t=scenario["supply_c"]-scenario["return_c"];require(delta_t>0,"loop temperature difference")
            require(a["flow_kg_s"]<=plant["flow_max_kg_s"] and abs(a["flow_kg_s"]-(q+b)/(4.18*delta_t))<=1e-8,"flow/heat consistency")
            require(charge<=q+b+discharge+1e-9,"charging unproduced heat")
            before_store,before_t=store,temperature
            store=before_store*(1-plant["loss_per_h"]*dt)+dt*(plant["charge_efficiency"]*charge-discharge/plant["discharge_efficiency"])
            require(-1e-8<=store<=plant["storage_kwh"]+1e-8,"storage state")
            if abs(store)<1e-10:store=0.
            loss=before_store*plant["loss_per_h"]*dt+dt*(charge*(1-plant["charge_efficiency"])+discharge*(1/plant["discharge_efficiency"]-1))
            useful=max(0.,q+b+discharge-charge)
            decay=math.exp(-h*dt/c);equilibrium=outside+(gain+useful)/h
            temperature=before_t*decay+equilibrium*(1-decay)
            free=before_t*decay+(outside+gain/h)*(1-decay)
            required=max(0.,(scenario["target_c"]-free)/(-math.expm1(-h*dt/c)/h))
            cop=cop_value(plant["heating"],outside,scenario["supply_c"]) if q else 1.
            compressor=q/cop;aux=plant["control_kw"]+(plant["pump_kw"]+plant["fan_kw"] if q+b else 0.)
            power=compressor+b+aux
            shortfall=max(0.,required-useful)*dt
            comfort=max(0.,scenario["lower_c"]-temperature,temperature-scenario["upper_c"])*dt if row["occupied"] else 0.
            # Independent closed-form integral of H(Tout-T(t)); unlike the
            # producer's identity, this expression does not use T_end.
            environmental=h*(outside-equilibrium)*dt-c*(before_t-equilibrium)*(1-decay)
            zone_residual=c*(temperature-before_t)-((gain+useful)*dt+environmental)
            with localcontext(Context(prec=40,rounding=ROUND_HALF_EVEN,Emin=-999999,Emax=999999,capitals=1,clamp=0,flags=[],traps=[InvalidOperation,DivisionByZero,Overflow])):
                d=lambda x:Decimal(str(x))
                ambient=q-compressor
                storage_residual=d(dt)*(d(power)+d(ambient)-d(useful)-d(aux))-(d(store)-d(before_store)+d(loss))
            if shortfall>tolerances["thermal_service_kwh"]:violations.append({"step":index,"reason":"thermal_service"})
            if comfort>tolerances["comfort_kh"]:violations.append({"step":index,"reason":"comfort"})
            if max(abs(zone_residual),abs(float(storage_residual)))>tolerances["energy_residual_kwh"]:violations.append({"step":index,"reason":"conservation"})
            trace.append({"start_utc":row["start_utc"],"end_utc":row["end_utc"],"electrical_kw":power,
                          "temperature_c":temperature,"store_kwh":store,"useful_heating_kw":useful,"required_heating_kw":required,
                          "shortfall_kwh":shortfall,"comfort_kh":comfort,"storage_loss_kwh":loss,
                          "compressor_electrical_kw":compressor,"auxiliary_rejected_heat_kw":aux,"ambient_heat_absorbed_kw":ambient,
                          "zone_residual_kwh":zone_residual,"storage_residual_kwh":float(storage_residual)})
        except (ValueError,KeyError,TypeError,ZeroDivisionError) as exc:
            physical_error={"step":index,"reason":"physical_command_or_input","detail":str(exc)};violations.append(physical_error);break
    complete=len(trace)==len(rows)
    terminal_error=store-scenario["terminal_store_kwh"] if complete else None
    terminal_zone=c*(temperature-initial_t) if complete else None
    if complete and abs(terminal_error)>tolerances["terminal_kwh"]:violations.append({"step":len(rows),"reason":"terminal_store"})
    if complete and abs(terminal_zone)>tolerances["terminal_zone_energy_kwh"]:violations.append({"step":len(rows),"reason":"terminal_zone_energy"})
    return {"valid":complete and not violations,"complete":complete,"scheduled_intervals":len(rows),"computed_intervals":len(trace),
            "uncomputed_intervals":len(rows)-len(trace),"violations":violations,"trace":trace,
            "electrical_kwh":sum(r["electrical_kw"] for r in trace),"thermal_shortfall_kwh":sum(r["shortfall_kwh"] for r in trace),
            "comfort_kh":sum(r["comfort_kh"] for r in trace),"terminal_store_error_kwh":terminal_error,"terminal_zone_error_kwh":terminal_zone}


def unique_controls(offers):
    keys=[(o["physical_asset_id"],o["control_variable"]) for o in offers]
    require(len(keys)==len(set(keys)),"duplicate physical control across scenarios")


def make_offers(source):
    source_hash=implementation()
    require(source["schema"]==SOURCE and source["evidence_class"]=="simulated","unsupported producer")
    require(source["artifact_id"]==digest({k:v for k,v in source.items() if k!="artifact_id"}),"producer artifact binding")
    p=source["protocol"];require(source["protocol_sha256"]==digest(p),"producer protocol binding")
    require(p["tolerances"]=={"response_absolute":1e-8,"thermal_service_kwh":1e-6,"comfort_kh":1e-6,"terminal_kwh":1e-6,"terminal_zone_energy_kwh":1e-6,"energy_residual_kwh":1e-8},"registered service thresholds changed")
    require(p["hours"]==48 and p["interval_s"]==3600 and p["event_end_hour"]+24==p["recovery_end_hour"],"complete event/recovery horizon")
    require([c["scenario_id"] for c in source["cases"]]==[c["scenario_id"] for c in p["cases"]],"registered scenarios")
    offers=[];programs=[];configuration=None
    for case in source["cases"]:
        require(case["physical_asset_id"]==p["physical_asset_id"] and case["control_owner"]==p["control_owner"] and case["control_variable"]==p["control_variable"],"physical ownership changed")
        require(case["plant_configuration_sha256"]==digest(case["plant"]),"plant configuration binding")
        configuration=configuration or case["plant_configuration_sha256"];require(configuration==case["plant_configuration_sha256"],"hardware changed between scenarios")
        require(case["scenario_id"]==case["scenario"]["scenario_id"] and len(case["scenario"]["intervals"])==p["hours"],"scenario identity/horizon")
        s=case["scenario"];f=p["forcing"]
        require(s["initial_c"]==s["target_c"]==f["target_c"] and s["lower_c"]==f["lower_c"] and s["upper_c"]==f["upper_c"],"matched thermal service changed")
        require(s["capacitance_kwh_k"]==f["capacitance_kwh_k"] and s["conductance_kw_k"]==f["conductance_kw_k"],"thermal dynamics changed")
        require(s["initial_store_kwh"]==p["plant"]["initial_store_kwh"] and s["terminal_store_kwh"]==p["plant"]["terminal_store_kwh"] and case["plant"]["storage_kwh"]==p["plant"]["storage_kwh"],"matched thermal inventory changed")
        require(utc(s["intervals"][0]["start_utc"])==utc(p["start_utc"]) and all(row["forecast_issued_utc"]==p["start_utc"] for row in s["intervals"]),"common information availability changed")
        spec=next(c for c in p["cases"] if c["scenario_id"]==case["scenario_id"]);tariff=p["tariff_eur_kwh"]
        for index,row in enumerate(s["intervals"]):
            hour=index%24
            expected_outside=spec["mean_outdoor_c"]+f["daily_outdoor_amplitude_c"]*math.sin(2*math.pi*(hour-8)/24)
            expected_gain=f["day_internal_kw"] if 8<=hour<18 else f["night_internal_kw"]
            expected_price=tariff["night"] if hour<tariff["night_end_hour"] else tariff["peak"] if tariff["peak_hours"][0]<=hour<tariff["peak_hours"][1] else tariff["other"]
            require(abs(row["outdoor_c"]-expected_outside)<=1e-12 and row["internal_kw"]==expected_gain and row["price_eur_kwh"]==expected_price,"registered exogenous forcing changed")
        require([x["arm_id"] for x in case["programs"]]==["baseline","treatment","pointwise-off"],"registered programs")
        for program in case["programs"][:2]:
            require(program["role"]=="matched-comparison" and program["controller"]==p["arms"][program["arm_id"]],"registered controller identity changed")
        expected_off=deepcopy(case["programs"][0]["actions"])
        for index in range(p["event_start_hour"],p["event_end_hour"]):expected_off[index].update(heat_kw=0.,backup_kw=0.,charge_kw=0.,flow_kg_s=0.)
        require(case["programs"][2]["role"]=="registered-invalid-control-diagnostic" and case["programs"][2]["actions"]==expected_off,"registered clipping intervention changed")
        outcomes={}
        for program in case["programs"]:
            result=replay(case["plant"],case["scenario"],program["actions"],p["tolerances"])
            reference=program["reference_response"]
            if reference is not None:
                require(len(reference["trace"])==len(result["trace"]),"reference replay incomplete")
                differences=[abs(row[key]-old[key]) for row,old in zip(result["trace"],reference["trace"]) for key in ("electrical_kw","temperature_c","store_kwh","useful_heating_kw","required_heating_kw","shortfall_kwh","comfort_kh","storage_loss_kwh")]
                require(max(differences,default=0)<=p["tolerances"]["response_absolute"],"independent original-plant response disagreement")
                result["maximum_reference_disagreement"]=max(differences,default=0)
            outcomes[program["arm_id"]]=result
            programs.append({"scenario_id":case["scenario_id"],"arm_id":program["arm_id"],"role":program["role"],"actions":program["actions"],"actions_sha256":digest(program["actions"]),"response":result})
        baseline,treatment=outcomes["baseline"],outcomes["treatment"]
        complete=baseline["complete"] and treatment["complete"]
        bp=[r["electrical_kw"] for r in baseline["trace"]];tp=[r["electrical_kw"] for r in treatment["trace"]]
        a,b,z=p["event_start_hour"],p["event_end_hour"],p["recovery_end_hour"]
        offer={"scenario_id":case["scenario_id"],"physical_asset_id":case["physical_asset_id"],"control_owner":case["control_owner"],"control_variable":case["control_variable"],
               "plant_configuration_sha256":configuration,"producer_artifact_id":source["artifact_id"],"producer_protocol_sha256":source["protocol_sha256"],
               "issued_at":p["start_utc"],"selection_deadline":(utc(p["start_utc"])+timedelta(seconds=p["selection_deadline_s"])).isoformat().replace("+00:00","Z"),
               "event_start_utc":case["scenario"]["intervals"][a]["start_utc"],"event_end_utc":case["scenario"]["intervals"][b-1]["end_utc"],
               "recovery_end_utc":case["scenario"]["intervals"][z-1]["end_utc"],"valid_until_utc":case["scenario"]["intervals"][-1]["end_utc"],
               "information_set":p["information_set"],"admissible":baseline["valid"] and treatment["valid"],"complete":complete,
               "time_intervals":[{"start_utc":r["start_utc"],"end_utc":r["end_utc"]} for r in case["scenario"]["intervals"]],
               "tariffs_eur_kwh":[r["price_eur_kwh"] for r in case["scenario"]["intervals"]],
               "profiles_kw":{"baseline":bp,"treatment":tp},"trajectory_ids":{k:digest(outcomes[k]) for k in ("baseline","treatment")},
               "event_mean_reduction_kw":sum(bp[i]-tp[i] for i in range(a,b))/(b-a) if complete else None,
               "signed_recovery_kwh":sum(tp[i]-bp[i] for i in range(b,z)) if complete else None,
               "full_horizon_net_reduction_kwh":sum(bp)-sum(tp) if complete else None,
               "units":{"power":"kW","electrical_energy":"kWh","thermal_energy":"kWh_th","temperature":"degC","time":"UTC"},
               "uncertainty":{"kind":"deterministic-invented-model-conditional","probability":None,"empirical_validation":False}}
        offer["offer_id"]=digest(offer);offers.append(offer)
    result={"schema":VERSION,"producer_artifact_id":source["artifact_id"],"producer_canonical_sha256":digest(source),"producer_protocol":p,
            "offers":offers,"programs":programs,"scheduled_programs":len(programs),"empirical_validation":False,
            "source_sha256":source_hash}
    result["artifact_id"]=digest(result);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--producer",type=Path,required=True);parser.add_argument("--expected-sha256",required=True);parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();manifest=args.out.with_name(args.out.name+".artifact.json")
    require(not args.out.exists() and not manifest.exists(),"refusing evidence overwrite")
    require(args.producer.stat().st_size<=2_000_000,"producer input size")
    raw=args.producer.read_bytes();require(len(raw)<=2_000_000 and hashlib.sha256(raw).hexdigest()==args.expected_sha256,"producer input hash/size")
    freeze=json.loads((HERE/"freeze.json").read_text())
    for name,expected in freeze["files"].items():require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==expected,"frozen consumer changed")
    source=strict_json(raw)
    require(source["protocol_sha256"]==freeze["registered_producer_protocol_canonical_sha256"],"unregistered producer protocol")
    result=make_offers(source);result["producer_file_sha256"]=args.expected_sha256
    result["artifact_id"]=digest({k:v for k,v in result.items() if k!="artifact_id"})
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("xb") as stream:stream.write(canonical(result)+b"\n")
    record={"schema_version":"0.1.0","artifact_id":"EN-05:"+result["artifact_id"],"project_id":"EN-05","artifact_type":"ThermalTrajectoryOffers",
            "producer_version":VERSION,"payload_path":args.out.name,"payload_sha256":hashlib.sha256(args.out.read_bytes()).hexdigest(),"payload_schema":VERSION,"evidence_class":"simulated",
            "units":{"power":"kW","electrical_energy":"kWh","thermal_energy":"kWh_th","temperature":"degC","time":"UTC"},
            "provenance":{"source_refs":[result["producer_artifact_id"]],"created_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),"producer_revision":result["source_sha256"],"parent_artifact_ids":["EN-04:"+result["producer_artifact_id"]]},
            "limitations":["Independently recomputed response under an invented heating model; no equipment qualification or uncertainty probability.","Only complete admitted trajectories, never independently recombined per-slot power bounds."]}
    with manifest.open("xb") as stream:stream.write(canonical(record)+b"\n")
    print(json.dumps({"artifact_id":result["artifact_id"],"offers":len(result["offers"]),"admissible":sum(o["admissible"] for o in result["offers"])}))


if __name__=="__main__":main()
