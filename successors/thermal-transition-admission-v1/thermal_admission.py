"""Independent, data-only reconstruction of the fixed EN-04 transition graph.

No producer or site-dispatch module is imported. Local edges describe a finite
model; their admission never replaces complete-path service/state checks.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re

VERSION = "en05-thermal-transition-admission/1.0.0"
SOURCE = "en04-thermal-transition-graph/1.0.0"
HERE = Path(__file__).resolve().parent
LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
TOL = 1e-8
# Fixed computational source/dataset contract; raw graph is registered later.
BINDING_SHA256 = "679c9238eab78a15a5fdb78516a5c9ed7b476d6a85729023325e890fdaf898bd"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def implementation():
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != LOADED_SHA256:
        raise ValueError("loaded admission implementation changed")
    return LOADED_SHA256


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs)
    canonical(value)
    return value


def number(value, name):
    try:
        good = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        good = False
    if not good:
        raise ValueError("nonfinite or nonnumeric " + name)
    return value


def instant(value):
    # This finite successor retains the original canonical UTC-second contract.
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        raise ValueError("canonical UTC-second timestamp required")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def interpolate(mapping, outside, supply):
    xs, ys, table = mapping["source_c"], mapping["supply_c"], mapping["cop"]
    for axis in (xs, ys):
        if len(axis) < 2 or any(number(x, "map axis") <= -273.15 for x in axis):
            raise ValueError("invalid map axis")
        if any(a >= b for a, b in zip(axis, axis[1:])):
            raise ValueError("nonincreasing map axis")
    if len(table) != len(xs) or any(len(row) != len(ys) for row in table):
        raise ValueError("map shape")
    if any(number(x, "COP") < 1.01 for row in table for x in row):
        raise ValueError("invalid map COP")
    if not xs[0] <= outside <= xs[-1] or not ys[0] <= supply <= ys[-1]:
        raise ValueError("equipment map extrapolation rejected")
    i = next(i for i in range(len(xs)-1) if outside <= xs[i+1])
    j = next(j for j in range(len(ys)-1) if supply <= ys[j+1])
    a = (outside-xs[i])/(xs[i+1]-xs[i])
    b = (supply-ys[j])/(ys[j+1]-ys[j])
    return math.fsum(((1-a)*(1-b)*table[i][j], (1-a)*b*table[i][j+1],
                      a*(1-b)*table[i+1][j], a*b*table[i+1][j+1]))


def reconstruct(plant, scenario, row, source_state, target_state):
    """Reconstruct one attempted edge, including infeasible diagnostics.

    Independent RC requirement checks the constant-20C equilibrium identity
    Q=H(20-Tout)-g, then reproduces the original exponential float sequence for
    branch semantics. Near-zero production controls discontinuous auxiliaries;
    algebraic equality within tolerance cannot justify changing that branch.
    This function is an analytic helper, not a registered graph admission.
    """
    if type(source_state) is not int or type(target_state) is not int or not (0 <= source_state <= 6 and 0 <= target_state <= 6):
        raise ValueError("integer thermal state outside0..6")
    dt = (instant(row["end_utc"])-instant(row["start_utc"])).total_seconds()/3600
    if dt != 1 or instant(row["forecast_issued_utc"]) > instant(row["start_utc"]):
        raise ValueError("duration or future forcing")
    for name in ("rated_kw", "backup_kw", "pump_kw", "fan_kw", "control_kw", "flow_max_kg_s", "storage_kwh", "storage_power_kw", "loss_per_h", "charge_efficiency", "discharge_efficiency"):
        if number(plant[name], name) < 0:
            raise ValueError("negative plant parameter")
    eta_c, eta_d, loss_rate = plant["charge_efficiency"], plant["discharge_efficiency"], plant["loss_per_h"]
    if not (0 < eta_c <= 1 and 0 < eta_d <= 1 and loss_rate*dt < 1):
        raise ValueError("efficiency/loss domain")
    c, h = number(scenario["capacitance_kwh_k"], "C"), number(scenario["conductance_kw_k"], "H")
    if min(c, h) <= 0 or scenario["target_c"] != 20 or scenario["initial_c"] != 20:
        raise ValueError("fixed20C RC domain")
    outside, internal = number(row["outdoor_c"], "outdoor"), number(row["internal_kw"], "internal gains")
    supply, ret = number(scenario["supply_c"], "supply"), number(scenario["return_c"], "return")
    if supply <= ret:
        raise ValueError("heating flow temperature difference")
    cop = interpolate(plant["heating"], outside, supply)
    decay = math.exp(-h*dt/c)
    free_equilibrium = outside+internal/h
    free = free_equilibrium+(20-free_equilibrium)*decay
    gain = -math.expm1(-h*dt/c)/h
    required = max(0., (20-free)/gain)
    algebraic_required = max(0., h*(20-outside)-internal)
    if not math.isfinite(required) or abs(required-algebraic_required) > TOL:
        raise ValueError("RC heat requirement outside arithmetic support")
    retained = source_state*(1-loss_rate*dt)
    delta = target_state-retained
    charge = max(0., delta)/(eta_c*dt)
    discharge = max(0., -delta)*eta_d/dt
    production = required+charge-discharge
    hp = min(max(production, 0.), plant["rated_kw"])
    backup = max(production-plant["rated_kw"], 0.)
    flow = (hp+backup)/(4.18*(supply-ret))
    action = {"observation_id":row["start_utc"], "end_utc":row["end_utc"],
              "heat_kw":hp, "cool_kw":0., "backup_kw":backup, "charge_kw":charge,
              "discharge_kw":discharge, "supply_c":supply, "flow_kg_s":flow}
    store_after = retained+dt*(eta_c*charge-discharge/eta_d)
    losses = source_state*loss_rate*dt + dt*(charge*(1-eta_c)+discharge*(1/eta_d-1))
    useful = hp+backup+discharge-charge
    compressor = hp/cop
    aux = plant["control_kw"]+(plant["pump_kw"]+plant["fan_kw"] if hp+backup > 0 else 0.)
    power = compressor+backup+aux
    ambient = hp-compressor
    equilibrium = outside+(internal+useful)/h
    after = equilibrium+(20-equilibrium)*decay
    environmental = h*(outside-equilibrium)*dt-c*(20-equilibrium)*(1-decay)
    zone_delta = c*(after-20)
    residual = math.fsum((power*dt, ambient*dt, -useful*dt, -aux*dt,
                          -(store_after-source_state), -losses))
    first_error = None
    if max(hp, 0.) > plant["rated_kw"]+1e-9:
        first_error = "compressor capacity"
    elif backup > plant["backup_kw"]+1e-9:
        first_error = "backup capacity"
    elif max(charge, discharge) > plant["storage_power_kw"]+1e-9:
        first_error = "storage power"
    elif flow > plant["flow_max_kg_s"]+1e-9:
        first_error = "flow outside equipment domain"
    elif not -1e-8 <= store_after <= plant["storage_kwh"]+1e-8:
        first_error = "storage state outside bounds"
    rejections = []
    for failed, code in ((production < 0, "negative_production"),
                         (first_error is not None, "original_action_invalid"),
                         (abs(useful-required) > TOL, "fixed_useful_service"),
                         (abs(after-20) > TOL, "fixed_temperature"),
                         (abs(store_after-target_state) > TOL, "target_store"),
                         (abs(residual) > TOL, "thermal_balance")):
        if failed:
            rejections.append(code)
    return {"source_state":source_state, "target_state":target_state,
            "source_store_kwh":float(source_state), "target_store_kwh":float(target_state),
            "action":action, "required_production_kw":production, "electrical_kw":power,
            "compressor_electrical_kw":compressor, "backup_electrical_kw":backup,
            "auxiliary_kw":aux, "ambient_heat_absorbed_kw":ambient,
            "useful_heating_kw":useful, "store_after_kwh":store_after, "loss_kwh":losses,
            "temperature_before_c":20., "temperature_after_c":after,
            "thermal_balance_residual_kwh":residual, "zone_delta_kwh":zone_delta,
            "envelope_exchange_kwh":environmental, "required_useful_heat_kw":required,
            "cop":cop, "original_validation_error":first_error,
            "valid":not rejections, "rejections":rejections}


def close(actual, expected, path):
    """Compare complete values; booleans cannot masquerade as numbers."""
    if type(expected) in (int, float):
        if abs(number(actual, path)-expected) > TOL:
            raise ValueError("numeric reconstruction mismatch: "+path)
    elif isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            raise ValueError("object fields mismatch: "+path)
        for key, item in expected.items():
            close(actual[key], item, path+"/"+key)
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            raise ValueError("array mismatch: "+path)
        for i, item in enumerate(expected):
            close(actual[i], item, path+"/"+str(i))
    elif type(actual) is not type(expected) or actual != expected:
        raise ValueError("value mismatch: "+path)


def check_hour(plant, scenario, row, hour, index):
    """Validate a complete49-edge hour, preserving every refused attempt."""
    if type(hour["hour_index"]) is not int or hour["hour_index"] != index:
        raise ValueError("hour identity")
    for key in ("start_utc", "end_utc", "forecast_issued_utc", "outdoor_c", "internal_kw", "price_eur_kwh"):
        if hour[key] != row[key]:
            raise ValueError("hour forcing mismatch: "+key)
    if len(hour["edges"]) != 49:
        raise ValueError("incomplete49-edge state matrix")
    counts = {"valid":0, "refused":0}
    ids = set()
    for offset, edge in enumerate(hour["edges"]):
        source, target = divmod(offset, 7)
        if type(edge["source_state"]) is not int or type(edge["target_state"]) is not int or (edge["source_state"], edge["target_state"]) != (source, target):
            raise ValueError("state slot duplicate, missing or out of order")
        identity = digest({key:value for key, value in edge.items() if key != "edge_id"})
        if edge["edge_id"] != identity or identity in ids:
            raise ValueError("edge identity")
        ids.add(identity)
        expected = reconstruct(plant, scenario, row, source, target)
        for key in ("required_useful_heat_kw", "cop"):
            close(hour[key], expected.pop(key), "hour/"+key)
        close({key:value for key, value in edge.items() if key != "edge_id"}, expected, "edge/"+str(offset))
        # An independent integral check is stronger than defining exchange as
        # the residual of the zone balance. No meter/model uncertainty implied.
        if abs(edge["zone_delta_kwh"]-((row["internal_kw"]+edge["useful_heating_kw"])+edge["envelope_exchange_kwh"])) > TOL:
            raise ValueError("RC zone energy conservation")
        counts["valid" if expected["valid"] else "refused"] += 1
    return counts


def source_contract():
    implementation()
    raw = (HERE/"source-contract.json").read_bytes()
    if BINDING_SHA256 is None or hashlib.sha256(raw).hexdigest() != BINDING_SHA256:
        raise ValueError("unregistered or changed source contract")
    return strict_json(raw)


def check_graph(value, contract):
    """Internal complete-matrix validator; trusted contract supplied by admit."""
    issues = []
    counts = {"scheduled_cases":3, "scheduled_hours":144, "scheduled_edges":7056,
              "verified_hours":0, "verified_edges":0, "valid_edges":0, "refused_edges":0}
    def issue(location, exc):
        issues.append({"location":location, "reason":str(exc)})
    try:
        if value["schema"] != SOURCE or value["evidence_class"] != "simulated" or value["empirical_validation"] is not False or value["control_authority"] != "none":
            raise ValueError("unsupported evidence or authority claim")
        units = {"power":"kW", "electrical_energy":"kWh", "thermal_energy":"kWh_th",
                 "temperature":"degC", "flow":"kg/s", "time":"UTC"}
        if value["units"] != units:
            raise ValueError("graph units")
        if value["artifact_id"] != digest({k:v for k,v in value.items() if k != "artifact_id"}):
            raise ValueError("producer artifact identity")
        if digest(value["protocol"]) != value["protocol_sha256"] or value["protocol_sha256"] != contract["producer_protocol_sha256"]:
            raise ValueError("unregistered producer protocol")
        if value["source_binding"] != contract["source_binding"]:
            raise ValueError("unregistered source version or bytes")
        protocol = value["protocol"]
        if value["path_requirements"] != protocol["path_requirements"] or value["path_requirements"] != contract["path_requirements"]:
            raise ValueError("whole-path requirements changed")
        for key, expected in (("scheduled_cases",3), ("scheduled_hours",144),
                              ("scheduled_transitions",7056), ("attempted_transitions",7056)):
            if type(value[key]) is not int or value[key] != expected:
                raise ValueError("complete matrix denominator: "+key)
        if [c["scenario_id"] for c in value["cases"]] != contract["case_order"]:
            raise ValueError("registered three-case order/identity")
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        issue("graph", exc)
        return counts, issues
    for case in value["cases"]:
        name = case["scenario_id"]
        try:
            bound = contract["cases"][name]
            for key in ("physical_asset_id", "control_owner", "control_variable"):
                if case[key] != contract[key] or case[key] != protocol[key]:
                    raise ValueError("asset/control identity: "+key)
            plant, scenario = case["plant"], case["scenario"]
            if digest(plant) != case["plant_configuration_sha256"] or digest(plant) != bound["plant_configuration_sha256"]:
                raise ValueError("registered hardware changed")
            if digest(scenario) != bound["scenario_sha256"]:
                raise ValueError("registered scenario changed")
            if scenario["scenario_id"] != name or digest(scenario["intervals"]) != case["forcing_sha256"] or case["forcing_sha256"] != bound["forcing_sha256"]:
                raise ValueError("forcing or scenario identity")
            if plant["units"] != {"power":"kW", "energy":"kWh", "temperature":"degC", "flow":"kg/s"} or scenario["units"] != {"power":"kW", "energy":"kWh", "temperature":"degC", "time":"UTC"}:
                raise ValueError("plant/scenario units")
            if scenario["schema_version"] != "0.1.0" or plant["schema_version"] != "0.1.0" or scenario["source_timezone"] != "UTC" or not scenario["source_ids"]:
                raise ValueError("source version or availability")
            if scenario["use_case"] != "heating" or plant["heat_recovery"] is not False or scenario["sensor_bias_c"] != 0 or scenario["map_factor"] != 1 or scenario["actuator_delay"] != 0:
                raise ValueError("unsupported thermal model domain")
            if scenario["initial_store_kwh"] != 0 or scenario["terminal_store_kwh"] != 0 or plant["storage_kwh"] != 6:
                raise ValueError("stock boundary")
            if len(case["hours"]) != 48 or len(scenario["intervals"]) != 48:
                raise ValueError("complete48-hour case required")
            start = instant(contract["start_utc"])
            for i, row in enumerate(scenario["intervals"]):
                if instant(row["start_utc"]) != start+timedelta(hours=i) or instant(row["end_utc"]) != start+timedelta(hours=i+1):
                    raise ValueError("noncontiguous or wrong-hour forcing")
                if instant(row["forecast_issued_utc"]) != start or row["forecast_outdoor_c"] != row["outdoor_c"]:
                    raise ValueError("unavailable or mismatched scheduled forcing")
                if number(row["price_eur_kwh"], "tariff") < 0:
                    raise ValueError("negative tariff")
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            issue(name, exc)
            continue
        for i, (row, hour) in enumerate(zip(scenario["intervals"], case["hours"])):
            try:
                checked = check_hour(plant, scenario, row, hour, i)
                counts["verified_hours"] += 1
                counts["verified_edges"] += 49
                counts["valid_edges"] += checked["valid"]
                counts["refused_edges"] += checked["refused"]
            except (ValueError, KeyError, TypeError, OverflowError, ZeroDivisionError) as exc:
                issue(name+"/hour/"+str(i), exc)
    return counts, issues


def admit(raw_graph, seal, expected_seal_sha256):
    """Public data-only admission, requiring a separately trusted input-seal SHA.

    The seal registers exact raw/canonical input bytes after EN04 capture and
    before EN05 capture. It cannot override the fixed computational contract.
    Rejected rows remain in cases; an invalid graph never gets a filtered pass.
    """
    implementation_hash = implementation()
    value = None
    issues = []
    counts = {"scheduled_cases":3, "scheduled_hours":144, "scheduled_edges":7056,
              "verified_hours":0, "verified_edges":0, "valid_edges":0, "refused_edges":0}
    raw_hash = hashlib.sha256(raw_graph).hexdigest()
    canonical_hash = None
    contract = source_contract()
    try:
        if not isinstance(expected_seal_sha256, str) or not re.fullmatch("[0-9a-f]{64}", expected_seal_sha256) or digest(seal) != expected_seal_sha256:
            raise ValueError("trusted input-seal canonical SHA required")
        if seal["schema"] != "en05-thermal-transition-input-seal/1.0.0" or seal["source_contract_sha256"] != BINDING_SHA256:
            raise ValueError("input seal source contract")
        value = strict_json(raw_graph)
        canonical_hash = digest(value)
        if raw_hash != seal["producer_payload_file_sha256"] or canonical_hash != seal["producer_payload_canonical_sha256"] or value["artifact_id"] != seal["producer_artifact_id"]:
            raise ValueError("registered raw/canonical producer input differs")
        counts, issues = check_graph(value, contract)
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        issues.append({"location":"input", "reason":str(exc)})
    result = {"schema":VERSION, "admitted":not issues and counts["verified_edges"] == 7056,
              "producer_payload_file_sha256":raw_hash, "producer_payload_canonical_sha256":canonical_hash,
              "producer_artifact_id":value.get("artifact_id") if isinstance(value, dict) else None,
              "input_seal_canonical_sha256":expected_seal_sha256, "source_contract_sha256":BINDING_SHA256,
              "implementation_sha256":implementation_hash, "producer_schema":SOURCE,
              "producer_source_binding":deepcopy(value.get("source_binding")) if isinstance(value, dict) else None,
              "producer_protocol_sha256":contract["producer_protocol_sha256"],
              "units":deepcopy(value.get("units")) if isinstance(value, dict) else None,
              "complete_delivery_requirements":deepcopy(contract["path_requirements"]),
              "counts":counts, "issues":issues,
              "cases":deepcopy(value.get("cases", [])) if isinstance(value, dict) else [],
              "evidence_class":"simulated", "empirical_validation":False, "control_authority":"none",
              "limits":"Finite original-model graph admission only. Select48 contiguous valid edges from0 back to0 with fixed20C service and full electrical supply; no empirical probability or operating authority."}
    result["admission_status"] = "admitted" if result["admitted"] else "denied"
    result["admission_id"] = digest(result)
    return result


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(canonical(value)+b"\n")
