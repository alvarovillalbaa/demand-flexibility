"""Finite, causal heat selection from immutable continuous-state certificates.

No parent solver is imported and no cap is optimized here. Finite numerical
support, strict service and exact recovery under rational commands are distinct.
"""

from decimal import Context, Decimal, DivisionByZero, InvalidOperation, Overflow, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re


VERSION = "1.0.0"
CONTROL_PRECISION = 100
REPORT_PRECISION = 64
SUPPORT = Fraction("1e-40")
MODES = ("observe_current", "commit_event_heat", "commit_all_heat")
PATHS = ("center", "cold_low", "warm_high", "alternating")
ARMS = ("capped", "uncapped")
SOURCE_CONTRACT_SHA256 = "0fabf6aac25673a7d5b3ba9c9e52e17839c99101fe0f66244709f8741418da6c"
HERE = Path(__file__).resolve().parent
SELF = Path(__file__).resolve()
SOURCE_SHA256 = hashlib.sha256(SELF.read_bytes()).hexdigest()
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
CONTEXTS = {(precision, rounding): Context(prec=precision, rounding=rounding,
    Emin=-999999, Emax=999999, capitals=1, clamp=0, flags=[],
    traps=[InvalidOperation, DivisionByZero, Overflow])
    for precision in (CONTROL_PRECISION, REPORT_PRECISION)
    for rounding in (ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN)}
FIXED_CARD = {
    "C_kwh_K": "5", "H_kw_K": "0.2", "dt_h": "0.25",
    "temperature_min_c": "19.5", "temperature_max_c": "20.5",
    "initial_temperature_c": "20", "checkpoint_temperature_c": "20",
    "hp_max_kw": "16", "backup_max_kw": "6", "control_kw": "0.02",
    "active_aux_kw": "0.20", "flow_max_kg_s": "2", "supply_c": "35",
    "return_c": "30", "water_cp_kj_kg_K": "4.18", "store_capacity_kwh": "0",
    "cop_source_c": ["-10", "10", "30", "65"],
    "cop_at_supply": ["2.4", "3.4", "4.2", "4.5"]}
POWER_FIELDS = ("useful_heat_kw", "hp_heat_kw", "backup_heat_kw", "compressor_electrical_kw",
    "backup_electrical_kw", "control_kw", "active_aux_kw", "auxiliary_kw", "electrical_kw",
    "ambient_heat_absorbed_kw", "flow_kg_s")
ENERGY_FIELDS = ("useful_heat_kwh", "compressor_electrical_kwh", "backup_electrical_kwh",
    "control_electrical_kwh", "active_aux_electrical_kwh", "electrical_kwh",
    "ambient_heat_absorbed_kwh", "internal_gain_kwh", "zone_delta_kwh", "envelope_exchange_kwh",
    "balance_residual_kwh", "thermal_source_balance_residual_kwh")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def number(token):
    require(isinstance(token, str) and len(token) <= 256 and NUMBER.fullmatch(token), "bounded finite decimal string required")
    value = Decimal(token)
    require(value.is_finite() and (not value or abs(value.adjusted()) <= 200), "unsupported numerical range")
    return Fraction(value)


def decimal_text(value, precision=CONTROL_PRECISION, rounding=ROUND_HALF_EVEN):
    value = Fraction(value)
    result = CONTEXTS[precision, rounding].divide(Decimal(value.numerator), Decimal(value.denominator))
    return "0" if result == 0 else str(result)


def rounded(value, upward=False, precision=CONTROL_PRECISION):
    return Fraction(Decimal(decimal_text(value, precision, ROUND_CEILING if upward else ROUND_FLOOR)))


def pair(value, precision=CONTROL_PRECISION):
    return None if value is None else [decimal_text(value[0], precision, ROUND_FLOOR),
                                      decimal_text(value[1], precision, ROUND_CEILING)]


def interval(value):
    require(isinstance(value, list) and len(value) == 2, "two endpoint strings required")
    lo, hi = map(number, value)
    require(lo <= hi, "inverted interval")
    return lo, hi


def subset(left, right):
    return right is not None and right[0] <= left[0] <= left[1] <= right[1]


def distance(left, right):
    return max(Fraction(0), right[0] - left[0], left[1] - right[1])


def _guard():
    require(hashlib.sha256(SELF.read_bytes()).hexdigest() == SOURCE_SHA256, "loaded finite-policy source drift")


def _parameters(card):
    require(isinstance(card, dict) and set(card) == set(FIXED_CARD) | {"checkpoint_indices"}, "unsupported physical card")
    result = {}
    for key, expected in FIXED_CARD.items():
        if isinstance(expected, list):
            require(isinstance(card[key], list) and len(card[key]) == len(expected), "unsupported COP data")
            actual = tuple(map(number, card[key]))
            reference = tuple(map(number, expected))
        else:
            actual, reference = number(card[key]), number(expected)
        require(actual == reference, "changed fixed physical card: " + key)
        result[key] = actual
    checkpoints = card["checkpoint_indices"]
    require(isinstance(checkpoints, list) and checkpoints and checkpoints == sorted(set(checkpoints))
            and all(type(k) is int and 0 < k <= 192 for k in checkpoints), "checkpoint indices required")
    result["checkpoints"] = checkpoints
    return result


def _forcing(row, index):
    require(isinstance(row, dict) and set(row) == {"index", "outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"}
            and type(row["index"]) is int and row["index"] == index, "forcing row/order differs")
    o, g, wo, wg = (number(row[k]) for k in ("outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"))
    require(wo >= 0 and wg >= 0 and g - wg >= 0 and -10 <= o - wo <= o + wo <= 65, "forcing outside supported rectangle")
    return o - wo, o + wo, g - wg, g + wg


def _committed(mode, index):
    require(mode in MODES and type(index) is int and 0 <= index < 192, "unsupported mode/index")
    return mode == "commit_all_heat" or mode == "commit_event_heat" and 72 <= index < 80


def _exponential():
    context = CONTEXTS[CONTROL_PRECISION, ROUND_HALF_EVEN]
    point = context.exp(Decimal(".01"))
    return Fraction(point), (Fraction(context.next_minus(point)), Fraction(context.next_plus(point)))


def _cop(p, outdoor):
    x, y = p["cop_source_c"], p["cop_at_supply"]
    require(x[0] <= outdoor <= x[-1], "COP extrapolation refused")
    i = next(i for i in range(len(x) - 1) if outdoor <= x[i + 1])
    return y[i] + (y[i + 1] - y[i]) * (outdoor - x[i]) / (x[i + 1] - x[i])


def _maximum(p, outdoor, cap):
    if cap < p["control_kw"]:
        return None
    available = cap - p["control_kw"] - p["active_aux_kw"]
    if available <= 0:
        return Fraction(0)
    cop = _cop(p, outdoor)
    return min(Fraction(16), cop * available) + min(Fraction(6), max(Fraction(0), available - 16 / cop))


def _heat(t, target, outdoor, gain, exponent, h):
    values = [h * (target + (target - t) / (e - 1) - outdoor) - gain for e in exponent]
    return min(values), max(values)


def _window(t_bounds, target, forcing, maximum, exponent, h, inward):
    olo, ohi, glo, ghi = forcing
    if inward:
        lo = _heat(t_bounds[0], target[0], olo, glo, exponent, h)[1]
        hi = _heat(t_bounds[1], target[1], ohi, ghi, exponent, h)[0]
        lo, hi = max(Fraction(0), rounded(lo, True)), min(rounded(maximum), rounded(hi))
    else:
        lo = _heat(t_bounds[1], target[0], olo, glo, exponent, h)[0]
        hi = _heat(t_bounds[0], target[1], ohi, ghi, exponent, h)[1]
        lo, hi = max(Fraction(0), rounded(lo)), min(rounded(maximum), rounded(hi, True))
    return None if lo > hi else (lo, hi)


def _midpoint(bounds):
    middle = Fraction(Decimal(decimal_text((bounds[0] + bounds[1]) / 2)))
    return max(bounds[0], min(bounds[1], middle))


def select_heat(*, card, mode, index, temperature_c, temperature_interval_c, next_inner_c,
                event_cap_kw, epsilon_c, forcing_row, observed_current=None):
    """Select heat before the plant receives the realized forcing.

    A committed call rejects observations; a singleton registered rectangle is
    already known without receiving an observation. No path name is accepted.
    """
    _guard()
    p = _parameters(card)
    committed = _committed(mode, index)
    require(index < p["checkpoints"][-1], "selector index outside declared horizon")
    t, bounds = number(temperature_c), interval(temperature_interval_c)
    require(bounds[0] <= t <= bounds[1], "point state outside carried enclosure")
    require(subset(bounds, (p["temperature_min_c"], p["temperature_max_c"])), "carried state outside strict comfort")
    epsilon, cap = number(epsilon_c), number(event_cap_kw)
    require(0 <= epsilon <= Fraction(".5") and Fraction(".02") <= cap <= 13, "unsupported service/cap")
    forcing = _forcing(forcing_row, index)
    request = {"card": card, "mode": mode, "index": index, "temperature_c": temperature_c,
               "temperature_interval_c": temperature_interval_c, "next_inner_c": next_inner_c,
               "event_cap_kw": event_cap_kw, "epsilon_c": epsilon_c, "forcing_row": forcing_row,
               "observed_current": observed_current}
    if committed:
        require(observed_current is None, "committed selector cannot receive current realized forcing")
    else:
        require(isinstance(observed_current, dict) and set(observed_current) == {"outdoor_c", "internal_kw"}, "observed quarter requires exact current fields")
        o, g = number(observed_current["outdoor_c"]), number(observed_current["internal_kw"])
        require(forcing[0] <= o <= forcing[1] and forcing[2] <= g <= forcing[3], "observation outside rectangle")
        forcing = o, o, g, g
    answer = {"status": "selection_unresolved", "selection": None, "heat_kw": None,
              "inner_heat_kw": None, "outer_heat_kw": None, "committed": committed,
              "strict_selection": False, "support_only": False, "reason": None,
              "selection_input_sha256": digest(request)}
    if next_inner_c is None:
        return dict(answer, reason="next source inward kernel is empty")
    target = interval(next_inner_c)
    actual_cap = cap if 72 <= index < 80 else Fraction(13)
    maximum = _maximum(p, forcing[0], actual_cap)
    require(maximum is not None, "cap cannot supply mandatory control")
    _, exponent = _exponential()
    inward = _window(bounds, target, forcing, maximum, exponent, p["H_kw_K"], True)
    outward = _window(bounds, target, forcing, maximum, exponent, p["H_kw_K"], False)
    answer.update(inner_heat_kw=pair(inward), outer_heat_kw=pair(outward), cap_kw=decimal_text(actual_cap))
    if inward is not None:
        zero = inward[0] <= 0 <= inward[1]
        q = Fraction(0) if zero else _midpoint(inward)
        answer.update(selection="strict_off" if zero else "strict_midpoint", strict_selection=True)
    elif (epsilon == 0 and index + 1 in p["checkpoints"] and target == (Fraction(20), Fraction(20))
          and (not committed or forcing[0] == forcing[1] and forcing[2] == forcing[3]) and outward is not None):
        q = _midpoint(outward)
        answer.update(selection="checkpoint_support_only", support_only=True)
    else:
        return dict(answer, reason="no finite inward command; checkpoint-only support fallback unavailable")
    require(0 <= q <= maximum, "serialized command outside exact physical cap projection")
    return dict(answer, status="selected", heat_kw=decimal_text(q))


def _fraction_record(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def plant_step(*, card, temperature_c, temperature_interval_c, heat_kw,
               actual_outdoor_c, actual_internal_kw, cap_kw):
    """Advance the physical ledger after a finite heat command was selected."""
    _guard()
    p = _parameters(card)
    t, bounds = number(temperature_c), interval(temperature_interval_c)
    q, outdoor, gain, cap = map(number, (heat_kw, actual_outdoor_c, actual_internal_kw, cap_kw))
    require(bounds[0] <= t <= bounds[1] and 0 <= q <= 22 and gain >= 0, "invalid state/heat/forcing")
    require(Fraction(".02") <= cap <= 13, "plant cap outside source-supported range")
    cop = _cop(p, outdoor)
    hp, backup = min(q, Fraction(16)), max(Fraction(0), q - 16)
    compressor = hp / cop
    active = p["active_aux_kw"] if q > 0 else Fraction(0)
    electrical = compressor + backup + p["control_kw"] + active
    flow = q / (p["water_cp_kj_kg_K"] * (p["supply_c"] - p["return_c"]))
    require(electrical <= cap and backup <= 6 and flow <= p["flow_max_kg_s"], "physical cap/flow violated")
    equilibrium = outdoor + (gain + q) / p["H_kw_K"]
    center, exponent = _exponential()
    next_values = [equilibrium + (v - equilibrium) / e for v in bounds for e in exponent]
    after_bounds = rounded(min(next_values)), rounded(max(next_values), True)
    after = Fraction(Decimal(decimal_text(equilibrium + (t - equilibrium) / center)))
    require(after_bounds[0] <= after <= after_bounds[1], "new point state escaped cumulative enclosure")
    dt, c, h = p["dt_h"], p["C_kwh_K"], p["H_kw_K"]
    power = {"useful_heat_kw": q, "hp_heat_kw": hp, "backup_heat_kw": backup,
             "compressor_electrical_kw": compressor, "backup_electrical_kw": backup,
             "control_kw": p["control_kw"], "active_aux_kw": active,
             "auxiliary_kw": p["control_kw"] + active, "electrical_kw": electrical,
             "ambient_heat_absorbed_kw": hp - compressor, "flow_kg_s": flow}
    integral_point = equilibrium * dt + (t - equilibrium) * c / h * (1 - 1 / center)
    energy = {"useful_heat_kwh": q * dt, "compressor_electrical_kwh": compressor * dt,
              "backup_electrical_kwh": backup * dt, "control_electrical_kwh": p["control_kw"] * dt,
              "active_aux_electrical_kwh": active * dt, "electrical_kwh": electrical * dt,
              "ambient_heat_absorbed_kwh": (hp - compressor) * dt, "internal_gain_kwh": gain * dt,
              "zone_delta_kwh": c * (after - t), "envelope_exchange_kwh": h * (outdoor * dt - integral_point)}
    exact_intervals = {key: (value, value) for key, value in {**power, **energy}.items()}
    zone_values = [c * (1 - 1 / e) * (equilibrium - v) for v in bounds for e in exponent]
    envelope_values = [h * (outdoor * dt - equilibrium * dt - (v - equilibrium) * c / h * (1 - 1 / e))
                       for v in bounds for e in exponent]
    exact_intervals["zone_delta_kwh"] = min(zone_values), max(zone_values)
    exact_intervals["envelope_exchange_kwh"] = min(envelope_values), max(envelope_values)
    point = {key: decimal_text(value, REPORT_PRECISION) for key, value in {**power, **energy}.items()}
    point["balance_residual_kwh"] = decimal_text(number(point["zone_delta_kwh"]) - number(point["useful_heat_kwh"])
        - number(point["internal_gain_kwh"]) - number(point["envelope_exchange_kwh"]), REPORT_PRECISION)
    point["thermal_source_balance_residual_kwh"] = decimal_text(number(point["useful_heat_kwh"])
        - number(point["compressor_electrical_kwh"]) - number(point["backup_electrical_kwh"])
        - number(point["ambient_heat_absorbed_kwh"]), REPORT_PRECISION)
    reported_intervals = {key: pair(value, REPORT_PRECISION) for key, value in exact_intervals.items()}
    def reported_balance(positive, negative):
        lower = sum((number(reported_intervals[key][0]) for key in positive), Fraction(0)) - sum(
            (number(reported_intervals[key][1]) for key in negative), Fraction(0))
        upper = sum((number(reported_intervals[key][1]) for key in positive), Fraction(0)) - sum(
            (number(reported_intervals[key][0]) for key in negative), Fraction(0))
        return pair((lower, upper), REPORT_PRECISION)
    reported_intervals["balance_residual_kwh"] = reported_balance(
        ("zone_delta_kwh",), ("useful_heat_kwh", "internal_gain_kwh", "envelope_exchange_kwh"))
    reported_intervals["thermal_source_balance_residual_kwh"] = reported_balance(
        ("useful_heat_kwh",), ("compressor_electrical_kwh", "backup_electrical_kwh", "ambient_heat_absorbed_kwh"))
    result = {"temperature_after_c": decimal_text(after), "temperature_after_interval_c": pair(after_bounds),
              "continuous_comfort_supported": subset(bounds, (Fraction("19.5"), Fraction("20.5"))) and subset(after_bounds, (Fraction("19.5"), Fraction("20.5"))),
              "physical_caps_supported": True, "cop": decimal_text(cop, REPORT_PRECISION),
              "equilibrium_offset_exact": _fraction_record(equilibrium - 20),
              "point_decay_denominator": decimal_text(center)}
    result.update({"point_" + key: value for key, value in point.items()})
    result.update({"interval_" + key: value for key, value in reported_intervals.items()})
    result["balance_supported"] = abs(number(point["balance_residual_kwh"])) <= SUPPORT and abs(number(point["thermal_source_balance_residual_kwh"])) <= SUPPORT
    return result


def _contract():
    _guard()
    raw = (HERE / "source-contract.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SOURCE_CONTRACT_SHA256, "fixed finite-execution source contract drift")
    return json.loads(raw)


def _case(case_record):
    contract = _contract()
    require(isinstance(case_record, dict) and isinstance(case_record.get("case_id"), str), "source case record required")
    case_id = case_record["case_id"]
    registered = contract["registered_case_sha256"]
    if case_id in registered:
        require(digest(case_record) == registered[case_id], "registered source case changed")
        origin = "registered_source_case"
    else:
        require(case_id.startswith("authored-"), "unknown source case cannot masquerade as registered input")
        origin = "authored_input"
    analysis = case_record["result"]
    require(isinstance(analysis, dict) and analysis.get("schema") == "en05-causal-thermal-analysis/1.0.0"
            and case_record["status"] == analysis["status"], "source analysis status mirror/schema differs")
    context = analysis["context"]
    require(isinstance(context, dict) and set(context) == {"card", "forcing"}, "source context required")
    card, forcing = context["card"], context["forcing"]
    p = _parameters(card)
    require(isinstance(forcing, dict) and set(forcing) == {"case_id", "rows"}, "source forcing fields differ")
    rows = forcing["rows"]
    require(isinstance(rows, list) and 1 <= len(rows) <= 192 and p["checkpoints"][-1] == len(rows), "complete source horizon required")
    for i, row in enumerate(rows):
        bounds = _forcing(row, i)
        realized_values = bounds + ((bounds[0] + bounds[1]) / 2, (bounds[2] + bounds[3]) / 2)
        require(all(number(decimal_text(value)) == value for value in realized_values),
                "realized forcing not exactly representable at control precision100")
    mode, epsilon = case_record["mode"], case_record["epsilon_c"]
    require(mode in MODES and 0 <= number(epsilon) <= Fraction(".5"), "source information/service contract differs")
    require(analysis["case_id"] == forcing["case_id"] == case_record["parent_case_id"]
            and analysis["mode"] == mode and number(analysis["epsilon_c"]) == number(epsilon), "source alternative identity differs")
    expected_inputs = {"card": digest(card), "forcing": digest(forcing),
                       "request": digest({"mode": mode, "epsilon_c": analysis["epsilon_c"]})}
    require(analysis["input_sha256"] == expected_inputs, "source semantic inputs differ")
    if origin == "registered_source_case":
        require(digest(card) == contract["source_card_canonical_sha256"]
                and analysis["source_sha256"] == contract["source_core_sha256"], "source card/core identity differs")
    for key, value in {"physical_asset_id": "t2-heating-plant-001", "control_variable": "heat-pump-and-thermal-store"}.items():
        require(case_record[key] == value, "source physical/control identity differs")
    return contract, analysis, card, forcing, p, origin


def _selected(case_record, analysis, forcing, arm):
    require(arm in ARMS, "registered arm required")
    if analysis["status"] == "full_cap_infeasible":
        return None
    require(analysis["status"] in ("certified_bracket", "standby_feasible"), "source has no resolved feasible cap")
    selected = analysis["capped_kernel"] if arm == "capped" else analysis["baseline_kernel"]
    require(isinstance(selected, dict) and selected.get("schema") == "en05-causal-thermal-kernel/1.0.0"
            and selected["status"] == "certified_feasible", "selected source role is not feasible")
    expected_cap = number(analysis["cap_upper_kw"]) if arm == "capped" else Fraction(13)
    require(number(selected["event_cap_kw"]) == expected_cap, "selected kernel cap/arm differs")
    require(selected["case_id"] == forcing["case_id"] and selected["mode"] == case_record["mode"]
            and number(selected["epsilon_c"]) == number(case_record["epsilon_c"])
            and selected["input_sha256"] == analysis["input_sha256"]
            and selected["source_sha256"] == analysis["source_sha256"], "selected kernel source/request differs")
    require(len(selected["inner"]) == len(selected["outer"]) == len(forcing["rows"]) + 1, "complete source kernel required")
    epsilon = number(case_record["epsilon_c"])
    checkpoints = analysis["context"]["card"]["checkpoint_indices"]
    for index, (inner, outer) in enumerate(zip(selected["inner"], selected["outer"])):
        require(inner is not None and outer is not None, "feasible source has an empty future kernel")
        require(subset(interval(inner), interval(outer)), "source inward/outward nesting differs")
        require(subset(interval(outer), (Fraction("19.5"), Fraction("20.5"))), "source kernel outside comfort")
        if index in checkpoints:
            require(subset(interval(outer), (20 - epsilon, 20 + epsilon)), "source checkpoint kernel outside band")
    require(subset((Fraction(20), Fraction(20)), interval(selected["inner"][0])), "source initial state not admitted")
    return selected


def _realization(bounds, path, index):
    olo, ohi, glo, ghi = bounds
    if path == "center":
        return (olo + ohi) / 2, (glo + ghi) / 2
    if path == "cold_low" or path == "alternating" and index % 2 == 0:
        return olo, glo
    return ohi, ghi


def _audit(coefficients, index):
    nonzero = [(i, v) for i, v in enumerate(coefficients) if v]
    return {"index": index, "coefficient_count": len(coefficients), "nonzero_count": len(nonzero),
            "coefficient_order": "chronological theta_j-minus20; descending powers N-1 through0",
            "coefficient_sha256": digest([_fraction_record(v) for v in coefficients]),
            "first_nonzero": None if not nonzero else {"index": nonzero[0][0], "value": _fraction_record(nonzero[0][1])},
            "conclusion": "proved_exact_identity" if not nonzero else "proved_not_exact_rational_sequence",
            "decay_definition": "a=exp(-1/100), transcendental; not the rational point approximation",
            "scope": "literal rational realized forcing and finite rational ZOH heat in the fixed RC model; no quantitative error lower bound or hardware impossibility claim"}


def _totals(rows):
    result = {}
    for key in ENERGY_FIELDS:
        result["point_" + key] = decimal_text(sum((number(row["point_" + key]) for row in rows), Fraction(0)), REPORT_PRECISION)
        result["interval_" + key] = pair((sum((number(row["interval_" + key][0]) for row in rows), Fraction(0)),
                                                 sum((number(row["interval_" + key][1]) for row in rows), Fraction(0))), REPORT_PRECISION)
    return result


def _summary(trace, t, t_bounds, strict, support_only):
    rows = [row for row in trace if "point_electrical_kwh" in row]
    result = _totals(rows)
    result.update(completed_steps=len(rows), final_temperature_c=decimal_text(t), final_temperature_interval_c=pair(t_bounds),
                  strict_path_service=strict, support_only_used=support_only,
                  active_heat_commands=sum(number(row["heat_kw"]) > 0 for row in rows),
                  tiny_positive_heat_commands=sum(0 < number(row["heat_kw"]) < SUPPORT for row in rows),
                  max_energy_balance_residual_kwh=decimal_text(max((abs(number(row["point_balance_residual_kwh"])) for row in rows), default=Fraction(0)), REPORT_PRECISION),
                  max_source_balance_residual_kwh=decimal_text(max((abs(number(row["point_thermal_source_balance_residual_kwh"])) for row in rows), default=Fraction(0)), REPORT_PRECISION),
                  periods={name: _totals([row for row in rows if lo <= row["index"] < hi]) for name, lo, hi in (
                      ("pre_event", 0, 72), ("event", 72, 80), ("recovery_to_44h", 80, 176), ("after_44h", 176, 192))})
    return result


def execute(case_record, path, arm):
    """Execute one data-bound case/path/arm, retaining any failed prefix."""
    contract, analysis, card, forcing, p, origin = _case(case_record)
    require(path in PATHS and arm in ARMS, "registered path and arm required")
    selected = _selected(case_record, analysis, forcing, arm)
    result = {"schema": "en05-finite-thermal-execution/" + VERSION,
              "case_id": case_record["case_id"], "parent_case_id": case_record["parent_case_id"],
              "mode": case_record["mode"], "epsilon_c": case_record["epsilon_c"], "path": path, "arm": arm,
              "status": "unavailable", "completion": False, "numeric_support": False, "strict_path_service": False,
              "trace": [], "summary": None, "prefix_summary": None, "checkpoint_exact_audits": [],
              "input_origin": origin, "source_case_sha256": digest(case_record),
              "source_contract_sha256": SOURCE_CONTRACT_SHA256, "source_sha256": SOURCE_SHA256,
              "control_authority": "none", "physical_measurements": 0,
              "policy": "strict_off_else_inward_midpoint; EPS0 checkpoint-only outward midpoint support",
              "control_precision": CONTROL_PRECISION, "report_precision": REPORT_PRECISION,
              "execution_support_tolerance": "1e-40", "reason": None}
    if selected is None:
        return dict(result, reason="source_full_cap_infeasible; no arm is promoted by a favorable sampled path")
    result.update(selected_kernel_sha256=digest(selected), event_cap_kw=selected["event_cap_kw"])
    mode, epsilon = case_record["mode"], number(case_record["epsilon_c"])
    t, t_bounds, strict, support_only = Fraction(20), (Fraction(20), Fraction(20)), True, False
    coefficients = []
    def stop(status, reason):
        result.update(status=status, reason=reason, strict_path_service=False,
                      prefix_summary=_summary(result["trace"], t, t_bounds, False, support_only))
        _guard()
        return result
    for index, forcing_row in enumerate(forcing["rows"]):
        row = {"index": index, "temperature_before_c": decimal_text(t), "temperature_before_interval_c": pair(t_bounds),
               "next_inner_c": selected["inner"][index + 1], "committed": _committed(mode, index)}
        current = interval(selected["inner"][index])
        member = subset(t_bounds, current)
        row["current_kernel_membership"] = member
        checkpoint_carry = (epsilon == 0 and index in p["checkpoints"] and support_only and distance(t_bounds, current) <= SUPPORT)
        if not member and not checkpoint_carry:
            row.update(status="selection_unresolved", reason="carried interval outside current strict source kernel")
            result["trace"].append(row)
            return stop("partial_unresolved", row["reason"])
        row["support_only_checkpoint_continuation"] = not member and checkpoint_carry
        strict = strict and member
        bounds = _forcing(forcing_row, index)
        try:
            if row["committed"]:
                observation = None
            else:
                outdoor, gain = _realization(bounds, path, index)
                observation = {"outdoor_c": decimal_text(outdoor), "internal_kw": decimal_text(gain)}
            choice = select_heat(card=card, mode=mode, index=index, temperature_c=decimal_text(t),
                temperature_interval_c=pair(t_bounds), next_inner_c=row["next_inner_c"],
                event_cap_kw=selected["event_cap_kw"], epsilon_c=case_record["epsilon_c"],
                forcing_row=forcing_row, observed_current=observation)
            row.update(choice)
            row["observed_current_at_selection"] = observation
            if choice["status"] != "selected":
                result["trace"].append(row)
                return stop("partial_unresolved", choice["reason"])
            if row["committed"]:
                outdoor, gain = _realization(bounds, path, index)
            cap = number(selected["event_cap_kw"]) if 72 <= index < 80 else Fraction(13)
            row.update(actual_outdoor_c=decimal_text(outdoor), actual_internal_kw=decimal_text(gain))
            advanced = plant_step(card=card, temperature_c=decimal_text(t), temperature_interval_c=pair(t_bounds),
                heat_kw=choice["heat_kw"], actual_outdoor_c=decimal_text(outdoor), actual_internal_kw=decimal_text(gain),
                cap_kw=decimal_text(cap))
            row.update(advanced)
            t, t_bounds = number(advanced["temperature_after_c"]), interval(advanced["temperature_after_interval_c"])
            coefficient = outdoor + (gain + number(choice["heat_kw"])) / p["H_kw_K"] - 20
            coefficients.append(coefficient)
            next_kernel = interval(row["next_inner_c"])
            next_member = subset(t_bounds, next_kernel)
            row["next_kernel_membership"] = next_member
            row["next_kernel_distance_c"] = decimal_text(distance(t_bounds, next_kernel), rounding=ROUND_CEILING)
            row["checkpoint_strict"] = row["checkpoint_numerical_support"] = None
            checkpoint = index + 1 in p["checkpoints"]
            if checkpoint:
                band = Fraction(20) - epsilon, Fraction(20) + epsilon
                row["checkpoint_strict"] = subset(t_bounds, band)
                row["checkpoint_numerical_support"] = distance(t_bounds, band) <= SUPPORT
                audit = _audit(coefficients, index + 1)
                audit.update(temperature_c=decimal_text(t), temperature_interval_c=pair(t_bounds),
                             strict_band_membership=row["checkpoint_strict"], numerical_support=row["checkpoint_numerical_support"])
                result["checkpoint_exact_audits"].append(audit)
            support_only = support_only or choice["support_only"]
            strict = strict and choice["strict_selection"] and next_member and (not checkpoint or row["checkpoint_strict"])
            if epsilon == 0 and checkpoint and result["checkpoint_exact_audits"][-1]["nonzero_count"]:
                strict = False
            supported_next = next_member or choice["support_only"] and checkpoint and distance(t_bounds, next_kernel) <= SUPPORT
            supported_checkpoint = (not checkpoint or row["checkpoint_strict"] or epsilon == 0 and choice["support_only"]
                                    and row["checkpoint_numerical_support"])
            supported = advanced["continuous_comfort_supported"] and advanced["balance_supported"] and supported_next and supported_checkpoint
            row.update(status="step_supported" if supported else "step_unresolved", reason=None if supported else "finite enclosure or balance lacks the declared execution support")
            result["trace"].append(row)
            if not supported:
                return stop("partial_unresolved", row["reason"])
        except Exception as exc:
            row.update(status="step_error", reason=str(exc), error={"class": type(exc).__name__, "reason": str(exc)})
            result["trace"].append(row)
            return stop("execution_error", str(exc))
    _guard()
    result.update(status="completed", completion=True, numeric_support=True, strict_path_service=strict,
                  summary=_summary(result["trace"], t, t_bounds, strict, support_only))
    return result
