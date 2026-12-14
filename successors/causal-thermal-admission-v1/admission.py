"""Independent thermal admission under explicit observation/commitment timing.

There is no actuator or finite command emission. A common-heat window is chosen
before current forcing; observed-quarter windows may depend on that forcing.
"""

from collections import Counter
from decimal import Context, Decimal, DivisionByZero, InvalidOperation, Overflow, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re


VERSION = "1.0.0"
PRECISION = 100
MODES = ("observe_current", "commit_event_heat", "commit_all_heat")
CONTRACT_SHA256 = "92fcae987e0fef64493245c6a7d01534b3c8638a0c58ccbb4ff1392325b96ed4"
CONTRACT_PATH = Path(__file__).resolve().with_name("source-contract.json")
_SELF_PATH = Path(__file__).resolve()
SOURCE_SHA256 = hashlib.sha256(_SELF_PATH.read_bytes()).hexdigest()
_NUMERIC = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
_CTX = {r: Context(prec=PRECISION, rounding=r, Emin=-999999, Emax=999999, capitals=1,
                  clamp=0, flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])
        for r in (ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN)}
CAP_FLOOR, CAP_FULL, CAP_WIDTH = Fraction(".02"), Fraction(13), Fraction(".0001")
FIXED_CARD = {"C_kwh_K": "5", "H_kw_K": "0.2", "dt_h": "0.25", "temperature_min_c": "19.5",
    "temperature_max_c": "20.5", "initial_temperature_c": "20", "checkpoint_temperature_c": "20",
    "hp_max_kw": "16", "backup_max_kw": "6", "control_kw": "0.02", "active_aux_kw": "0.20",
    "flow_max_kg_s": "2", "supply_c": "35", "return_c": "30", "water_cp_kj_kg_K": "4.18",
    "store_capacity_kwh": "0", "cop_source_c": ["-10", "10", "30", "65"],
    "cop_at_supply": ["2.4", "3.4", "4.2", "4.5"]}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def numeric(token):
    require(isinstance(token, str) and len(token) <= 128 and _NUMERIC.fullmatch(token), "finite bounded decimal string required")
    d = Decimal(token)
    require(d.is_finite() and (d == 0 or abs(d.adjusted()) <= 200), "unsupported decimal range")
    return Fraction(d)


def dec(value, rounding=ROUND_HALF_EVEN):
    f = Fraction(value)
    d = _CTX[rounding].divide(Decimal(f.numerator), Decimal(f.denominator))
    require(d.is_finite(), "nonfinite numerical result")
    return "0" if d == 0 else str(d)


def rounded(value, rounding):
    return Fraction(Decimal(dec(value, rounding)))


def _binding():
    require(hashlib.sha256(_SELF_PATH.read_bytes()).hexdigest() == SOURCE_SHA256, "loaded admission source drift")
    raw = CONTRACT_PATH.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == CONTRACT_SHA256, "fixed source contract drift")
    return json.loads(raw)


def _parameters(card):
    require(isinstance(card, dict) and set(card) == set(FIXED_CARD) | {"checkpoint_indices"}, "unsupported physical card fields")
    result = {}
    for key, reference in FIXED_CARD.items():
        if isinstance(reference, list):
            require(isinstance(card[key], list) and len(card[key]) == len(reference), "unsupported COP table")
            value = tuple(numeric(v) for v in card[key])
            expected = tuple(numeric(v) for v in reference)
        else:
            value, expected = numeric(card[key]), numeric(reference)
        require(value == expected, "changed fixed physical card: " + key)
        result[key] = value
    checkpoints = card["checkpoint_indices"]
    require(isinstance(checkpoints, list) and checkpoints and all(type(k) is int for k in checkpoints)
            and checkpoints == sorted(set(checkpoints)) and 0 < checkpoints[0] <= checkpoints[-1] <= 192,
            "bounded ordered checkpoint indices required")
    result["checkpoints"] = checkpoints
    require(CAP_FULL >= result["control_kw"] + result["active_aux_kw"] + result["hp_max_kw"] /
            min(result["cop_at_supply"]) + result["backup_max_kw"], "13kW does not saturate supported plant")
    require(result["water_cp_kj_kg_K"] * (result["supply_c"] - result["return_c"]) * result["flow_max_kg_s"] >= 22,
            "flow restricts heat projection")
    return result


def _request(card, forcing, mode, epsilon_c):
    contract = _binding()
    require(mode in MODES, "unsupported information mode")
    epsilon = numeric(epsilon_c)
    require(0 <= epsilon <= Fraction(1, 2), "checkpoint epsilon outside [0,0.5] K")
    p = _parameters(card)
    require(isinstance(forcing, dict) and set(forcing) == {"case_id", "rows"}
            and isinstance(forcing["case_id"], str) and forcing["case_id"], "forcing identity required")
    raw_rows = forcing["rows"]
    require(isinstance(raw_rows, list) and 1 <= len(raw_rows) <= 192 and p["checkpoints"][-1] == len(raw_rows),
            "complete forcing through final checkpoint required")
    origin = "authored_input"
    if forcing["case_id"] in contract["parent_forcing_sha256"]:
        require(digest(forcing) == contract["parent_forcing_sha256"][forcing["case_id"]], "registered parent forcing changed")
        require(digest(card) == contract["parent_card_canonical_sha256"], "registered parent card changed")
        origin = "registered_parent_case"
    rows = []
    for k, row in enumerate(raw_rows):
        require(isinstance(row, dict) and set(row) == {"index", "outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"}
                and type(row["index"]) is int and row["index"] == k, "forcing chronology/fields differ")
        o, g, wo, wg = (numeric(row[name]) for name in ("outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"))
        require(wo >= 0 and wg >= 0 and g - wg >= 0, "invalid gains/uncertainty rectangle")
        require(p["cop_source_c"][0] <= o - wo <= o + wo <= p["cop_source_c"][-1], "forcing box outside COP domain")
        rows.append((o - wo, o + wo, g - wg, g + wg))
    identity = {key: contract[key] for key in ("physical_asset_id", "control_owner", "control_variable", "control_authority", "source_study_id")}
    identity.update(contract_sha256=CONTRACT_SHA256, parent_card_canonical_sha256=contract["parent_card_canonical_sha256"], input_origin=origin)
    return p, rows, epsilon, identity


def _numerics():
    # The physical card fixes H*dt/C exactly to .01. Decimal.exp is correctly
    # rounded; adjacent precision-100 values enclose the positive multiplier.
    context = _CTX[ROUND_HALF_EVEN]
    center = context.exp(Decimal(".01"))
    lo, hi = Fraction(context.next_minus(center)), Fraction(context.next_plus(center))
    h = Fraction(".2")
    return (lo, hi), ((1 - 1 / lo) / h, (1 - 1 / hi) / h)


def _cop(p, outdoor):
    x, y = p["cop_source_c"], p["cop_at_supply"]
    require(x[0] <= outdoor <= x[-1], "COP extrapolation refused")
    i = next(i for i in range(len(x) - 1) if outdoor <= x[i + 1])
    return y[i] + (y[i + 1] - y[i]) * (outdoor - x[i]) / (x[i + 1] - x[i])


def _maximum(p, outdoor, cap):
    if cap < p["control_kw"]:
        return None
    budget = cap - p["control_kw"] - p["active_aux_kw"]
    if budget <= 0:
        return Fraction(0)
    c = _cop(p, outdoor)
    return min(Fraction(16), c * budget) + min(Fraction(6), max(Fraction(0), budget - 16 / c))


def committed(mode, index):
    return mode == "commit_all_heat" or mode == "commit_event_heat" and 72 <= index < 80


def _finite_decimal(value):
    # Directed endpoints are terminating decimal rationals. Serialize their
    # exact value, including a more precise user-supplied checkpoint band.
    value = Fraction(value)
    denominator, twos, fives = value.denominator, 0, 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    require(denominator == 1, "endpoint is not a terminating decimal")
    scale = max(twos, fives)
    integer = value.numerator * 2 ** (scale - twos) * 5 ** (scale - fives)
    digits = str(abs(integer)).rjust(scale + 1, "0")
    token = digits if scale == 0 else digits[:-scale] + "." + digits[-scale:]
    token = token.rstrip("0").rstrip(".") if "." in token else token
    return ("-" if integer < 0 else "") + token


def _pair(interval):
    return None if interval is None else [_finite_decimal(v) for v in interval]


def _decode(interval):
    if interval is None:
        return None
    require(isinstance(interval, list) and len(interval) == 2, "interval shape differs")
    require(all(isinstance(v, str) and len(v) <= 512 and _NUMERIC.fullmatch(v) for v in interval), "bounded endpoint strings required")
    lo, hi = (Fraction(Decimal(v)) for v in interval)
    require(lo <= hi, "inverted interval")
    return lo, hi


def _member(interval, value):
    return interval is not None and interval[0] <= value <= interval[1]


def _inverse_extrema(z, equilibrium, exponent):
    values = [equilibrium + e * (z - equilibrium) for e in exponent]
    return min(values), max(values)


def _clip(lo, hi, p, band=None):
    lo, hi = max(lo, p["temperature_min_c"]), min(hi, p["temperature_max_c"])
    if band is not None:
        lo, hi = max(lo, band[0]), min(hi, band[1])
    return None if lo > hi else (lo, hi)


def _width_check(next_set, required, active):
    if not active:
        return "not_required"
    if next_set is None:
        return "no_next"
    return "pass" if next_set[1] - next_set[0] >= required else "fail"


def _previous(next_set, bounds, cap, p, exponent, inward, width_gate):
    if next_set is None or width_gate in ("fail", "no_next"):
        return None
    olo, ohi, glo, ghi = bounds
    maximum = _maximum(p, olo, cap)
    if maximum is None:
        return None
    m = rounded(maximum, ROUND_FLOOR if inward else ROUND_CEILING)
    low_values = _inverse_extrema(next_set[0], olo + (glo + m) / p["H_kw_K"], exponent)
    high_values = _inverse_extrema(next_set[1], ohi + ghi / p["H_kw_K"], exponent)
    lo = rounded(low_values[1] if inward else low_values[0], ROUND_CEILING if inward else ROUND_FLOOR)
    hi = rounded(high_values[0] if inward else high_values[1], ROUND_FLOOR if inward else ROUND_CEILING)
    return _clip(lo, hi, p)


def _pins(card, forcing, mode, epsilon_c):
    return {"card": digest(card), "forcing": digest(forcing), "request": digest({"mode": mode, "epsilon_c": epsilon_c})}


def kernel(card, forcing, mode, epsilon_c, event_cap_kw):
    p, rows, epsilon, identity = _request(card, forcing, mode, epsilon_c)
    cap = numeric(event_cap_kw)
    require(0 <= cap <= CAP_FULL, "event cap outside [0,13] kW")
    exponent, beta = _numerics()
    band = (20 - epsilon, 20 + epsilon)
    n = len(rows)
    inner, outer = [None] * (n + 1), [None] * (n + 1)
    inner[-1] = outer[-1] = band
    witnesses = [None] * n
    for k in reversed(range(n)):
        olo, ohi, glo, ghi = rows[k]
        spread = p["H_kw_K"] * (ohi - olo) + ghi - glo
        required = beta[0] * spread, beta[1] * spread
        active = committed(mode, k)
        wi = _width_check(inner[k + 1], required[1], active)
        wo = _width_check(outer[k + 1], required[0], active)
        witnesses[k] = {"index": k, "committed": active, "disturbance_width_kw": _finite_decimal(spread),
            "required_spread_c": [dec(required[0], ROUND_FLOOR), dec(required[1], ROUND_CEILING)],
            "inner_next_width_c": None if inner[k + 1] is None else _finite_decimal(inner[k + 1][1] - inner[k + 1][0]),
            "outer_next_width_c": None if outer[k + 1] is None else _finite_decimal(outer[k + 1][1] - outer[k + 1][0]),
            "inner_width_gate": wi, "outer_width_gate": wo}
        current_cap = cap if 72 <= k < 80 else CAP_FULL
        inner[k] = _previous(inner[k + 1], rows[k], current_cap, p, exponent, True, wi)
        outer[k] = _previous(outer[k + 1], rows[k], current_cap, p, exponent, False, wo)
        if k in p["checkpoints"]:
            for layers in (inner, outer):
                if layers[k] is not None:
                    layers[k] = _clip(*layers[k], p, band)
    in_i, in_o = _member(inner[0], Fraction(20)), _member(outer[0], Fraction(20))
    status = "certified_feasible" if in_i else "certified_infeasible" if not in_o else "numerically_unresolved"
    empty = {name + "_first_empty_index": max((k for k, value in enumerate(layers) if value is None), default=None)
             for name, layers in (("inner", inner), ("outer", outer))}
    counts = {name: dict(sorted(Counter(w[name + "_width_gate"] for w in witnesses).items())) for name in ("inner", "outer")}
    return {"schema": "en05-causal-thermal-kernel/" + VERSION, "case_id": forcing["case_id"], "mode": mode,
        "epsilon_c": epsilon_c, "event_cap_kw": event_cap_kw, "checkpoint_band_c": _pair(band), "status": status,
        "exp_definition": "exp(+H*dt/C)", "exp_multiplier_interval": [dec(v) for v in exponent],
        "beta_interval_K_per_kw": [dec(beta[0], ROUND_FLOOR), dec(beta[1], ROUND_CEILING)],
        "inner": [_pair(v) for v in inner], "outer": [_pair(v) for v in outer], "width_witnesses": witnesses,
        "width_gate_counts": counts, "empty_witness": empty,
        "initial": {"inner": _pair(inner[0]), "outer": _pair(outer[0]), "inside_inner": in_i, "inside_outer": in_o},
        "input_sha256": _pins(card, forcing, mode, epsilon_c), "source_identity": identity, "source_sha256": SOURCE_SHA256,
        "control_authority": "none", "finite_commands_emitted": False}


def _query(result):
    value = {key: result[key] for key in ("event_cap_kw", "status", "initial", "empty_witness", "width_gate_counts")}
    for name in ("inner", "outer"):
        failures = [w for w in result["width_witnesses"] if w[name + "_width_gate"] == "fail"]
        value["first_width_block_" + name] = failures[-1] if failures else None
    return value


def minimum_cap(card, forcing, mode, epsilon_c):
    _, _, _, identity = _request(card, forcing, mode, epsilon_c)
    baseline = kernel(card, forcing, mode, epsilon_c, "13")
    answer = {"schema": "en05-causal-thermal-analysis/" + VERSION, "case_id": forcing["case_id"], "mode": mode,
        "epsilon_c": epsilon_c, "cap_tolerance_kw": ".0001", "cap_lower_kw": None, "cap_upper_kw": None,
        "baseline_kernel": baseline, "lower_kernel": None, "capped_kernel": None, "cap_tests": [_query(baseline)],
        "context": json.loads(canonical({"card": card, "forcing": forcing})),
        "input_sha256": _pins(card, forcing, mode, epsilon_c), "source_identity": identity, "source_sha256": SOURCE_SHA256}
    if baseline["status"] != "certified_feasible":
        answer["status"] = "full_cap_infeasible" if baseline["status"] == "certified_infeasible" else "numerically_unresolved"
        return answer
    standby = kernel(card, forcing, mode, epsilon_c, ".02")
    answer["cap_tests"].append(_query(standby))
    if standby["status"] == "certified_feasible":
        answer.update(status="standby_feasible", cap_lower_kw=".02", cap_upper_kw=".02", capped_kernel=standby)
        return answer
    if standby["status"] == "numerically_unresolved":
        answer.update(status="numerically_unresolved", cap_lower_kw=".02", cap_upper_kw="13", capped_kernel=baseline)
        return answer
    lo, hi, kl, kh = CAP_FLOOR, CAP_FULL, standby, baseline
    status = "certified_bracket"
    for _ in range(64):
        if hi - lo <= CAP_WIDTH:
            break
        midpoint = (lo + hi) / 2
        attempt = kernel(card, forcing, mode, epsilon_c, dec(midpoint))
        answer["cap_tests"].append(_query(attempt))
        if attempt["status"] == "certified_feasible":
            hi, kh = midpoint, attempt
        elif attempt["status"] == "certified_infeasible":
            lo, kl = midpoint, attempt
        else:
            status = "numerically_unresolved"
            break
    else:
        status = "search_budget_exhausted"
    answer.update(status=status, cap_lower_kw=dec(lo), cap_upper_kw=dec(hi), lower_kernel=kl, capped_kernel=kh)
    return answer


def _heat_extrema(t, target, outdoor, gain, exponent, h):
    values = [h * (target + (target - t) / (e - 1) - outdoor) - gain for e in exponent]
    return min(values), max(values)


def _selected_kernel(solution):
    status = solution.get("status")
    require(status in ("certified_bracket", "standby_feasible", "full_cap_infeasible",
                       "numerically_unresolved", "search_budget_exhausted"), "analysis status differs")
    baseline, lower, capped = (solution.get(key) for key in ("baseline_kernel", "lower_kernel", "capped_kernel"))
    require(isinstance(baseline, dict) and numeric(baseline["event_cap_kw"]) == CAP_FULL,
            "analysis baseline cap differs")
    if capped is None:
        require(lower is None and solution.get("cap_lower_kw") is None and solution.get("cap_upper_kw") is None,
                "analysis without feasible cap has inconsistent bracket")
        expected = "certified_infeasible" if status == "full_cap_infeasible" else "numerically_unresolved"
        require(status in ("full_cap_infeasible", "numerically_unresolved") and baseline["status"] == expected,
                "analysis baseline role differs")
        return baseline
    require(isinstance(capped, dict) and capped["status"] == "certified_feasible" and baseline["status"] == "certified_feasible",
            "analysis feasible kernel role differs")
    lo, hi = numeric(solution["cap_lower_kw"]), numeric(solution["cap_upper_kw"])
    require(CAP_FLOOR <= lo <= hi <= CAP_FULL and numeric(capped["event_cap_kw"]) == hi,
            "selected cap differs from declared analysis upper cap")
    if status == "standby_feasible":
        require(lo == hi == CAP_FLOOR and lower is None, "standby analysis differs from exact floor")
    elif lower is None:
        require(status == "numerically_unresolved" and lo == CAP_FLOOR and hi == CAP_FULL,
                "analysis missing lower certificate")
    else:
        require(isinstance(lower, dict) and lower["status"] == "certified_infeasible"
                and numeric(lower["event_cap_kw"]) == lo, "analysis lower cap role differs")
        if status == "certified_bracket":
            require(hi - lo <= CAP_WIDTH, "analysis bracket exceeds registered width")
        else:
            require(status in ("numerically_unresolved", "search_budget_exhausted"), "analysis bracket status differs")
    return capped


def heat_window(solution, index, T, observed_current=None):
    """Return a proven heat interval or symbolic uncertainty, never a command.

    Supplied certificate layers are recomputed, not trusted through self-hashes.
    A query away from the declared initial state concerns the remaining horizon.
    """
    _binding()
    require(isinstance(solution, dict) and solution.get("schema") == "en05-causal-thermal-analysis/" + VERSION,
            "a versioned minimum-cap analysis is required")
    context = solution["context"]
    require(isinstance(context, dict) and set(context) == {"card", "forcing"}, "analysis context differs")
    card, forcing = context["card"], context["forcing"]
    mode, epsilon_c = solution["mode"], solution["epsilon_c"]
    p, rows, _, identity = _request(card, forcing, mode, epsilon_c)
    require(solution["source_sha256"] == SOURCE_SHA256 and solution["source_identity"] == identity and
            solution["input_sha256"] == _pins(card, forcing, mode, epsilon_c) and solution["case_id"] == forcing["case_id"],
            "analysis source/input identity differs")
    require(type(index) is int and 0 <= index < len(rows), "current interval index required")
    t = numeric(T)
    require(p["temperature_min_c"] <= t <= p["temperature_max_c"], "state outside declared comfort domain")
    active = committed(mode, index)
    reply = {"schema": "en05-causal-thermal-heat-window/" + VERSION, "case_id": forcing["case_id"],
        "mode": mode, "epsilon_c": epsilon_c, "index": index, "temperature_c": T,
        "committed": active, "query_scope": "source_initial_state_and_remaining_horizon" if index == 0 and t == 20 else "remaining_horizon_conditional",
        "policy_scope": "universal_remaining_horizon_state_admission_before_current_forcing",
        "refusal_scope": None, "realization_specific_feasibility_not_evaluated": False,
        "inner_heat_kw": None, "outer_heat_kw": None, "mathematical_policy_exists": None,
        "symbolic_only": False, "finite_commands_emitted": False, "source_identity": identity,
        "source_sha256": SOURCE_SHA256, "input_sha256": solution["input_sha256"]}
    if active and observed_current is not None:
        return dict(reply, status="forbidden_current_observation", reason="heat commitment precedes current forcing revelation")
    if not active and observed_current is None:
        return dict(reply, status="requires_current_observation", reason="observed quarter requires current outdoor temperature and gains")
    selected = _selected_kernel(solution)
    recomputed = kernel(card, forcing, mode, epsilon_c, selected["event_cap_kw"])
    require(canonical(selected) == canonical(recomputed), "supplied kernel differs from independent recomputation")
    inner_state, outer_state = _decode(selected["inner"][index]), _decode(selected["outer"][index])
    inside_i, inside_o = _member(inner_state, t), _member(outer_state, t)
    reply.update(selected_kernel_sha256=digest(selected), event_cap_kw=selected["event_cap_kw"],
                 current_inner_c=_pair(inner_state), current_outer_c=_pair(outer_state),
                 mathematical_policy_exists=True if inside_i else None if inside_o else False)
    if not inside_o:
        return dict(reply, status="certified_refused", refusal_scope="universal_pre_observation_state_domain",
                    realization_specific_feasibility_not_evaluated=not active,
                    reason="state excluded by universal remaining-horizon outer kernel; no assertion about a favorable individual realization")
    olo, ohi, glo, ghi = rows[index]
    if not active:
        require(isinstance(observed_current, dict) and set(observed_current) == {"outdoor_c", "internal_kw"}, "current observation fields differ")
        o, g = numeric(observed_current["outdoor_c"]), numeric(observed_current["internal_kw"])
        require(olo <= o <= ohi and glo <= g <= ghi, "current observation outside registered rectangle")
        olo = ohi = o
        glo = ghi = g
    exponent, _ = _numerics()
    cap = numeric(selected["event_cap_kw"]) if 72 <= index < 80 else CAP_FULL
    maximum = _maximum(p, olo, cap)
    require(maximum is not None, "selected cap cannot supply controls")
    next_i, next_o = _decode(selected["inner"][index + 1]), _decode(selected["outer"][index + 1])
    def window(target, inward):
        if target is None:
            return None
        low = _heat_extrema(t, target[0], olo, glo, exponent, p["H_kw_K"])
        high = _heat_extrema(t, target[1], ohi, ghi, exponent, p["H_kw_K"])
        lower = max(Fraction(0), rounded(low[1] if inward else low[0], ROUND_CEILING if inward else ROUND_FLOOR))
        upper = min(rounded(maximum, ROUND_FLOOR if inward else ROUND_CEILING),
                    rounded(high[0] if inward else high[1], ROUND_FLOOR if inward else ROUND_CEILING))
        return None if lower > upper else (lower, upper)
    qi, qo = window(next_i, True), window(next_o, False)
    reply.update(inner_heat_kw=_pair(qi), outer_heat_kw=_pair(qo), next_inner_c=_pair(next_i), next_outer_c=_pair(next_o),
        quantifier="exists_one_current_heat_for_all_current_forcing" if active else "current_heat_may_depend_on_revealed_forcing",
        formula={"q_lower": "max(0,H*(L+(L-T)/(exp(H*dt/C)-1)-outdoor_low)-gain_low)",
                 "q_upper": "min(Qmax(cold,cap),H*(U+(U-T)/(exp(H*dt/C)-1)-outdoor_high)-gain_high)",
                 "observation_note": "low=high=current observation on observed quarters; full rectangle on committed quarters"},
        electrical_mapping="p(q,o)=.02 if q=0; otherwise .22+min(q,16)/COP(o)+max(q-16,0); no interval of generic electrical setpoints admitted")
    if not inside_i or qi is None:
        return dict(reply, status="numerically_unresolved", symbolic_only=inside_i,
                    reason="real-valued remaining-horizon policy is certified but finite inward heat window is empty" if inside_i
                    else "state is only in the outward numerical kernel")
    return dict(reply, status="admitted_window")
