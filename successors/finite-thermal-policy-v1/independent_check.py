"""Independent finite thermal policy audit; no parent or execution imports.

True-plant bounds use a rational Taylor60 exponential with a geometric tail
and directed130 rounding. Declared100 control and64 report reconstruction are
separate numerical diagnostics. Authored self-tests read no registered inputs.
"""

import argparse
from collections import Counter
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from fractions import Fraction
from functools import lru_cache
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
CTX = {(p, r): Context(prec=p, rounding=r) for p in (64, 100, 130)
       for r in (ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN)}
SUPPORT = Fraction("1e-40")
COMFORT = Fraction("19.5"), Fraction("20.5")
MODES = ("observe_current", "commit_event_heat", "commit_all_heat")
PATHS = ("center", "cold_low", "warm_high", "alternating")
ARMS = ("capped", "uncapped")
POWER = ("useful_heat_kw", "hp_heat_kw", "backup_heat_kw", "compressor_electrical_kw",
         "backup_electrical_kw", "control_kw", "active_aux_kw", "auxiliary_kw", "electrical_kw",
         "ambient_heat_absorbed_kw", "flow_kg_s")
ENERGY = ("useful_heat_kwh", "compressor_electrical_kwh", "backup_electrical_kwh", "control_electrical_kwh",
          "active_aux_electrical_kwh", "electrical_kwh", "ambient_heat_absorbed_kwh", "internal_gain_kwh",
          "zone_delta_kwh", "envelope_exchange_kwh", "balance_residual_kwh", "thermal_source_balance_residual_kwh")
MAX_DECODED = 1024*1024*1024
DECODED_TARGET = 512*1024*1024
COMPRESSED_TARGET = 32*1024*1024
STUDY_ID = "EN05-finite-thermal-policy-v1"
MANDATORY = ("execution.py", "tests/test_execution.py", "study.py", "independent_check.py",
             "source-contract.json", "matrix.json", "protocol.json", "reference.md", "README.md")


def f(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        d = value
    elif isinstance(value, str):
        if len(value) > 512:
            raise ValueError("bounded decimal token required")
        d = Decimal(value)
    elif type(value) is int:
        return Fraction(value)
    else:
        raise ValueError("exact decimal token required")
    if not d.is_finite() or d and abs(d.adjusted()) > 1000:
        raise ValueError("unsupported finite numeric range")
    return Fraction(d)


def rnd(value, precision=130, direction=ROUND_HALF_EVEN):
    value = f(value)
    return Fraction(CTX[precision, direction].divide(Decimal(value.numerator), Decimal(value.denominator)))


def outward(values, precision=130):
    return rnd(min(values), precision, ROUND_FLOOR), rnd(max(values), precision, ROUND_CEILING)


def numeric_pair(value):
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("interval shape")
    lo, hi = map(f, value)
    if lo > hi:
        raise ValueError("inverted interval")
    return lo, hi


def subset(a, b):
    return a is not None and b is not None and b[0] <= a[0] <= a[1] <= b[1]


def distance(a, b):
    return max(Fraction(0), b[0]-a[0], a[1]-b[1])


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@lru_cache(maxsize=1)
def true_exponential():
    x = Fraction(1, 100)
    term = total = Fraction(1)
    for n in range(1, 60):
        term = term*x/n
        total += term
    first = term*x/60
    upper = total+first/(1-x/61)
    return rnd(total, 130, ROUND_FLOOR), rnd(upper, 130, ROUND_CEILING)


@lru_cache(maxsize=1)
def declared_exponential():
    lo, hi = true_exponential()
    center = rnd(lo, 100)
    if center != rnd(hi, 100):
        raise ArithmeticError("independent enclosure cannot determine declared100 center")
    # Conversion itself must use a private context, never ambient precision.
    context = CTX[100, ROUND_HALF_EVEN]
    d = context.divide(Decimal(center.numerator), Decimal(center.denominator))
    return center, (Fraction(context.next_minus(d)), Fraction(context.next_plus(d)))


def committed(mode, index):
    if mode not in MODES or type(index) is not int or not 0 <= index < 192:
        raise ValueError("information mode/index")
    return mode == "commit_all_heat" or mode == "commit_event_heat" and 72 <= index < 80


def forcing_bounds(row, index):
    if type(row["index"]) is not int or row["index"] != index:
        raise ValueError("forcing chronology")
    o, g, wo, wg = (f(row[k]) for k in ("outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"))
    if min(wo, wg, g-wg) < 0:
        raise ValueError("forcing rectangle")
    # Public execution promises literal forcing, rather than rounding the plant
    # and simultaneously using a different rational sequence in the exact audit.
    if not all(rnd(v, 100) == v for v in (o-wo, o+wo, g-wg, g+wg, o, g)):
        raise ValueError("forcing not exactly representable at control precision100")
    return o-wo, o+wo, g-wg, g+wg


def realization(bounds, path, index):
    if path == "center":
        return (bounds[0]+bounds[1])/2, (bounds[2]+bounds[3])/2
    if path == "cold_low" or path == "alternating" and index % 2 == 0:
        return bounds[0], bounds[2]
    if path in PATHS:
        return bounds[1], bounds[3]
    raise ValueError("path")


def cop(outdoor, card):
    o = f(outdoor)
    x, y = map(lambda v: list(map(f, v)), (card["cop_source_c"], card["cop_at_supply"]))
    if not x[0] <= o <= x[-1]:
        raise ValueError("COP domain")
    k = next(k for k in range(len(x)-1) if o <= x[k+1])
    return y[k]+(y[k+1]-y[k])*(o-x[k])/(x[k+1]-x[k])


def maximum_heat(cap, outdoor, card):
    cap = f(cap)
    if cap < Fraction(".02"):
        return None
    e = max(Fraction(0), cap-Fraction(".22"))
    c = cop(outdoor, card)
    return min(Fraction(16), c*e)+min(Fraction(6), max(Fraction(0), e-16/c))


def need(t, target, o, g, exponent, h):
    values = [h*(target-o+(target-t)/(e-1))-g for e in exponent]
    return min(values), max(values)


def heat_window(tin, target, bounds, maximum, exponent, inward, precision=100):
    if target is None or maximum is None:
        return None
    o0, o1, g0, g1 = bounds
    lower = need(tin[0] if inward else tin[1], target[0], o0, g0, exponent, Fraction(".2"))
    upper = need(tin[1] if inward else tin[0], target[1], o1, g1, exponent, Fraction(".2"))
    lo = max(Fraction(0), rnd(lower[1] if inward else lower[0], precision, ROUND_CEILING if inward else ROUND_FLOOR))
    hi = min(rnd(maximum, precision, ROUND_FLOOR), rnd(upper[0] if inward else upper[1], precision, ROUND_FLOOR if inward else ROUND_CEILING))
    return None if lo > hi else (lo, hi)


def selection(card, mode, index, tin, next_inner, event_cap, epsilon, forcing_row, observed):
    """Independent declared100 decision reconstruction, distinct from truth130."""
    active = committed(mode, index)
    physical = forcing_bounds(forcing_row, index)
    if active:
        if observed is not None:
            raise ValueError("committed selector received actual observation")
    else:
        if not isinstance(observed, dict) or set(observed) != {"outdoor_c", "internal_kw"}:
            raise ValueError("observed selector missing current forcing")
        o, g = f(observed["outdoor_c"]), f(observed["internal_kw"])
        if not physical[0] <= o <= physical[1] or not physical[2] <= g <= physical[3]:
            raise ValueError("current observation outside rectangle")
        physical = o, o, g, g
    cap = f(event_cap) if 72 <= index < 80 else Fraction(13)
    maximum = maximum_heat(cap, physical[0], card)
    exponent = declared_exponential()[1]
    inner = heat_window(tin, next_inner, physical, maximum, exponent, True)
    outer = heat_window(tin, next_inner, physical, maximum, exponent, False)
    q, label, strict, support = None, None, False, False
    if inner is not None:
        if inner[0] <= 0 <= inner[1]:
            q, label = Fraction(0), "strict_off"
        else:
            q, label = max(inner[0], min(inner[1], rnd(sum(inner)/2, 100))), "strict_midpoint"
        strict = True
    elif (f(epsilon) == 0 and index+1 in card["checkpoint_indices"] and next_inner == (Fraction(20), Fraction(20))
          and (not active or physical[0] == physical[1] and physical[2] == physical[3]) and outer is not None):
        q = max(outer[0], min(outer[1], rnd(sum(outer)/2, 100)))
        label, support = "checkpoint_support_only", True
    return {"q": q, "selection": label, "inner": inner, "outer": outer,
            "strict_selection": strict, "support_only": support, "committed": active, "cap": cap}


def thermodynamics(tin, q, o, g, card, exponent=None, precision=130):
    """Exact Fraction corner integration, then one directed output conversion."""
    exponent = true_exponential() if exponent is None else exponent
    h, c, dt = (f(card[k]) for k in ("H_kw_K", "C_kwh_K", "dt_h"))
    equilibrium = o+(g+q)/h
    endpoints, zone, environment = [], [], []
    for t in set(tin):
        for e in set(exponent):
            after = equilibrium+(t-equilibrium)/e
            integral = equilibrium*dt+(t-equilibrium)*(c/h)*(1-1/e)
            z = c*(after-t)
            env = h*(o*dt-integral)
            if z-(g+q)*dt-env != 0:
                raise ArithmeticError("independent analytic conservation identity")
            endpoints.append(after)
            zone.append(z)
            environment.append(env)
    return {"temperature": outward(endpoints, precision), "zone": outward(zone, precision),
            "environment": outward(environment, precision), "equilibrium_offset": equilibrium-20}


def physical_channels(q, o, g, card):
    c = cop(o, card)
    hp = min(q, Fraction(16))
    backup = q-hp
    compressor = hp/c
    active = Fraction(".2") if q > 0 else Fraction(0)
    power = {"useful_heat_kw": q, "hp_heat_kw": hp, "backup_heat_kw": backup,
             "compressor_electrical_kw": compressor, "backup_electrical_kw": backup,
             "control_kw": Fraction(".02"), "active_aux_kw": active, "auxiliary_kw": Fraction(".02")+active,
             "electrical_kw": compressor+backup+Fraction(".02")+active,
             "ambient_heat_absorbed_kw": hp-compressor, "flow_kg_s": q/Fraction("20.9")}
    dt = f(card["dt_h"])
    energy = {"useful_heat_kwh": q*dt, "compressor_electrical_kwh": compressor*dt,
              "backup_electrical_kwh": backup*dt, "control_electrical_kwh": Fraction(".02")*dt,
              "active_aux_electrical_kwh": active*dt, "electrical_kwh": power["electrical_kw"]*dt,
              "ambient_heat_absorbed_kwh": power["ambient_heat_absorbed_kw"]*dt, "internal_gain_kwh": g*dt}
    return power, energy


def coefficient_audit(coefficients, index):
    nonzero = [(j, x) for j, x in enumerate(coefficients) if x]
    encode = lambda x: {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    return {"index": index, "coefficient_count": len(coefficients), "nonzero_count": len(nonzero),
            "coefficient_sha256": digest([encode(x) for x in coefficients]),
            "first_nonzero": None if not nonzero else {"index": nonzero[0][0], "value": encode(nonzero[0][1])},
            "conclusion": "proved_exact_identity" if not nonzero else "proved_not_exact_rational_sequence"}


class Audit:
    def __init__(self):
        self.comparisons = 0

    def require(self, condition, message):
        self.comparisons += 1
        if not condition:
            raise AssertionError(message)

    def scalar(self, actual, expected, message):
        self.require(isinstance(actual, str) and f(actual) == f(expected), message)

    def pair(self, actual, expected, message):
        self.require(numeric_pair(actual) == expected, message)

    def flag(self, actual, expected, message):
        self.require(type(actual) is bool and actual is bool(expected), message)


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def text(value, precision=100, direction=ROUND_HALF_EVEN):
    value = f(value)
    result = CTX[precision, direction].divide(Decimal(value.numerator), Decimal(value.denominator))
    return "0" if not result else str(result)


def pair_text(value, precision=100):
    return None if value is None else [text(value[0], precision, ROUND_FLOOR), text(value[1], precision, ROUND_CEILING)]


def interval_balance(intervals, positive, negative):
    lo = sum((intervals[k][0] for k in positive), Fraction(0))-sum((intervals[k][1] for k in negative), Fraction(0))
    hi = sum((intervals[k][1] for k in positive), Fraction(0))-sum((intervals[k][0] for k in negative), Fraction(0))
    return outward((lo, hi), 64)


def declared_plant(t, tin, q, o, g, card):
    """Reconstruct the declared arithmetic; this is not the independent truth bound."""
    center, exponent = declared_exponential()
    c, h, dt = (f(card[k]) for k in ("C_kwh_K", "H_kw_K", "dt_h"))
    equilibrium = o+(g+q)/h
    after = rnd(equilibrium+(t-equilibrium)/center, 100)
    trajectory = thermodynamics(tin, q, o, g, card, exponent, 100)
    power, energy = physical_channels(q, o, g, card)
    integral = equilibrium*dt+(t-equilibrium)*c/h*(1-1/center)
    energy.update(zone_delta_kwh=c*(after-t), envelope_exchange_kwh=h*(o*dt-integral))
    point = {k: rnd(v, 64) for k, v in {**power, **energy}.items()}
    intervals = {k: outward((v, v), 64) for k, v in {**power, **energy}.items()}
    physical = thermodynamics(tin, q, o, g, card, exponent, 64)
    intervals["zone_delta_kwh"] = physical["zone"]
    intervals["envelope_exchange_kwh"] = physical["environment"]
    point["balance_residual_kwh"] = rnd(point["zone_delta_kwh"]-point["useful_heat_kwh"]
        -point["internal_gain_kwh"]-point["envelope_exchange_kwh"], 64)
    point["thermal_source_balance_residual_kwh"] = rnd(point["useful_heat_kwh"]-point["compressor_electrical_kwh"]
        -point["backup_electrical_kwh"]-point["ambient_heat_absorbed_kwh"], 64)
    intervals["balance_residual_kwh"] = interval_balance(intervals, ("zone_delta_kwh",),
        ("useful_heat_kwh", "internal_gain_kwh", "envelope_exchange_kwh"))
    intervals["thermal_source_balance_residual_kwh"] = interval_balance(intervals, ("useful_heat_kwh",),
        ("compressor_electrical_kwh", "backup_electrical_kwh", "ambient_heat_absorbed_kwh"))
    return after, trajectory["temperature"], point, intervals


def check_plant(audit, row, t, tin, true_tin, q, o, g, cap, card):
    """Check all serialized channels and independently enclose actual RC dynamics."""
    after, after_interval, point, intervals = declared_plant(t, tin, q, o, g, card)
    power, exact_energy = physical_channels(q, o, g, card)
    audit.require(0 <= q <= 22 and power["electrical_kw"] <= cap and power["flow_kg_s"] <= 2,
                  "exact physical command cap/flow")
    audit.scalar(row["temperature_after_c"], after, "declared100 point advance")
    audit.pair(row["temperature_after_interval_c"], after_interval, "declared100 cumulative advance")
    audit.require(subset((after, after), after_interval), "reported point in reported arithmetic enclosure")
    truth = thermodynamics(tin, q, o, g, card)
    true_chain = thermodynamics(true_tin, q, o, g, card)
    audit.require(subset(truth["temperature"], after_interval), "independent whole-current-enclosure propagation")
    audit.require(subset(true_chain["temperature"], after_interval), "independent130 true trajectory carried")
    for key in POWER+ENERGY:
        audit.scalar(row["point_"+key], point[key], "point64 "+key)
        audit.pair(row["interval_"+key], intervals[key], "outward64 "+key)
    for key, value in {**power, **exact_energy}.items():
        audit.require(subset((value, value), intervals[key]), "exact physical channel enclosed "+key)
    audit.require(subset(truth["zone"], intervals["zone_delta_kwh"]), "independent integrated zone energy")
    audit.require(subset(truth["environment"], intervals["envelope_exchange_kwh"]), "independent integrated envelope energy")
    for key in ("balance_residual_kwh", "thermal_source_balance_residual_kwh"):
        audit.require(intervals[key][0] <= 0 <= intervals[key][1], "physical conservation interval "+key)
    comfort = subset(tin, COMFORT) and subset(after_interval, COMFORT)
    balance = all(abs(point[key]) <= SUPPORT for key in ("balance_residual_kwh", "thermal_source_balance_residual_kwh"))
    audit.flag(row["continuous_comfort_supported"], comfort, "whole-hold continuous comfort")
    audit.flag(row["physical_caps_supported"], True, "physical caps declaration")
    audit.flag(row["balance_supported"], balance, "numerical balance support")
    audit.scalar(row["cop"], rnd(cop(o, card), 64), "actual-source COP")
    audit.scalar(row["point_decay_denominator"], declared_exponential()[0], "declared point decay")
    offset = o+(g+q)/f(card["H_kw_K"])-20
    audit.require(row["equilibrium_offset_exact"] == fraction_record(offset), "exact rational equilibrium coefficient")
    return after, after_interval, true_chain["temperature"], comfort, balance, offset


def totals(rows):
    answer = {}
    for key in ENERGY:
        answer["point_"+key] = rnd(sum((f(r["point_"+key]) for r in rows), Fraction(0)), 64)
        pairs = [numeric_pair(r["interval_"+key]) for r in rows]
        answer["interval_"+key] = outward((sum((p[0] for p in pairs), Fraction(0)),
                                           sum((p[1] for p in pairs), Fraction(0))), 64)
    return answer


def check_totals(audit, actual, expected, label):
    for key, value in expected.items():
        if key.startswith("interval_"):
            audit.pair(actual[key], value, label+" "+key)
        else:
            audit.scalar(actual[key], value, label+" "+key)


def check_summary(audit, summary, rows, t, tin, strict, support_only):
    check_totals(audit, summary, totals(rows), "whole horizon/prefix")
    audit.require(type(summary["completed_steps"]) is int and summary["completed_steps"] == len(rows), "summary physical-row denominator")
    audit.scalar(summary["final_temperature_c"], t, "summary raw final point")
    audit.pair(summary["final_temperature_interval_c"], tin, "summary raw final enclosure")
    audit.flag(summary["strict_path_service"], strict, "summary strict service")
    audit.flag(summary["support_only_used"], support_only, "sticky numerical-only support")
    audit.require(type(summary["active_heat_commands"]) is int and summary["active_heat_commands"] == sum(f(r["heat_kw"]) > 0 for r in rows), "active command denominator")
    audit.require(type(summary["tiny_positive_heat_commands"]) is int and summary["tiny_positive_heat_commands"] == sum(0 < f(r["heat_kw"]) < SUPPORT for r in rows), "tiny positive commands retain auxiliaries")
    for key, channel in (("max_energy_balance_residual_kwh", "balance_residual_kwh"),
                         ("max_source_balance_residual_kwh", "thermal_source_balance_residual_kwh")):
        audit.scalar(summary[key], rnd(max((abs(f(r["point_"+channel])) for r in rows), default=Fraction(0)), 64), key)
    periods = {"pre_event": (0, 72), "event": (72, 80), "recovery_to_44h": (80, 176), "after_44h": (176, 192)}
    audit.require(set(summary["periods"]) == set(periods), "all four nonoverlapping energy phases")
    for label, (lo, hi) in periods.items():
        check_totals(audit, summary["periods"][label], totals([r for r in rows if lo <= r["index"] < hi]), label)


def decode_trace(reference, registry=None):
    """Independent lossless codec; no driver imports or missing/null conflation."""
    if isinstance(reference, list):
        if all(isinstance(row, dict) for row in reference):
            return reference
        raise ValueError("trace list rows")
    if not isinstance(reference, dict):
        raise ValueError("trace body/reference")
    if set(reference) == {"body_sha256"}:
        key = reference["body_sha256"]
        if not isinstance(key, str) or registry is None or key not in registry or digest(registry[key]) != key:
            raise ValueError("unbound content-addressed trace body")
        body = registry[key]
    else:
        body = reference
    if body.get("codec") == "verbatim/1.0.0" and set(body) == {"codec", "rows"}:
        rows = body["rows"]
        if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
            return rows
        raise ValueError("verbatim rows")
    if body.get("codec") != "columns/1.0.0" or set(body) != {"codec", "columns", "rows"}:
        raise ValueError("unknown trace codec")
    columns, rows = body["columns"], body["rows"]
    if (not isinstance(columns, list) or not all(isinstance(c, str) for c in columns)
            or columns != sorted(set(columns)) or not isinstance(rows, list)
            or any(not isinstance(row, list) or len(row) != len(columns) for row in rows)):
        raise ValueError("lossless column shape")
    return [dict(zip(columns, row)) for row in rows]


def check_source_case(audit, parent):
    analysis = parent["result"]
    card, forcing = analysis["context"]["card"], analysis["context"]["forcing"]
    audit.require(parent["status"] == analysis["status"], "source status mirror")
    audit.require(parent["parent_case_id"] == analysis["case_id"] == forcing["case_id"], "source forcing identity")
    audit.require(parent["mode"] == analysis["mode"] and f(parent["epsilon_c"]) == f(analysis["epsilon_c"]), "source information/service identity")
    audit.require(analysis["input_sha256"] == {"card": digest(card), "forcing": digest(forcing),
        "request": digest({"mode": parent["mode"], "epsilon_c": analysis["epsilon_c"]})}, "source semantic input digest")
    audit.require((f(card["C_kwh_K"]), f(card["H_kw_K"]), f(card["dt_h"])) == (5, Fraction(".2"), Fraction(".25")), "fixed source RC physics")
    audit.require(card["cop_source_c"] == ["-10", "10", "30", "65"] and list(map(f, card["cop_at_supply"])) == list(map(Fraction, ("2.4", "3.4", "4.2", "4.5"))), "fixed source COP")
    audit.require(1 <= len(forcing["rows"]) <= 192 and card["checkpoint_indices"][-1] == len(forcing["rows"]), "source complete horizon")
    for index, row in enumerate(forcing["rows"]):
        forcing_bounds(row, index)
    return analysis, card, forcing


def check_execution(parent, result, registry=None, expected_core_sha256=None):
    """Audit one authored or registered execution; never execute a model or solve K."""
    audit = Audit()
    analysis, card, forcing = check_source_case(audit, parent)
    mode, epsilon = parent["mode"], f(parent["epsilon_c"])
    path, arm = result["path"], result["arm"]
    audit.require(path in PATHS and arm in ARMS and mode in MODES, "execution alternatives")
    audit.require(result["schema"] == "en05-finite-thermal-execution/1.0.0", "execution schema")
    audit.require(result["case_id"] == parent["case_id"] and result["parent_case_id"] == parent["parent_case_id"], "execution case identity")
    audit.require(result["mode"] == mode and f(result["epsilon_c"]) == epsilon, "execution information/service identity")
    audit.require(result["source_case_sha256"] == digest(parent), "full source-row data pin")
    if expected_core_sha256 is not None:
        audit.require(result["source_sha256"] == expected_core_sha256, "actual finite implementation pin")
    audit.require(result["control_precision"] == 100 and result["report_precision"] == 64 and f(result["execution_support_tolerance"]) == SUPPORT, "distinct numerical precision/support contract")
    audit.require(result["control_authority"] == "none" and result["physical_measurements"] == 0, "no physical operation/evidence")
    trace = decode_trace(result["trace"], registry)
    audit.require(len(trace) <= len(forcing["rows"]), "bounded full/prefix trace")
    for field in ("completion", "numeric_support", "strict_path_service"):
        audit.require(type(result[field]) is bool, "typed result gate "+field)
    if parent["status"] == "full_cap_infeasible":
        audit.require(result["status"] == "unavailable" and not trace and result["summary"] is None
                      and result["prefix_summary"] is None and not any(result[k] for k in ("completion", "numeric_support", "strict_path_service")), "source universal negative retained as unavailable")
        return {"comparisons": audit.comparisons, "status": "unavailable", "physical_steps": 0,
                "completion": False, "numeric_support": False, "strict_path_service": False}
    selected = analysis["capped_kernel"] if arm == "capped" else analysis["baseline_kernel"]
    audit.require(selected["status"] == "certified_feasible" and len(selected["inner"]) == len(forcing["rows"])+1, "selected immutable source kernel")
    cap = f(analysis["cap_upper_kw"]) if arm == "capped" else Fraction(13)
    audit.scalar(result["event_cap_kw"], cap, "source cap/arm role")
    audit.require(result["selected_kernel_sha256"] == digest(selected), "entire selected source kernel pinned")
    t, tin, true_tin = Fraction(20), (Fraction(20), Fraction(20)), (Fraction(20), Fraction(20))
    strict, support_used, numeric_supported, stopped = True, False, True, False
    physical_rows, coefficients, exact_audits = [], [], []
    for index, row in enumerate(trace):
        audit.require(not stopped and type(row["index"]) is int and row["index"] == index, "prefix order/stop boundary")
        audit.scalar(row["temperature_before_c"], t, "raw carried point, no reset")
        audit.pair(row["temperature_before_interval_c"], tin, "raw cumulative enclosure carry")
        audit.require(subset(true_tin, tin), "own130 trajectory inside current whole enclosure")
        audit.flag(row["committed"], committed(mode, index), "information-order event mask")
        next_raw = selected["inner"][index+1]
        audit.require(row["next_inner_c"] == next_raw, "literal next immutable source inner kernel")
        current, target = numeric_pair(selected["inner"][index]), numeric_pair(next_raw)
        member = subset(tin, current)
        audit.flag(row["current_kernel_membership"], member, "strict whole-current kernel membership")
        continuation = epsilon == 0 and index in card["checkpoint_indices"] and support_used and distance(tin, current) <= SUPPORT
        if not member and not continuation:
            audit.require(row["status"] == "selection_unresolved" and index == len(trace)-1, "failed current admission retained")
            numeric_supported, stopped = False, True
            break
        audit.flag(row["support_only_checkpoint_continuation"], not member and continuation, "EPS0 numerical-only continuation")
        strict = strict and member
        bounds = forcing_bounds(forcing["rows"][index], index)
        o, g = realization(bounds, path, index)
        observed = row["observed_current_at_selection"]
        if committed(mode, index):
            audit.require(observed is None, "no actual-current/path input before committed action")
        else:
            audit.require(isinstance(observed, dict) and set(observed) == {"outdoor_c", "internal_kw"}, "only current actual observation admitted")
            audit.scalar(observed["outdoor_c"], o, "observed current outdoor path")
            audit.scalar(observed["internal_kw"], g, "observed current gain path")
        choice = selection(card, mode, index, tin, target, selected["event_cap_kw"], parent["epsilon_c"], forcing["rows"][index], observed)
        request = {"card": card, "mode": mode, "index": index, "temperature_c": row["temperature_before_c"],
            "temperature_interval_c": row["temperature_before_interval_c"], "next_inner_c": next_raw,
            "event_cap_kw": selected["event_cap_kw"], "epsilon_c": parent["epsilon_c"],
            "forcing_row": forcing["rows"][index], "observed_current": observed}
        audit.require(row["selection_input_sha256"] == digest(request), "literal causal selector input digest")
        audit.pair(row["inner_heat_kw"], choice["inner"], "independent declared100 strict heat window")
        audit.pair(row["outer_heat_kw"], choice["outer"], "independent declared100 diagnostic outward window")
        for field in ("strict_selection", "support_only"):
            audit.flag(row[field], choice[field], "finite policy flag "+field)
        audit.require(row["selection"] == choice["selection"], "off-priority else inward midpoint / constrained fallback")
        if choice["q"] is None:
            audit.require(row["heat_kw"] is None and row["status"] == "selection_unresolved" and index == len(trace)-1,
                          "unavailable finite command retained, no source-infeasibility promotion")
            numeric_supported, stopped = False, True
            break
        q = choice["q"]
        audit.scalar(row["heat_kw"], q, "exact finite serialized control")
        audit.scalar(row["cap_kw"], choice["cap"], "event and outside-event actual cap")
        audit.scalar(row["actual_outdoor_c"], o, "actual outdoor retained after selection")
        audit.scalar(row["actual_internal_kw"], g, "actual gain retained after selection")
        if "temperature_after_c" not in row:
            audit.require(row["status"] == "step_error" and index == len(trace)-1 and isinstance(row.get("error"), dict), "plant failure retains selected action/realized forcing")
            numeric_supported, stopped = False, True
            break
        t, tin, true_tin, comfort, balance, offset = check_plant(audit, row, t, tin, true_tin, q, o, g, choice["cap"], card)
        physical_rows.append(row)
        coefficients.append(offset)
        next_member = subset(tin, target)
        audit.flag(row["next_kernel_membership"], next_member, "strict whole-next source membership")
        audit.scalar(row["next_kernel_distance_c"], rnd(distance(tin, target), 100, ROUND_CEILING), "numeric-only source-kernel distance")
        checkpoint = index+1 in card["checkpoint_indices"]
        checkpoint_strict, checkpoint_supported = True, True
        if checkpoint:
            band = Fraction(20)-epsilon, Fraction(20)+epsilon
            checkpoint_strict, checkpoint_supported = subset(tin, band), distance(tin, band) <= SUPPORT
            audit.flag(row["checkpoint_strict"], checkpoint_strict, "strict entire checkpoint enclosure")
            audit.flag(row["checkpoint_numerical_support"], checkpoint_supported, "separate numeric checkpoint support")
            exact = coefficient_audit(coefficients, index+1)
            actual_audit = result["checkpoint_exact_audits"][len(exact_audits)]
            for key, value in exact.items():
                audit.require(type(actual_audit[key]) is type(value) and actual_audit[key] == value, "exact rational prefix audit "+key)
            audit.scalar(actual_audit["temperature_c"], t, "audit rounded point is not exact theorem")
            audit.pair(actual_audit["temperature_interval_c"], tin, "audit cumulative enclosure")
            audit.flag(actual_audit["strict_band_membership"], checkpoint_strict, "audit strict membership")
            audit.flag(actual_audit["numerical_support"], checkpoint_supported, "audit numeric support")
            exact_audits.append(exact)
        else:
            audit.require(row["checkpoint_strict"] is None and row["checkpoint_numerical_support"] is None, "only declared checkpoint audits")
        support_used = support_used or choice["support_only"]
        strict = strict and choice["strict_selection"] and next_member and checkpoint_strict
        if epsilon == 0 and checkpoint and any(coefficients):
            strict = False
        supported_next = next_member or choice["support_only"] and checkpoint and distance(tin, target) <= SUPPORT
        supported_checkpoint = not checkpoint or checkpoint_strict or epsilon == 0 and choice["support_only"] and checkpoint_supported
        step_supported = comfort and balance and supported_next and supported_checkpoint
        audit.require(row["status"] == ("step_supported" if step_supported else "step_unresolved"), "separate supported/exact-service row decision")
        if not step_supported:
            audit.require(index == len(trace)-1, "first unsupported step preserved as final prefix row")
            numeric_supported, stopped = False, True
    audit.require(len(result["checkpoint_exact_audits"]) == len(exact_audits), "all and only completed prefix checkpoint audits")
    complete = not stopped and len(physical_rows) == len(forcing["rows"])
    audit.require(complete or stopped, "incomplete execution lacks an independently established terminal failure")
    if stopped:
        audit.require(isinstance(result.get("reason"), str) and isinstance(trace[-1].get("reason"), str), "typed retained first terminal cause")
        if trace[-1]["status"] == "step_error":
            cause = trace[-1].get("error")
            audit.require(isinstance(cause, dict) and isinstance(cause.get("class"), str)
                          and bool(cause["class"]) and isinstance(cause.get("reason"), str), "typed retained plant error cause")
    audit.flag(result["completion"], complete, "completion denominator")
    audit.flag(result["numeric_support"], complete and numeric_supported, "numerical support is separate service gate")
    audit.flag(result["strict_path_service"], complete and strict, "sticky strict path service")
    expected_status = "completed" if complete else "execution_error" if trace and trace[-1]["status"] == "step_error" else "partial_unresolved"
    audit.require(result["status"] == expected_status, "full/prefix/error status retained")
    if complete:
        audit.require(result["prefix_summary"] is None, "completed result has no substituted prefix")
        check_summary(audit, result["summary"], physical_rows, t, tin, strict, support_used)
    else:
        audit.require(result["summary"] is None, "incomplete result cannot claim full horizon totals")
        check_summary(audit, result["prefix_summary"], physical_rows, t, tin, False, support_used)
    return {"comparisons": audit.comparisons, "status": result["status"], "physical_steps": len(physical_rows),
            "completion": complete, "numeric_support": complete and numeric_supported, "strict_path_service": complete and strict,
            "checkpoint_conclusions": [r["conclusion"] for r in exact_audits],
            "active_heat_commands": sum(f(r["heat_kw"]) > 0 for r in physical_rows),
            "tiny_positive_heat_commands": sum(0 < f(r["heat_kw"]) < SUPPORT for r in physical_rows),
            "phases": None if not complete else result["summary"]["periods"]}


def point_differences(a, b, prefix=""):
    answer = {}
    for key in sorted(set(a) & set(b)):
        path = prefix+key
        if isinstance(a[key], dict) and isinstance(b[key], dict):
            answer.update(point_differences(a[key], b[key], path+"."))
        elif isinstance(a[key], str) and isinstance(b[key], str):
            try:
                answer[path] = f(a[key])-f(b[key])
            except (ValueError, ArithmeticError):
                pass
    return answer


def interval_differences(a, b, prefix=""):
    answer = {}
    for key in sorted(set(a) & set(b)):
        path = prefix+key
        if isinstance(a[key], dict) and isinstance(b[key], dict):
            answer.update(interval_differences(a[key], b[key], path+"."))
        elif key.startswith("interval_"):
            x, y = numeric_pair(a[key]), numeric_pair(b[key])
            answer[path] = x[0]-y[1], x[1]-y[0]
    return answer


def interval_sign(pair):
    return ("strictly_negative" if pair[1] < 0 else "strictly_positive" if pair[0] > 0 else
            "exact_zero" if pair == (0, 0) else "contains_zero")


def check_pair(audit, pair, parent, path, capped, uncapped):
    audit.require(pair["parent_case_id"] == parent["case_id"] and pair["path"] == path
        and pair["mode"] == parent["mode"] and pair["epsilon_c"] == parent["epsilon_c"], "matched pair identity")
    complete = all(r["status"] == "completed" and r["result"]["completion"] for r in (capped, uncapped))
    supported = complete and all(r["result"]["numeric_support"] for r in (capped, uncapped))
    strict = supported and all(r["result"]["strict_path_service"] for r in (capped, uncapped))
    for key, value in {"completion_both": complete, "numeric_support_both": supported, "strict_service_both": strict,
                       "source_unavailable": parent["status"] == "full_cap_infeasible"}.items():
        audit.flag(pair[key], value, "separate paired gate "+key)
    audit.require(pair["status"] == ("available" if supported else "unavailable"), "paired numeric availability")
    keys = ("capped_minus_uncapped_summary", "capped_minus_uncapped_interval_summary", "interval_difference_signs")
    if not supported:
        audit.require(all(pair[k] is None for k in keys), "unavailable pair has no favorable partial energy contrast")
        return
    a, b = capped["result"]["summary"], uncapped["result"]["summary"]
    points, intervals = point_differences(a, b), interval_differences(a, b)
    audit.require(set(pair[keys[0]]) == set(points) and set(pair[keys[1]]) == set(intervals)
        and set(pair[keys[2]]) == set(intervals), "complete paired scalar/interval quantities")
    for key, expected in points.items():
        audit.scalar(pair[keys[0]][key], expected, "point difference (not a sign certificate) "+key)
    for key, expected in intervals.items():
        audit.pair(pair[keys[1]][key], expected, "signed physical interval difference "+key)
        audit.require(pair[keys[2]][key] == interval_sign(expected), "interval-qualified difference sign "+key)


def strict_json(raw):
    def object_pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON object key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite JSON constant "+value)
    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=invalid)


def decode_gzip(raw):
    if len(raw) > MAX_DECODED:
        raise ValueError("compressed artifact exceeds hard read budget")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        data = stream.read(MAX_DECODED+1)
        if len(data) > MAX_DECODED:
            raise ValueError("decoded artifact exceeds1GiB hard limit; no full audit")
    return strict_json(data), len(data)


def confined(root, name, maximum=MAX_DECODED):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("explicit relative path required")
    relative = Path(name)
    if relative.is_absolute() or any(part in (".", "..") for part in relative.parts):
        raise ValueError("path escapes declared root")
    current = root
    for part in relative.parts:
        current = current/part
        if current.is_symlink():
            raise ValueError("symlink path refused")
    if not current.is_file() or not current.resolve().is_relative_to(root.resolve()) or current.stat().st_size > maximum:
        raise ValueError("bounded confined regular file required: "+name)
    return current.read_bytes()


def raw_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_sha(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("externally reviewed raw SHA256 required")
    return value


def load_inputs(workspace_root, freeze_sha256, study_sha256):
    """Pinned data only: no parent solver, optimizer, driver or execution imports."""
    checked_sha(freeze_sha256)
    checked_sha(study_sha256)
    freeze_raw = confined(HERE, "freeze.json")
    if raw_sha(freeze_raw) != freeze_sha256:
        raise ValueError("external freeze pin mismatch")
    freeze = strict_json(freeze_raw)
    if freeze.get("study_id") != STUDY_ID or set(freeze.get("files", {})) != set(MANDATORY):
        raise ValueError("exact nine-file stage freeze required")
    files, local = freeze["files"], {}
    for name, expected in files.items():
        raw = confined(HERE, name)
        if raw_sha(raw) != expected:
            raise ValueError("frozen source/input bytes changed: "+name)
        local[name] = raw
    if files["independent_check.py"] != LOADED_SHA256:
        raise ValueError("loaded independent source does not match freeze")
    contract = strict_json(local["source-contract.json"])
    root = Path(workspace_root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("explicit regular RESEARCH workspace root required")
    root = root.resolve()
    if contract.get("schema") != "en05-finite-thermal-source-contract/1.0.0" or contract.get("study_id") != STUDY_ID:
        raise ValueError("finite source contract identity")
    pins = contract["workspace_files_sha256"]
    if not isinstance(pins, dict) or len(pins) != 25:
        raise ValueError("complete25-file data closure required")
    verified, total = {}, 0
    for name, expected in sorted(pins.items()):
        checked_sha(expected)
        raw = confined(root, name, 128*1024*1024)
        total += len(raw)
        if total > 128*1024*1024 or raw_sha(raw) != expected:
            raise ValueError("source byte closure mismatch/budget: "+name)
        verified[name] = raw
    parent_stage = "demand-flexibility/successors/causal-thermal-admission-v1"
    roles = {"parent_freeze_path": parent_stage+"/freeze.json", "parent_study_path": parent_stage+"/results/study.json.gz",
             "parent_independent_path": parent_stage+"/results/independent.json", "parent_source_contract_path": parent_stage+"/source-contract.json"}
    if any(contract.get(k) != v or v not in verified for k, v in roles.items()):
        raise ValueError("parent role/path binding")
    parent_freeze = strict_json(verified[roles["parent_freeze_path"]])
    inherited = strict_json(verified[roles["parent_source_contract_path"]])
    expected_pins = {parent_stage+"/"+n: h for n, h in parent_freeze["files"].items()}
    expected_pins.update({roles[k]: pins[roles[k]] for k in ("parent_freeze_path", "parent_study_path", "parent_independent_path")})
    expected_pins.update({"thermal-efficiency/"+n: h for n, h in inherited["parent_files_sha256"].items()})
    if expected_pins != pins or len(parent_freeze["files"]) != 9:
        raise ValueError("parent/transitive25-file closure differs")
    parent, _ = decode_gzip(verified[roles["parent_study_path"]])
    independent = strict_json(verified[roles["parent_independent_path"]])
    if (parent.get("source_freeze_sha256") != pins[roles["parent_freeze_path"]]
            or parent.get("status") != "complete_with_certified_infeasible_cases"
            or independent.get("status") != "passed" or independent.get("errors") != []
            or independent.get("all_primary_decisions_resolved") is not True):
        raise ValueError("parent certificate/independent status binding")
    rows = parent["case_analyses"]
    if len(rows) != 72 or len(contract["registered_case_sha256"]) != 72:
        raise ValueError("complete immutable72 source alternatives required")
    parents = {}
    for row in rows:
        key = row["case_id"]
        if key in parents or digest(row) != contract["registered_case_sha256"].get(key):
            raise ValueError("full source-case bytes differ/duplicate")
        if (row["physical_asset_id"] != contract["physical_asset_id"] or row["control_variable"] != contract["control_variable"]
                or digest(row["result"]["context"]["card"]) != contract["source_card_canonical_sha256"]):
            raise ValueError("source physical/control/card identity")
        parents[key] = row
    matrix, protocol = strict_json(local["matrix.json"]), strict_json(local["protocol.json"])
    if (matrix.get("study_id") != STUDY_ID or protocol.get("study_id") != STUDY_ID
            or matrix.get("source_contract_sha256") != raw_sha(local["source-contract.json"])
            or protocol.get("source_contract_sha256") != raw_sha(local["source-contract.json"])):
        raise ValueError("matrix/protocol/contract binding")
    expected = [{"case_id": p+":"+path+":"+arm, "parent_case_id": p, "path": path, "arm": arm}
                for p in parents for path in PATHS for arm in ARMS]
    if matrix["cases"] != expected or len(expected) != 576 or protocol["scheduled_execution_slots"] != 576 or protocol["scheduled_pairs"] != 288:
        raise ValueError("complete ordered576/288 denominator")
    input_hashes = {n: raw_sha(local[n]) for n in ("source-contract.json", "matrix.json", "protocol.json")}
    claim_raw = confined(HERE, "results/capture-claim.json")
    claim = strict_json(claim_raw)
    bindings = {"study_id": STUDY_ID, "source_freeze_sha256": freeze_sha256, "source_files_sha256": files,
                "input_raw_sha256": input_hashes, "workspace_files_sha256": contract["workspace_files_sha256"]}
    if claim.get("status") != "started" or any(claim.get(k) != v for k, v in bindings.items()):
        raise ValueError("atomic first-capture claim/source bindings differ")
    study_raw = confined(HERE, "results/study.json.gz")
    if raw_sha(study_raw) != study_sha256:
        raise ValueError("external first study pin mismatch")
    study, decoded_bytes = decode_gzip(study_raw)
    return study, parents, matrix["cases"], contract, files, input_hashes, {
        "freeze_sha256": freeze_sha256, "study_sha256": study_sha256, "independent_source_sha256": LOADED_SHA256,
        "primary_capture_claim_sha256": raw_sha(claim_raw),
        "compressed_bytes": len(study_raw), "decoded_bytes": decoded_bytes,
        "compressed_target_met": len(study_raw) <= COMPRESSED_TARGET, "decoded_target_met": decoded_bytes <= DECODED_TARGET,
        "hard_decoded_limit_bytes": MAX_DECODED, "source_files_verified": 9, "parent_files_verified": len(verified)}


def check_study(study, parents, slots, contract, files, input_hashes, evidence):
    audit = Audit()
    errors, outcomes, pairs = [], [], []
    def retain(scope, exc):
        errors.append({"scope": scope, "class": type(exc).__name__, "reason": str(exc)})
    try:
        audit.require(study["schema"] == "en05-finite-thermal-policy-study/1.0.0" and study["study_id"] == STUDY_ID, "full study schema/identity")
        audit.require(study["source_freeze_sha256"] == evidence["freeze_sha256"] and study["source_files_sha256"] == files
            and study["input_raw_sha256"] == input_hashes and study["workspace_files_sha256"] == contract["workspace_files_sha256"], "full stage/source byte bindings")
        audit.require(study["scheduled_execution_slots"] == study["retained_execution_slots"] == study["core_execute_calls"] == 576
            and len(study["execution_slots"]) == 576, "all576 actual attempts retained")
        audit.require(study["paired_analysis"]["scheduled_pairs"] == len(study["paired_analysis"]["rows"]) == 288, "all288 paired outcomes retained")
        for key in ("physical_validation", "energy_optimization_claim", "numeric_support_is_strict_service"):
            audit.flag(study[key], False, "proof limit "+key)
        audit.require(study["control_authority"] == "none", "no operating authority")
    except Exception as exc:
        retain("study_header", exc)
    registry = study.get("trace_bodies", {})
    for key, body in registry.items():
        try:
            audit.require(digest(body) == key, "all registry bodies content-addressed")
            decode_trace({"body_sha256": key}, registry)
        except Exception as exc:
            retain("trace_body:"+str(key), exc)
    raw_rows = study.get("execution_slots", [])
    lookup = {}
    for index, slot in enumerate(slots):
        parent = parents[slot["parent_case_id"]]
        item = {"slot_id": slot["case_id"], "arithmetic_reconstruction_passed": False}
        try:
            row = raw_rows[index]
            audit.require(all(row[k] == v for k, v in slot.items()) and row["slot_id"] == slot["case_id"], "ordered execution slot identity")
            audit.flag(row["source_unavailable"], parent["status"] == "full_cap_infeasible", "unavailable source denominator")
            audit.require(row["mode"] == parent["mode"] and row["epsilon_c"] == parent["epsilon_c"], "slot information/service contract")
            if row["status"] == "driver_error":
                cause = row["error"]
                audit.require(isinstance(cause.get("class"), str) and bool(cause["class"]) and isinstance(cause.get("reason"), str), "retained typed driver cause")
                raise ValueError("driver_error retained; no complete physical audit: "+cause["class"]+": "+cause["reason"])
            result = row["result"]
            audit.require(row["status"] == result["status"] and result["path"] == slot["path"] and result["arm"] == slot["arm"], "slot/result identity")
            audit.require(result["source_contract_sha256"] == input_hashes["source-contract.json"], "finite contract raw pin")
            checked = check_execution(parent, result, registry, files["execution.py"])
            item.update(checked, arithmetic_reconstruction_passed=True)
            audit.comparisons += checked["comparisons"]
            lookup[(parent["case_id"], slot["path"], slot["arm"])] = row
        except Exception as exc:
            retain(slot["case_id"], exc)
        outcomes.append(item)
    raw_pairs = study.get("paired_analysis", {}).get("rows", [])
    for index, (parent_id, path) in enumerate((p, path) for p in parents for path in PATHS):
        item = {"parent_case_id": parent_id, "path": path, "arithmetic_reconstruction_passed": False}
        try:
            a, b = (lookup[(parent_id, path, arm)] for arm in ARMS)
            check_pair(audit, raw_pairs[index], parents[parent_id], path, a, b)
            item["arithmetic_reconstruction_passed"] = True
        except Exception as exc:
            retain("pair:"+parent_id+":"+path, exc)
        pairs.append(item)
    try:
        counts = dict(sorted(Counter(r["status"] for r in raw_rows).items()))
        audit.require(study["execution_status_counts"] == counts, "all execution status counts")
        audit.require(study["source_unavailable_slots"] == sum(r["source_unavailable"] for r in raw_rows) == 48, "six source negatives times eight alternatives retained")
        for key, flag in (("strict_service_slots", "strict_path_service"), ("numeric_support_slots", "numeric_support")):
            audit.require(study[key] == sum(r["status"] == "completed" and r["result"][flag] for r in raw_rows), "distinct study count "+key)
        unresolved = any(r["status"] not in ("completed", "unavailable") or r["status"] == "completed" and not r["result"]["numeric_support"]
            or r["status"] == "unavailable" and not r["source_unavailable"] for r in raw_rows)
        audit.require(study["status"] == ("retained_errors_or_numerically_unresolved" if unresolved else "complete_assessment"), "retained error/unresolved phase status")
    except Exception as exc:
        retain("study_counts", exc)
        unresolved = True
    passed = not errors
    return {"schema": "en05-finite-thermal-independent/1.0.0", "study_id": STUDY_ID,
        "status": "passed" if passed and not unresolved else "retained_errors_or_unresolved", "errors": errors,
        "arithmetic_reconstruction_passed": passed, "all_execution_decisions_resolved": not unresolved,
        "evidence": evidence, "comparisons": audit.comparisons, "scheduled_execution_slots": 576,
        "retained_execution_slots": len(outcomes), "scheduled_pairs": 288, "retained_pairs": len(pairs),
        "execution_checks": outcomes, "pair_checks": pairs,
        "independence": "No primary/parent imports or cap optimization; rational Taylor60 plus geometric tail, directed130 physical bounds. Separate declared100/64 arithmetic reconstruction is not independent physical evidence.",
        "scope": "Authored RC plant and finite emitted rational sequences only. Numeric support is not strict exact service; sampled paths are not universal delivery or energy optimality. Exact-zero proof has no quantitative error lower bound.",
        "physical_validation": False, "control_authority": "none"}


def self_test():
    checks = 0
    def require(condition):
        nonlocal checks
        if not condition:
            raise AssertionError(f"authored independent fixture {checks+1}")
        checks += 1
    card = {"C_kwh_K": "5", "H_kw_K": ".2", "dt_h": ".25", "checkpoint_indices": [2],
            "cop_source_c": ["-10", "10", "30", "65"], "cop_at_supply": ["2.4", "3.4", "4.2", "4.5"]}
    e = true_exponential()
    require(e[0] <= Fraction(Context(prec=180).exp(Decimal(".01"))) <= e[1])
    hold = thermodynamics((Fraction(20), Fraction(20)), Fraction(3), Fraction(0), Fraction(1), card)
    require(hold["temperature"] == (Fraction(20), Fraction(20)))
    require(hold["zone"] == (Fraction(0), Fraction(0)) and hold["environment"] == (Fraction(-1), Fraction(-1)))
    require(coefficient_audit([Fraction(0)]*2, 2)["conclusion"] == "proved_exact_identity")
    # A rational-decay numerical model can print exact recovery while the true
    # exp(-.01) model cannot: q=[0,5.97],o0,g1 has coefficients[-15,14.85].
    coefficients = [Fraction(-15), Fraction("14.85")]
    require(coefficients[0]*Fraction(".99")+coefficients[1] == 0)
    require(coefficient_audit(coefficients, 2)["conclusion"] == "proved_not_exact_rational_sequence")
    require(coefficient_audit(coefficients, 2)["first_nonzero"]["index"] == 0)
    require(not committed("commit_event_heat", 71) and committed("commit_event_heat", 72))
    require(not committed("commit_event_heat", 80) and committed("commit_all_heat", 191))
    row = {"index": 0, "outdoor_c": "0", "internal_kw": "1", "outdoor_halfwidth_K": "1", "internal_halfwidth_kw": ".2"}
    q1 = selection(card, "commit_all_heat", 0, (Fraction(20), Fraction(20)), (Fraction("19.5"), Fraction("20.5")),
                   "13", ".05", row, None)
    require(q1["q"] == 0 and q1["selection"] == "strict_off")
    try:
        selection(card, "commit_all_heat", 0, (Fraction(20), Fraction(20)), (Fraction("19.5"), Fraction("20.5")),
                  "13", ".05", row, {"outdoor_c": "0", "internal_kw": "1"})
    except ValueError:
        require(True)
    else:
        require(False)
    power, _ = physical_channels(Fraction("1e-100"), Fraction(15), Fraction(1), card)
    require(power["active_aux_kw"] == Fraction(".2"))
    tiny = thermodynamics((Fraction(20), Fraction(20)), Fraction("1e-100"), Fraction(15), Fraction(1), card)
    require(tiny["zone"][0] > 0 and rnd(tiny["temperature"][0], 100) == 20)
    collapsed = dict(row, outdoor_halfwidth_K="0", internal_halfwidth_kw="0", index=1)
    precise = selection(card, "commit_all_heat", 1, (Fraction(20), Fraction(20)), (Fraction(20), Fraction(20)),
                        "13", "0", collapsed, None)
    require(precise["q"] == 3 and precise["strict_selection"])
    wide_t = Fraction(20)-Fraction("1e-90"), Fraction(20)+Fraction("1e-90")
    limited = selection(card, "commit_all_heat", 1, wide_t, (Fraction(20), Fraction(20)), "13", "0", collapsed, None)
    require(limited["selection"] == "checkpoint_support_only" and limited["support_only"])
    blind = dict(row, index=1)
    refused = selection(card, "commit_all_heat", 1, wide_t, (Fraction(20), Fraction(20)), "13", "0", blind, None)
    require(refused["q"] is None)
    import decimal
    previous = decimal.getcontext().copy()
    try:
        decimal.getcontext().prec = 5
        require(declared_exponential()[1][0] <= true_exponential()[0] <= true_exponential()[1] <= declared_exponential()[1][1])
    finally:
        decimal.setcontext(previous)
    # Literal forcing cannot be rounded in dynamics while a different rational
    # token is used in the polynomial identity audit.
    bad_forcing = dict(row, internal_kw="1."+"0"*119+"1")
    try:
        forcing_bounds(bad_forcing, 0)
    except ValueError:
        require(True)
    else:
        require(False)
    authored_trace = [{"a": None, "n": -2}, {"n": -1}]
    body = {"codec": "verbatim/1.0.0", "rows": authored_trace}
    require(decode_trace({"body_sha256": digest(body)}, {digest(body): body}) == authored_trace)
    columns = {"codec": "columns/1.0.0", "columns": ["a", "b"], "rows": [[None, -2], [True, "0"]]}
    require(decode_trace(columns) == [{"a": None, "b": -2}, {"a": True, "b": "0"}])
    for malformed in ({"codec": "columns/1.0.0", "columns": ["a", "a"], "rows": [[1, 2]]},
                      {"codec": "columns/1.0.0", "columns": ["a"], "rows": [[]]},
                      {"body_sha256": "0"*64}):
        try:
            decode_trace(malformed, {})
        except ValueError:
            require(True)
        else:
            require(False)
    differences = interval_differences({"interval_energy": [".999", "1.001"]}, {"interval_energy": ["1", "1"]})
    require(differences["interval_energy"] == (Fraction("-.001"), Fraction(".001")))
    require(interval_sign(differences["interval_energy"]) == "contains_zero")
    require(interval_sign((Fraction(-2), Fraction(-1))) == "strictly_negative")
    require(interval_sign((Fraction(1), Fraction(2))) == "strictly_positive")
    require(interval_sign((Fraction(0), Fraction(0))) == "exact_zero")
    return {"status": "PASS", "authored_checks": checks, "registered_matrix_loaded": False,
            "registered_execution_calls": 0, "true_precision": 130, "Taylor_terms": 60}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--workspace-root", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    parser.add_argument("--out", type=Path, default=HERE/"results/independent.json")
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), sort_keys=True))
        return 0
    # An absent study is a pending capture, not an empty successful assessment.
    if not (HERE/"results/study.json.gz").is_file():
        parser.error("first primary study absent; registered execution remains pending; no audit performed")
    if args.workspace_root is None or args.freeze_sha256 is None or args.study_sha256 is None:
        parser.error("--workspace-root and externally reviewed --freeze-sha256/--study-sha256 required")
    out = args.out.absolute()
    if out.is_symlink() or not out.parent.is_dir() or out.parent.is_symlink():
        parser.error("existing regular output directory required")
    if args.capture and out.exists():
        parser.error("exclusive first independent report already exists")
    if args.check and not out.is_file():
        parser.error("read-only replay requires the first independent report")
    try:
        inputs = load_inputs(args.workspace_root, args.freeze_sha256, args.study_sha256)
        report = check_study(*inputs)
    except Exception as exc:
        report = {"schema": "en05-finite-thermal-independent/1.0.0", "study_id": STUDY_ID,
            "status": "intake_error_no_full_audit", "arithmetic_reconstruction_passed": False,
            "all_execution_decisions_resolved": False,
            "errors": [{"scope": "source_intake", "class": type(exc).__name__, "reason": str(exc)}],
            "requested_freeze_sha256": args.freeze_sha256, "requested_study_sha256": args.study_sha256,
            "independent_source_sha256": LOADED_SHA256, "physical_validation": False}
    encoded = json.dumps(report, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n"
    if args.capture:
        with out.open("xb") as stream:
            stream.write(encoded)
    elif out.read_bytes() != encoded:
        raise SystemExit("independent read-only replay differs from retained first report")
    sys.stdout.buffer.write(encoded)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
