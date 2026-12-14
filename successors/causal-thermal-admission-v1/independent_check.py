"""Independent information-order / terminal-band certificate reconstruction.

No producer or primary-solver imports.  The primary bounds Decimal.exp; this
checker bounds a positive rational Taylor series with 60 terms and a geometric
tail, then independently propagates exact rational endpoints with directed
130-digit rounding.  Self-tests use authored algebra only, never the matrix.
"""

import argparse
from collections import Counter
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys


PRECISION = 130
DOWN = Context(prec=PRECISION, rounding=ROUND_FLOOR)
UP = Context(prec=PRECISION, rounding=ROUND_CEILING)
MAX_BYTES = 50*1024*1024
HERE = Path(__file__).resolve().parent
LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
MODES = ("observe_current", "commit_event_heat", "commit_all_heat")
EPSILONS = ("0", "0.0199", "0.02", "0.05")


def rational(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, str):
        number = Decimal(value)
    elif type(value) is int:
        return Fraction(value)
    else:
        raise ValueError("exact decimal-string input required")
    if not number.is_finite():
        raise ValueError("nonfinite numerical token")
    return Fraction(number)


def rounded(value, upward=False):
    value = rational(value)
    context = UP if upward else DOWN
    return Fraction(context.divide(Decimal(value.numerator), Decimal(value.denominator)))


def text(value):
    value = rational(value)
    return str(UP.divide(Decimal(value.numerator), Decimal(value.denominator)))


def positive_exp_bounds(x=Fraction(1, 100)):
    x = rational(x)
    if not 0 <= x < 1:
        raise ValueError("unsupported independent Taylor argument")
    term = total = Fraction(1)
    for n in range(1, 60):
        term = term*x/n
        total += term
    first_missing = term*x/60
    upper = total+first_missing/(1-x/61)
    return rounded(total), rounded(upper, True)


def beta_bounds(exp, conductance=Fraction(1, 5)):
    h = rational(conductance)
    return (1-1/exp[0])/h, (1-1/exp[1])/h


def is_commit(mode, index):
    if mode not in MODES:
        raise ValueError("unknown information order")
    return mode == "commit_all_heat" or mode == "commit_event_heat" and 72 <= index < 80


def cop_at(outdoor, card):
    o = rational(outdoor)
    xs = list(map(rational, card["cop_source_c"]))
    cs = list(map(rational, card["cop_at_supply"]))
    if (len(xs) != len(cs) or len(xs) < 2 or any(a >= b for a, b in zip(xs, xs[1:]))
            or any(a > b for a, b in zip(cs, cs[1:])) or min(cs) <= 1
            or not xs[0] <= o <= xs[-1]):
        raise ValueError("unsupported monotone COP domain")
    i = next(i for i in range(len(xs)-1) if o <= xs[i+1])
    return cs[i]+(cs[i+1]-cs[i])*(o-xs[i])/(xs[i+1]-xs[i])


def heat_limit(cap, cop):
    p, c = rational(cap), rational(cop)
    if p < Fraction(1, 50):
        return None
    if p <= Fraction(11, 50):
        return Fraction(0)
    e = p-Fraction(11, 50)
    return min(Fraction(16), c*e)+min(Fraction(6), max(Fraction(0), e-16/c))


def predecessor(successor, cold_equilibrium, warm_equilibrium, force_width,
                exp, h, commit, inner, comfort=(Fraction(39, 2), Fraction(41, 2)), rounder=rounded):
    if successor is None or cold_equilibrium is None:
        return None
    l, u = successor
    if commit:
        beta_lo, beta_hi = beta_bounds(exp, h)
        unavoidable = (beta_hi if inner else beta_lo)*force_width
        if u-l < unavoidable:
            return None
    lo_values = [cold_equilibrium+e*(l-cold_equilibrium) for e in exp]
    hi_values = [warm_equilibrium+e*(u-warm_equilibrium) for e in exp]
    lo = max(comfort[0], rounder(max(lo_values) if inner else min(lo_values), inner))
    hi = min(comfort[1], rounder(min(hi_values) if inner else max(hi_values), not inner))
    return None if lo > hi else (lo, hi)


EXPECTED_CARD = {
    "C_kwh_K": "5", "H_kw_K": "0.2", "dt_h": "0.25",
    "temperature_min_c": "19.5", "temperature_max_c": "20.5",
    "initial_temperature_c": "20", "checkpoint_temperature_c": "20",
    "hp_max_kw": "16", "backup_max_kw": "6", "control_kw": "0.02",
    "active_aux_kw": "0.20", "flow_max_kg_s": "2", "supply_c": "35",
    "return_c": "30", "water_cp_kj_kg_K": "4.18", "store_capacity_kwh": "0",
    "cop_source_c": ["-10", "10", "30", "65"],
    "cop_at_supply": ["2.4", "3.4", "4.2", "4.5"],
}


def input_domain(card, forcing, main=False):
    if set(card) != set(EXPECTED_CARD) | {"checkpoint_indices"} or any(card[k] != v for k, v in EXPECTED_CARD.items()):
        raise ValueError("unsupported fixed physical card")
    checkpoints = card["checkpoint_indices"]
    rows = forcing["rows"]
    if (not rows or not checkpoints or checkpoints != sorted(set(checkpoints))
            or any(type(i) is not int for i in checkpoints)
            or checkpoints[0] <= 0 or checkpoints[-1] != len(rows)):
        raise ValueError("unsupported complete horizon/checkpoint contract")
    if main and (len(rows) != 192 or checkpoints != [176, 192]):
        raise ValueError("registered horizon changed")
    for i, row in enumerate(rows):
        if set(row) != {"index", "outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"} or type(row["index"]) is not int or row["index"] != i:
            raise ValueError("forcing order or fields changed")
        o, g, ow, gw = (rational(row[k]) for k in ("outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"))
        if min(ow, gw, g-gw) < 0:
            raise ValueError("unsupported gain/uncertainty domain")
        cop_at(o-ow, card)
        cop_at(o+ow, card)


def reconstruct_kernel(card, forcing, mode, epsilon, event_cap, metadata_exponent=None):
    input_domain(card, forcing)
    epsilon, event_cap = rational(epsilon), rational(event_cap)
    if not 0 <= epsilon <= Fraction(1, 2) or not 0 <= event_cap <= 13:
        raise ValueError("unsupported terminal band or cap")
    exp = (positive_exp_bounds(rational(card["H_kw_K"])*rational(card["dt_h"])/rational(card["C_kwh_K"]))
           if metadata_exponent is None else metadata_exponent)
    if metadata_exponent is None:
        rounder = rounded
    else:
        # This second path audits the declared precision-100 diagnostics, not
        # the physical enclosure proof.  The latter always uses Taylor130 above.
        contexts = (Context(prec=100, rounding=ROUND_FLOOR), Context(prec=100, rounding=ROUND_CEILING))
        def rounder(value, upward=False):
            value = rational(value)
            return Fraction(contexts[bool(upward)].divide(Decimal(value.numerator), Decimal(value.denominator)))
    h = rational(card["H_kw_K"])
    n = len(forcing["rows"])
    output = {kind: [None]*(n+1) for kind in ("inner", "outer")}
    witnesses = [None]*n if metadata_exponent is not None else None
    target = 20-epsilon, 20+epsilon
    for layers in output.values():
        layers[n] = target
    for i in range(n-1, -1, -1):
        row = forcing["rows"][i]
        o, g, ow, gw = (rational(row[k]) for k in ("outdoor_c", "internal_kw", "outdoor_halfwidth_K", "internal_halfwidth_kw"))
        cap = event_cap if 72 <= i < 80 else Fraction(13)
        maximum = heat_limit(cap, cop_at(o-ow, card))
        warm = o+ow+(g+gw)/h
        force_width = h*(2*ow)+2*gw
        active = is_commit(mode, i)
        if witnesses is not None:
            beta_lo, beta_hi = beta_bounds(exp, h)
            witness = {"index": i, "committed": active, "disturbance_width_kw": force_width,
                       "required_spread_c": [rounder(beta_lo*force_width), rounder(beta_hi*force_width, True)]}
        for kind, layers in output.items():
            if witnesses is not None:
                nxt = layers[i+1]
                width = None if nxt is None else nxt[1]-nxt[0]
                required = (beta_hi if kind == "inner" else beta_lo)*force_width
                gate = ("not_required" if not active else "no_next" if nxt is None else
                        "pass" if width >= required else "fail")
                witness[kind+"_next_width_c"] = width
                witness[kind+"_width_gate"] = gate
            bound_heat = maximum if maximum is None or metadata_exponent is None else rounder(maximum, kind == "outer")
            cold = None if bound_heat is None else o-ow+(g-gw+bound_heat)/h
            current = predecessor(layers[i+1], cold, warm, force_width, exp, h,
                                  active, kind == "inner", rounder=rounder)
            if current is not None and i in card["checkpoint_indices"]:
                current = max(current[0], target[0]), min(current[1], target[1])
                if current[0] > current[1]:
                    current = None
            layers[i] = current
        if witnesses is not None:
            witnesses[i] = witness
    output["exp_bounds"] = exp
    if witnesses is not None:
        output["width_witnesses"] = witnesses
    return output


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def interval(raw):
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError("malformed temperature interval")
    pair = tuple(map(rational, raw))
    if pair[0] > pair[1]:
        raise ValueError("inverted temperature interval")
    return pair


def subset(a, b):
    return a is None or b is not None and b[0] <= a[0] <= a[1] <= b[1]


def contains(bounds, point=Fraction(20)):
    return bounds is not None and bounds[0] <= point <= bounds[1]


class Audit:
    def __init__(self):
        self.comparisons = 0
        self.cache = {}
        self.metadata_cache = {}

    def require(self, condition, label):
        self.comparisons += 1
        if not condition:
            raise AssertionError(label)

    def kernel(self, card, forcing, mode, epsilon, cap):
        key = digest(card), digest(forcing), mode, rational(epsilon), rational(cap)
        if key not in self.cache:
            self.cache[key] = reconstruct_kernel(card, forcing, mode, epsilon, cap)
        return self.cache[key]

    def metadata(self, card, forcing, mode, epsilon, cap, exp):
        key = digest(card), digest(forcing), mode, rational(epsilon), rational(cap), exp
        if key not in self.metadata_cache:
            snapshot = reconstruct_kernel(card, forcing, mode, epsilon, cap, metadata_exponent=exp)
            self.metadata_cache[key] = compact_snapshot(snapshot)
        return self.metadata_cache[key]


def normalized(value):
    if type(value) is bool:
        # Python equates True with1. Preserve the JSON Boolean type while
        # normalizing numerical endpoint strings to exact rationals.
        return ("json_boolean", value)
    if isinstance(value, dict):
        return {key: normalized(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalized(item) for item in value]
    if isinstance(value, str):
        try:
            return rational(value)
        except (ArithmeticError, ValueError):
            return value
    return value


def compact_snapshot(snapshot):
    witnesses = snapshot["width_witnesses"]
    result = {"initial": {"inner": snapshot["inner"][0], "outer": snapshot["outer"][0],
                           "inside_inner": contains(snapshot["inner"][0]), "inside_outer": contains(snapshot["outer"][0])},
              "empty_witness": {}, "width_gate_counts": {}}
    result["status"] = query_status(result["initial"])
    for kind in ("inner", "outer"):
        absent = [i for i, layer in enumerate(snapshot[kind]) if layer is None]
        result["empty_witness"][kind+"_first_empty_index"] = max(absent) if absent else None
        result["width_gate_counts"][kind] = dict(Counter(w[kind+"_width_gate"] for w in witnesses))
        failed = [w for w in witnesses if w[kind+"_width_gate"] == "fail"]
        result["first_width_block_"+kind] = max(failed, key=lambda w: w["index"]) if failed else None
    return normalized(result)


def compact_primary(kernel):
    result = {key: kernel[key] for key in ("event_cap_kw", "status", "initial", "empty_witness", "width_gate_counts")}
    for kind in ("inner", "outer"):
        failed = [w for w in kernel["width_witnesses"] if w[kind+"_width_gate"] == "fail"]
        result["first_width_block_"+kind] = max(failed, key=lambda w: w["index"]) if failed else None
    return normalized(result)


def query_status(initial):
    return ("certified_feasible" if initial["inside_inner"] else
            "certified_infeasible" if not initial["inside_outer"] else "numerically_unresolved")


def check_initial(initial, own, audit):
    for kind in ("inner", "outer"):
        actual = interval(initial[kind])
        audit.require(subset(actual, own[kind][0]) if kind == "inner" else subset(own[kind][0], actual),
                      f"independent {kind} initial containment")
        audit.require(initial["inside_"+kind] is contains(actual), f"exact {kind} initial membership")


def check_kernel(card, forcing, mode, epsilon, primary, audit, source_sha256):
    own = audit.kernel(card, forcing, mode, epsilon, primary["event_cap_kw"])
    audit.require(primary["case_id"] == forcing["case_id"] and primary["mode"] == mode
                  and primary["epsilon_c"] == epsilon, "kernel request identity")
    audit.require(primary["source_sha256"] == source_sha256, "kernel source binding")
    audit.require(primary["schema"] == "en05-causal-thermal-kernel/1.0.0"
                  and primary["control_authority"] == "none" and primary["finite_commands_emitted"] is False,
                  "kernel qualification and schema")
    expected = {"card": digest(card), "forcing": digest(forcing),
                "request": digest({"mode": mode, "epsilon_c": epsilon})}
    audit.require(primary["input_sha256"] == expected, "kernel exact semantic inputs")
    primary_exp = interval(primary["exp_multiplier_interval"])
    audit.require(primary["exp_definition"] == "exp(+H*dt/C)" and primary_exp is not None
                  and primary_exp[0] <= own["exp_bounds"][0] <= own["exp_bounds"][1] <= primary_exp[1],
                  "independent Taylor enclosure inside primary exponential enclosure")
    band = Fraction(20)-rational(epsilon), Fraction(20)+rational(epsilon)
    audit.require(interval(primary["checkpoint_band_c"]) == band, "explicit changed checkpoint service")
    for kind in ("inner", "outer"):
        actual_layers = primary[kind]
        audit.require(len(actual_layers) == len(forcing["rows"])+1, f"complete {kind} layers")
        for k, (raw, reference) in enumerate(zip(actual_layers, own[kind])):
            actual = interval(raw)
            audit.require(subset(actual, reference) if kind == "inner" else subset(reference, actual),
                          f"{kind} layer {k} independent containment")
            if actual is not None:
                audit.require(Fraction("19.5") <= actual[0] <= actual[1] <= Fraction("20.5"), "continuous comfort state bounds")
                if k in card["checkpoint_indices"]:
                    audit.require(subset(actual, band), f"checkpoint service at {k}")
        absent = [k for k, raw in enumerate(actual_layers) if raw is None]
        audit.require(primary["empty_witness"][kind+"_first_empty_index"] == (max(absent) if absent else None), "empty witness order")
        audit.require(primary["initial"][kind] == actual_layers[0], "initial layer mirror")
    for k, (i, o) in enumerate(zip(primary["inner"], primary["outer"])):
        audit.require(subset(interval(i), interval(o)), f"nested primary layers {k}")
    check_initial(primary["initial"], own, audit)
    audit.require(primary["status"] == query_status(primary["initial"]), "strict mathematical classification")

    witnesses = primary["width_witnesses"]
    audit.require(len(witnesses) == len(forcing["rows"]), "all width-gate witnesses")
    observed = {kind: Counter() for kind in ("inner", "outer")}
    failures = {kind: [] for kind in observed}
    h = rational(card["H_kw_K"])
    independent_beta = beta_bounds(own["exp_bounds"], h)
    declared_beta = beta_bounds(primary_exp, h)
    encoded_beta = interval(primary["beta_interval_K_per_kw"])
    audit.require(encoded_beta is not None and encoded_beta[0] <= independent_beta[0]
                  <= independent_beta[1] <= encoded_beta[1], "thermal gain enclosure and units")
    for k, (witness, row) in enumerate(zip(witnesses, forcing["rows"])):
        committed = is_commit(mode, k)
        force_width = 2*h*rational(row["outdoor_halfwidth_K"])+2*rational(row["internal_halfwidth_kw"])
        audit.require(type(witness["index"]) is int and witness["index"] == k
                      and witness["committed"] is committed, "hybrid mask / witness order")
        audit.require(rational(witness["disturbance_width_kw"]) == force_width, "forcing spread has thermal-power units")
        required = interval(witness["required_spread_c"])
        audit.require(required is not None and required[0] <= independent_beta[0]*force_width
                      and independent_beta[1]*force_width <= required[1], "independent unavoidable temperature spread")
        for kind in observed:
            nxt = interval(primary[kind][k+1])
            width = None if nxt is None else nxt[1]-nxt[0]
            encoded = witness[kind+"_next_width_c"]
            audit.require((encoded is None) == (width is None) and
                          (encoded is None or rational(encoded) == width), "successor width mirror")
            expected_gate = ("not_required" if not committed else "no_next" if nxt is None else
                             "pass" if width >= declared_beta[1 if kind == "inner" else 0]*force_width else "fail")
            actual_gate = witness[kind+"_width_gate"]
            audit.require(actual_gate == expected_gate, "directed width-gate semantics")
            if actual_gate == "pass" and kind == "inner":
                audit.require(width >= independent_beta[1]*force_width, "common-heat inner proof")
            if actual_gate == "fail" and kind == "outer":
                audit.require(width < independent_beta[0]*force_width, "common-heat outer impossibility proof")
            observed[kind][actual_gate] += 1
            if actual_gate == "fail":
                failures[kind].append(witness)
    for kind in observed:
        audit.require(primary["width_gate_counts"][kind] == dict(observed[kind]), "complete width-gate counts")
    return {"status": primary["status"], "layers": len(primary["inner"]),
            "width_gate_counts": primary["width_gate_counts"]}


def check_query(card, forcing, mode, epsilon, query, audit, primary_exp):
    own = audit.kernel(card, forcing, mode, epsilon, query["event_cap_kw"])
    check_initial(query["initial"], own, audit)
    audit.require(query["status"] == query_status(query["initial"]), "compact query classification")
    snapshot = audit.metadata(card, forcing, mode, epsilon, query["event_cap_kw"], primary_exp)
    audit.require(normalized({key: value for key, value in query.items() if key != "event_cap_kw"}) == snapshot,
                  "complete declared-precision query diagnostics")
    n = len(forcing["rows"])
    beta = beta_bounds(primary_exp, rational(card["H_kw_K"]))
    for kind in ("inner", "outer"):
        initial = interval(query["initial"][kind])
        empty_index = query["empty_witness"][kind+"_first_empty_index"]
        audit.require((empty_index is None) == (initial is not None), "compact empty witness presence")
        if empty_index is not None:
            audit.require(type(empty_index) is int and 0 <= empty_index < n, "compact empty witness horizon")
        counts = query["width_gate_counts"][kind]
        audit.require(set(counts) <= {"not_required", "pass", "fail", "no_next"}
                      and all(type(value) is int and value >= 0 for value in counts.values())
                      and sum(counts.values()) == n, "all compact width gates retained")
        audit.require(counts.get("not_required", 0) == sum(not is_commit(mode, k) for k in range(n)), "compact hybrid mask")
        obstruction = query["first_width_block_"+kind]
        audit.require((obstruction is None) == (counts.get("fail", 0) == 0), "compact obstruction denominator")
        if obstruction is not None:
            k = obstruction["index"]
            audit.require(type(k) is int and 0 <= k < n and is_commit(mode, k), "compact commitment obstruction index")
            audit.require(type(obstruction["committed"]) is bool and obstruction["committed"] is True,
                          "compact committed flag has exact Boolean type")
            row = forcing["rows"][k]
            width = 2*rational(card["H_kw_K"])*rational(row["outdoor_halfwidth_K"])+2*rational(row["internal_halfwidth_kw"])
            audit.require(obstruction[kind+"_width_gate"] == "fail"
                          and rational(obstruction["disturbance_width_kw"]) == width,
                          "compact thermal spread obstruction")
            successor_width = rational(obstruction[kind+"_next_width_c"])
            audit.require(successor_width < beta[1 if kind == "inner" else 0]*width,
                          "compact directed obstruction inequality")


def check_analysis(card, forcing, mode, epsilon, analysis, audit, source_sha256, expected_identity=None):
    audit.require(analysis["schema"] == "en05-causal-thermal-analysis/1.0.0"
                  and analysis["case_id"] == forcing["case_id"] and analysis["mode"] == mode
                  and analysis["epsilon_c"] == epsilon, "analysis request identity")
    audit.require(analysis["source_sha256"] == source_sha256, "analysis implementation binding")
    audit.require(analysis["input_sha256"] == {"card": digest(card), "forcing": digest(forcing),
                  "request": digest({"mode": mode, "epsilon_c": epsilon})}, "exact analysis input binding")
    audit.require(analysis["context"] == {"card": card, "forcing": forcing}, "portable full scientific context")
    if expected_identity is not None:
        audit.require(analysis["source_identity"] == expected_identity, "registered physical/control source identity")
    audit.require(rational(analysis["cap_tolerance_kw"]) == Fraction(1, 10000), "registered cap bracket width")
    reports = {}
    for key in ("baseline_kernel", "lower_kernel", "capped_kernel"):
        kernel = analysis[key]
        if kernel is not None:
            audit.require(kernel["source_identity"] == analysis["source_identity"], "kernel physical/control identity")
            reports[key] = check_kernel(card, forcing, mode, epsilon, kernel, audit, source_sha256)
    audit.require("baseline_kernel" in reports and rational(analysis["baseline_kernel"]["event_cap_kw"]) == 13, "saturated baseline certificate")
    tests = analysis["cap_tests"]
    audit.require(isinstance(tests, list) and 1 <= len(tests) <= 66, "complete bounded cap-query ledger")
    exp = interval(analysis["baseline_kernel"]["exp_multiplier_interval"])
    for query in tests:
        check_query(card, forcing, mode, epsilon, query, audit, exp)
    by_cap = {rational(query["event_cap_kw"]): query for query in tests}
    for role in ("baseline_kernel", "lower_kernel", "capped_kernel"):
        full = analysis[role]
        if full is not None:
            audit.require(normalized(by_cap[rational(full["event_cap_kw"])]) == compact_primary(full),
                          "compact query mirrors retained full kernel")
    audit.require(rational(tests[0]["event_cap_kw"]) == 13
                  and tests[0]["initial"] == analysis["baseline_kernel"]["initial"], "first full-cap query")
    if tests[0]["status"] != "certified_feasible":
        expected = "full_cap_infeasible" if tests[0]["status"] == "certified_infeasible" else "numerically_unresolved"
        audit.require(analysis["status"] == expected and len(tests) == 1, "full-cap negative/unresolved stopping")
        audit.require(analysis["cap_lower_kw"] is None and analysis["cap_upper_kw"] is None
                      and analysis["lower_kernel"] is None and analysis["capped_kernel"] is None,
                      "no fabricated cap bracket")
        return {"status": expected, "query_count": len(tests), "kernels": reports}
    audit.require(len(tests) >= 2 and rational(tests[1]["event_cap_kw"]) == Fraction(".02"), "standby query")
    lower, upper = Fraction(".02"), Fraction(13)
    lower_query, upper_query = tests[1], tests[0]
    if tests[1]["status"] == "certified_feasible":
        audit.require(analysis["status"] == "standby_feasible" and len(tests) == 2
                      and rational(analysis["cap_lower_kw"]) == rational(analysis["cap_upper_kw"]) == lower,
                      "standby floor conclusion")
        audit.require(analysis["lower_kernel"] is None, "no false lower infeasibility at standby")
        upper_query = tests[1]
    else:
        unresolved = tests[1]["status"] == "numerically_unresolved"
        for i, query in enumerate(tests[2:], 2):
            audit.require(not unresolved, "no adaptive query after numerical stopping")
            midpoint = (lower+upper)/2
            audit.require(rational(query["event_cap_kw"]) == midpoint, "exact bisection midpoint")
            if query["status"] == "certified_feasible":
                upper, upper_query = midpoint, query
            elif query["status"] == "certified_infeasible":
                lower, lower_query = midpoint, query
            else:
                unresolved = True
                audit.require(i == len(tests)-1, "retain last unresolved query")
        expected = ("numerically_unresolved" if unresolved else
                    "certified_bracket" if upper-lower <= Fraction(1, 10000) else "search_budget_exhausted")
        audit.require(analysis["status"] == expected and rational(analysis["cap_lower_kw"]) == lower
                      and rational(analysis["cap_upper_kw"]) == upper, "cap bracket and stopping interpretation")
        if expected == "search_budget_exhausted":
            audit.require(len(tests) == 66, "actual query budget exhausted")
        if expected == "certified_bracket":
            audit.require(analysis["lower_kernel"] is not None and lower_query["status"] == "certified_infeasible"
                          and upper_query["status"] == "certified_feasible", "opposite exact cap certificates")
        if analysis["lower_kernel"] is not None:
            audit.require(rational(analysis["lower_kernel"]["event_cap_kw"]) == lower
                          and analysis["lower_kernel"]["initial"] == lower_query["initial"], "retained final lower kernel")
    audit.require(analysis["capped_kernel"] is not None
                  and rational(analysis["capped_kernel"]["event_cap_kw"]) == rational(upper_query["event_cap_kw"])
                  and analysis["capped_kernel"]["initial"] == upper_query["initial"], "retained final feasible kernel")
    return {"status": analysis["status"], "query_count": len(tests), "kernels": reports}


def strict_json(raw):
    def pairs(items):
        answer = {}
        for key, value in items:
            if key in answer:
                raise ValueError("duplicate JSON key: "+key)
            answer[key] = value
        return answer
    def constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def checked_bytes(path, expected):
    if not isinstance(expected, str) or len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("externally trusted raw SHA256 required")
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("raw input exceeds bounded byte budget")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("reviewed raw input bytes changed: "+str(path))
    return raw


def decode(raw):
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
            decoded = stream.read(MAX_BYTES+1)
        if len(decoded) > MAX_BYTES:
            raise ValueError("decoded study exceeds bounded byte budget")
        raw = decoded
    return strict_json(raw)


def confined(root, name):
    root = Path(root).resolve()
    relative = Path(name)
    if relative.is_absolute() or any(p in (".", "..") for p in relative.parts):
        raise ValueError("nonlocal source path")
    path = root
    for part in relative.parts:
        path = path/part
        if path.is_symlink():
            raise ValueError("symlink source refused")
    if not path.resolve().is_relative_to(root):
        raise ValueError("source path escapes explicit root")
    return path


MANDATORY = {"admission.py", "tests/test_admission.py", "study.py", "independent_check.py",
             "source-contract.json", "matrix.json", "protocol.json", "reference.md", "README.md"}
PARENT_IDS = tuple("heating-"+regime+"-"+uncertainty for regime in ("mild", "cold", "warm")
                   for uncertainty in ("nominal", "box"))
IDENTITY = {"physical_asset_id": "t2-heating-plant-001", "control_owner": "EN-04-thermal-exchange",
            "control_variable": "heat-pump-and-thermal-store", "control_authority": "none"}


def load_inputs(stage, source_root, freeze, audit):
    files = freeze["files"]
    audit.require(set(files) == MANDATORY, "complete nine-file local freeze")
    raw = {name: checked_bytes(confined(stage, name), expected) for name, expected in files.items()}
    audit.require(files["independent_check.py"] == LOADED_SHA256, "loaded independent source matches freeze")
    contract, matrix, protocol = (strict_json(raw[name]) for name in ("source-contract.json", "matrix.json", "protocol.json"))
    audit.require(contract["schema"] == "en05-causal-thermal-source-contract/1.0.0"
                  and all(contract[k] == v for k, v in IDENTITY.items()), "source physical/control identity")
    audit.require(contract["study_id"] == matrix["study_id"] == protocol["study_id"] == "EN05-causal-thermal-admission-v1", "study identity")
    audit.require(matrix["source_contract_sha256"] == files["source-contract.json"], "matrix/source contract pin")
    pins = contract["parent_files_sha256"]
    audit.require(len(pins) == 13, "complete parent byte closure")
    parent_raw = {name: checked_bytes(confined(source_root, name), expected) for name, expected in pins.items()}
    audit.require(sum(map(len, parent_raw.values())) <= 64*1024*1024, "bounded parent closure")
    parent_freeze = strict_json(parent_raw[contract["freeze_path"]])
    prefix = contract["source_stage"]+"/"
    audit.require(set(parent_raw) == {prefix+name for name in parent_freeze["files"]} |
                  {contract[k] for k in ("freeze_path", "study_path", "independent_path", "identity_source_path")},
                  "parent exact frozen closure")
    audit.require(all(pins[prefix+name] == value for name, value in parent_freeze["files"].items()), "parent freeze/raw source agreement")
    card = strict_json(parent_raw[contract["card_path"]])
    parent_matrix = strict_json(parent_raw[contract["matrix_path"]])
    parent_study = decode(parent_raw[contract["study_path"]])
    parent_check = strict_json(parent_raw[contract["independent_path"]])
    legacy_identity = strict_json(parent_raw[contract["identity_source_path"]])
    audit.require(parent_study["source_freeze_sha256"] == pins[contract["freeze_path"]]
                  and parent_study["source_files_sha256"] == parent_freeze["files"], "parent first result source seal")
    audit.require(parent_check["status"] == "passed" and parent_check["errors"] == []
                  and parent_check["raw_input_sha256"]["study"] == pins[contract["study_path"]], "retained independent parent result")
    audit.require(parent_matrix["card_sha256"] == pins[contract["card_path"]]
                  and digest(card) == contract["parent_card_canonical_sha256"], "parent physical card binding")
    audit.require(all(all(row[k] == v for k, v in IDENTITY.items() if k != "control_authority")
                      for row in legacy_identity["cases"]), "legacy asset/control ancestry")
    parent_cases = parent_matrix["cases"]
    audit.require(tuple(row["case_id"] for row in parent_cases) == PARENT_IDS
                  and tuple(row["case_id"] for row in parent_study["case_analyses"]) == PARENT_IDS,
                  "six complete ordered parent cases")
    forcing = {row["case_id"]: row["forcing"] for row in parent_cases}
    for key, value in forcing.items():
        input_domain(card, value, True)
        audit.require(digest(value) == contract["parent_forcing_sha256"][key], "registered parent forcing unchanged")
    audit.require(protocol["scheduled_case_attempts"] == 72 and protocol["steps"] == 192
                  and protocol["modes"] == list(MODES) and protocol["epsilon_c_values"] == list(EPSILONS),
                  "prospective complete study domain")
    expected = [(p, m, e) for p in PARENT_IDS for m in MODES for e in EPSILONS]
    audit.require(len(matrix["cases"]) == 72, "all72 registered alternatives")
    for row, (parent, mode, epsilon) in zip(matrix["cases"], expected):
        audit.require((row["parent_case_id"], row["mode"], row["epsilon_c"]) == (parent, mode, epsilon)
                      and row["case_id"] == parent+":"+mode+":eps"+epsilon,
                      "complete ordered72case identities")
        audit.require(all(row[k] == IDENTITY[k] for k in ("physical_asset_id", "control_variable")), "one asset/control alternatives")
    return files, contract, matrix, card, forcing, {r["case_id"]: r for r in parent_study["case_analyses"]}


def parent_kernel_parity(new, parent, audit):
    reports = {}
    for name in ("baseline_kernel", "lower_kernel", "capped_kernel"):
        x, y = new[name], parent[name]
        audit.require((x is None) == (y is None), "parent/new matching kernel roles")
        if x is None:
            continue
        audit.require(rational(x["event_cap_kw"]) == rational(y["event_cap_kw"]), "same cap for parent/new enclosure parity")
        audit.require(len(x["inner"]) == len(y["inner"]) == len(x["outer"]) == len(y["outer"]) == 193, "full parent/new kernel denominator")
        for k in range(193):
            audit.require(subset(interval(y["inner"][k]), interval(x["inner"][k])), "parent80 inner inside new100 inner")
            audit.require(subset(interval(x["outer"][k]), interval(y["outer"][k])), "new100 outer inside parent80 outer")
        reports[name] = {"status": "nested", "layers": 193}
    return reports


def same_math(a, b, audit):
    audit.require(a["status"] == b["status"], "nominal information-order classification equality")
    for key in ("cap_lower_kw", "cap_upper_kw"):
        audit.require((a[key] is None) == (b[key] is None) and
                      (a[key] is None or rational(a[key]) == rational(b[key])), "nominal cap equality")
    for key in ("baseline_kernel", "lower_kernel", "capped_kernel"):
        x, y = a[key], b[key]
        audit.require((x is None) == (y is None), "nominal kernel role equality")
        if x is not None:
            audit.require(x["inner"] == y["inner"] and x["outer"] == y["outer"], "zero-forcing-width mode kernel equality")
    audit.require([(q["event_cap_kw"], q["status"], q["initial"]) for q in a["cap_tests"]]
                  == [(q["event_cap_kw"], q["status"], q["initial"]) for q in b["cap_tests"]], "nominal query-math equality")


def error_record(exc):
    return {"class": type(exc).__name__, "reason": str(exc)}


def fallback_report(matrix, freeze_sha, study_sha, exc):
    return {"schema": "en05-causal-thermal-independent/1.0.0", "status": "retained_verification_errors",
            "arithmetic_reconstruction_pass": False, "raw_input_sha256": {"freeze": freeze_sha, "study": study_sha},
            "scheduled_cases": 72, "retained_case_reports": 72,
            "case_reports": [{"case_id": row["case_id"], "status": "not_verified_after_global_failure"}
                             for row in matrix["cases"]], "errors": [dict(stage="global", **error_record(exc))]}


def verification(card, forcing, parents, contract, matrix, study, files, freeze_sha, study_sha, audit):
    audit.require(study["schema"] == "en05-causal-thermal-study/1.0.0" and study["study_id"] == "EN05-causal-thermal-admission-v1", "captured study identity")
    audit.require(study["source_freeze_sha256"] == freeze_sha and study["source_files_sha256"] == files, "captured local source seal")
    audit.require(study["input_raw_sha256"] == {k: files[k] for k in ("source-contract.json", "matrix.json", "protocol.json")}
                  and study["parent_files_sha256"] == contract["parent_files_sha256"], "all raw data/source bindings")
    audit.require(all(study[k] == v for k, v in IDENTITY.items())
                  and study["admission_owner"] == contract["admission_owner"], "one physical control identity")
    audit.require(study["evidence_class"] == "authored_software_sensitivity" and study["empirical_validation"] is False
                  and study["independent_measured_units"] == 0 and study["finite_execution_claim"] is False
                  and study["energy_comparison_claim"] is False, "no physical/finite-delivery/energy claim")
    rows = study["case_analyses"]
    audit.require(study["scheduled_case_attempts"] == study["attempted_cases"] == study["core_minimum_cap_calls"] == len(rows) == 72,
                  "complete72case denominator")
    audit.require([r["case_id"] for r in rows] == [r["case_id"] for r in matrix["cases"]], "complete ordered case identities")
    audit.require(study["case_status_counts"] == dict(Counter(r["status"] for r in rows)), "all outcome counts")
    expected_identity = dict(IDENTITY, source_study_id=contract["source_study_id"],
        contract_sha256=files["source-contract.json"], parent_card_canonical_sha256=contract["parent_card_canonical_sha256"],
        input_origin="registered_parent_case")
    errors, reports, lookup = [], [], {}
    for meta, row in zip(matrix["cases"], rows):
        case_id = meta["case_id"]
        try:
            audit.require(all(row[k] == v for k, v in meta.items()), "alternative metadata retained")
            f = forcing[meta["parent_case_id"]]
            audit.require(row["forcing_sha256"] == digest(f), "case forcing semantic pin")
            if row["status"] == "error":
                audit.require(isinstance(row["error"]["class"], str) and bool(row["error"]["class"])
                              and isinstance(row["error"]["reason"], str), "typed retained primary error")
                report = {"status": "retained_primary_error", "error": row["error"]}
            else:
                result = row["result"]
                lookup[(meta["parent_case_id"], meta["mode"], meta["epsilon_c"])] = result
                audit.require(row["status"] == result["status"], "case classification mirror")
                report = check_analysis(card, f, meta["mode"], meta["epsilon_c"], result, audit,
                                        files["admission.py"], expected_identity)
            reports.append(dict(case_id=case_id, **report))
        except Exception as exc:
            failure = dict(case_id=case_id, stage="case_analysis", **error_record(exc))
            errors.append(failure)
            reports.append({"case_id": case_id, "status": "verification_error", "error": failure})

    parity = study["parent_parity"]
    audit.require(parity["scheduled"] == len(parity["rows"]) == 6
                  and parity["status_counts"] == dict(Counter(r["status"] for r in parity["rows"])), "all6 retained parent parity slots")
    parity_reports = []
    for parent_id, row in zip(PARENT_IDS, parity["rows"]):
        try:
            audit.require(row["parent_case_id"] == parent_id
                          and row["case_id"] == parent_id+":observe_current:eps0", "parent parity identity")
            current = lookup.get((parent_id, "observe_current", "0"))
            if current is None:
                audit.require(row["status"] == "unavailable", "retained unavailable parity")
                parity_reports.append({"parent_case_id": parent_id, "status": "unavailable"})
                continue
            original = parents[parent_id]["result"]
            audit.require(current["status"] == original["status"] == row["expected_status"] == row["actual_status"]
                          and row["status"] == "matched", "exact parent classification parity")
            for key in ("cap_lower_kw", "cap_upper_kw"):
                a, b = current[key], original[key]
                audit.require((a is None) == (b is None) and (a is None or rational(a) == rational(b)), "exact parent cap value parity")
                audit.require(row["actual_"+key] == a and row["expected_"+key] == b, "parent parity reported values")
            nested = parent_kernel_parity(current, original, audit)
            parity_reports.append({"parent_case_id": parent_id, "status": "matched_and_nested", "kernels": nested})
        except Exception as exc:
            failure = dict(parent_case_id=parent_id, stage="parent_parity", **error_record(exc))
            errors.append(failure)
            parity_reports.append({"parent_case_id": parent_id, "status": "verification_error", "error": failure})

    comparisons = []
    for parent_id in PARENT_IDS:
        for epsilon in EPSILONS:
            descriptor = {"parent_case_id": parent_id, "epsilon_c": epsilon,
                "commitment_index_ranges": {"observe_current": [], "commit_event_heat": [[72, 80]], "commit_all_heat": [[0, 192]]}}
            try:
                arms = {mode: lookup[(parent_id, mode, epsilon)] for mode in MODES}
                descriptor["outcomes"] = {mode: {k: value[k] for k in ("status", "cap_lower_kw", "cap_upper_kw")}
                                          for mode, value in arms.items()}
                if parent_id.endswith("-nominal"):
                    for mode in MODES[1:]:
                        same_math(arms[MODES[0]], arms[mode], audit)
                    descriptor["nominal_mode_math_equality"] = "verified"
                for broad_mode, strict_mode in zip(MODES, MODES[1:]):
                    broad, strict = arms[broad_mode], arms[strict_mode]
                    feasible = strict["status"] in ("standby_feasible", "certified_bracket")
                    if broad["status"] == "full_cap_infeasible":
                        audit.require(not feasible, "stricter commitment cannot restore full-cap infeasibility")
                    if broad["status"] == "certified_bracket" and feasible:
                        audit.require(rational(strict["cap_upper_kw"]) > rational(broad["cap_lower_kw"]), "information-order cap bracket consistency")
                descriptor["status"] = "verified_descriptor"
            except Exception as exc:
                failure = dict(parent_case_id=parent_id, epsilon_c=epsilon, stage="cross_mode", **error_record(exc))
                errors.append(failure)
                descriptor.update(status="verification_error", error=failure)
            comparisons.append(descriptor)

    exp = positive_exp_bounds()
    beta = beta_bounds(exp)
    sharp = beta[0]*Fraction(".8")/2, beta[1]*Fraction(".8")/2
    sharp_text = [str(DOWN.divide(Decimal(sharp[0].numerator), Decimal(sharp[0].denominator))),
                  str(UP.divide(Decimal(sharp[1].numerator), Decimal(sharp[1].denominator)))]
    # This is a local necessary condition, not a claim that larger bands suffice
    # over the full horizon or that physical building uncertainty is calibrated.
    sharp_report = {"required_symmetric_terminal_halfwidth_c": sharp_text,
                    "forcing_width_kw": "0.8", "condition": "2*epsilon >= beta*0.8",
                    "blocked_main_epsilons": [e for e in EPSILONS if rational(e) < sharp[0]],
                    "scope": "commit_all_heat at final uncertain quarter; necessary only, not global sufficiency"}
    unresolved = any(row["status"] in ("error", "numerically_unresolved", "search_budget_exhausted") for row in rows)
    unresolved |= parity["status_counts"].get("matched", 0) != 6
    expected_status = ("retained_errors_or_numerically_unresolved" if unresolved else
                       "complete_with_certified_infeasible_cases" if study["case_status_counts"].get("full_cap_infeasible", 0)
                       else "complete_supported")
    audit.require(study["status"] == expected_status, "overall scientific-negative/unresolved classification")
    return {"schema": "en05-causal-thermal-independent/1.0.0", "study_id": study["study_id"],
            "status": "passed" if not errors and not unresolved else "retained_verification_errors" if errors else "retained_primary_limits",
            "arithmetic_reconstruction_pass": not errors, "all_primary_decisions_resolved": not unresolved,
            "raw_input_sha256": {"freeze": freeze_sha, "study": study_sha, "source_contract": files["source-contract.json"]},
            "checker_sha256": files["independent_check.py"], "method": "independent rational positive Taylor60 with geometric tail, directed Decimal130, no primary/parent imports",
            "diagnostic_metadata_method": "separate exact-rational replay at declared exponential bounds and directed100 rounding; does not replace the Taylor130 scientific enclosure proof",
            "certificate_comparison_tolerance": "0", "comparison_count": audit.comparisons,
            "scheduled_cases": 72, "retained_case_reports": len(reports), "case_reports": reports,
            "parent_parity_reports": parity_reports, "cross_mode_descriptors": comparisons,
            "sharp_checkpoint_spread": sharp_report, "errors": errors,
            "limits": ["State is observed before selection; commitment hides current forcing, not past-state information.",
                       "All72 variants concern one hypothetical physical control; they are not additive offers or independent units.",
                       "Nonzero checkpoint epsilon is an explicit new service variant, not a correction to the exact parent target.",
                       "Common-useful-heat obstruction is not a general fixed-electrical-power impossibility theorem: post-observation HP/backup allocation was excluded.",
                       "No finite commands, energy/delivery results, empirical availability or operating authority are established."]}


def self_test():
    count = 0
    def check(condition):
        nonlocal count
        if not condition:
            raise AssertionError(f"authored independent check {count+1} failed")
        count += 1
    exp = positive_exp_bounds()
    reference = Fraction(Context(prec=180).exp(Decimal(".01")))
    check(exp[0] <= reference <= exp[1])
    check(exp[0] < exp[1])
    check(normalized(True) != normalized("1"))
    check(normalized(False) != normalized("0"))
    check(normalized(True) != normalized(1))
    check(is_commit("commit_event_heat", 72) and is_commit("commit_event_heat", 79))
    check(not is_commit("commit_event_heat", 80) and not is_commit("commit_event_heat", 168))
    check(not is_commit("observe_current", 175) and is_commit("commit_all_heat", 175))
    half_exp = (Fraction(2), Fraction(2))
    target = Fraction(20), Fraction(20)
    check(predecessor(target, Fraction(20), Fraction(20), Fraction(2), half_exp, Fraction(1), False, True) == target)
    check(predecessor(target, Fraction(20), Fraction(20), Fraction(2), half_exp, Fraction(1), True, True) is None)
    wide = Fraction(39, 2), Fraction(41, 2)
    check(predecessor(wide, Fraction(20), Fraction(20), Fraction(2), half_exp, Fraction(1), True, True) is not None)
    beta_lo, beta_hi = beta_bounds(exp)
    check(2*Fraction(".0199") < beta_lo*Fraction(".8"))
    check(2*Fraction(".02") > beta_hi*Fraction(".8"))
    check(heat_limit(".019", Fraction("2.4")) is None)
    check(heat_limit(".22", Fraction("2.4")) == 0)
    check(heat_limit("13", Fraction("2.4")) == 22)
    impossible = predecessor(target, Fraction(30), Fraction("20.2"), Fraction(0), half_exp, Fraction(1), False, True)
    check(impossible is not None and not impossible[0] <= 20 <= impossible[1])
    check(predecessor(None, Fraction(20), Fraction(20), Fraction(0), half_exp, Fraction(1), False, True) is None)
    card = dict(EXPECTED_CARD, checkpoint_indices=[2])
    forcing = {"case_id": "authored-constant", "rows": [{"index": i, "outdoor_c": "0", "internal_kw": "1", "outdoor_halfwidth_K": "0", "internal_halfwidth_kw": "0"} for i in range(2)]}
    base = reconstruct_kernel(card, forcing, "observe_current", "0", "13")
    for mode in MODES:
        check(reconstruct_kernel(card, forcing, mode, "0", "13")["inner"] == base["inner"])
    # Limitation, not a fourth main mode: common electrical power can permit
    # post-observation compressor/backup allocation.  That recourse was excluded
    # from the retained HP-first/common-useful-heat question.  At totalp=.72,
    # active conversion budgetB=.5, q_needed ranges.6..1.4 and c>=3.35.
    budget = Fraction(1, 2)
    minimum_cop = cop_at(Fraction(9), card)
    check(Fraction(".6") >= budget and Fraction("1.4") <= minimum_cop*budget)
    for outdoor in (Fraction(9), Fraction(11)):
        for gains in (Fraction(".8"), Fraction("1.2")):
            cop = cop_at(outdoor, card)
            useful = Fraction(".2")*(20-outdoor)-gains
            compressor_input = (useful-budget)/(cop-1)
            backup = budget-compressor_input
            check(0 <= compressor_input <= budget and 0 <= backup <= 6
                  and cop*compressor_input <= 16
                  and cop*compressor_input+backup == useful
                  and compressor_input+backup+Fraction(".22") == Fraction(".72"))
    import decimal
    previous = decimal.getcontext().copy()
    try:
        decimal.getcontext().prec = 6
        decimal.getcontext().rounding = ROUND_CEILING
        check(positive_exp_bounds() == exp)
    finally:
        decimal.setcontext(previous)
    return {"status": "PASS", "authored_checks": count, "registered_matrix_read": False,
            "registered_cases_solved": 0, "precision": PRECISION, "Taylor_terms": 60}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--freeze", type=Path, default=HERE/"freeze.json")
    parser.add_argument("--study", type=Path, default=HERE/"results/study.json.gz")
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--study-sha256")
    parser.add_argument("--out", type=Path, default=HERE/"results/independent.json")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            if any(v is not None for v in (args.source_root, args.freeze_sha256, args.study_sha256)):
                raise ValueError("authored self-test uses no registered inputs")
            print(json.dumps(self_test(), sort_keys=True))
            return 0
        if args.source_root is None:
            raise ValueError("explicit data-only --source-root required")
        if args.capture and args.out.exists():
            raise ValueError("first independent result already exists")
        if args.check and not args.out.is_file():
            raise ValueError("first independent result missing")
        freeze = decode(checked_bytes(args.freeze, args.freeze_sha256))
        audit = Audit()
        files, contract, matrix, card, forcing, parents = load_inputs(args.freeze.resolve().parent,
                                                                    args.source_root, freeze, audit)
        study = decode(checked_bytes(args.study, args.study_sha256))
        try:
            report = verification(card, forcing, parents, contract, matrix, study, files,
                                  args.freeze_sha256, args.study_sha256, audit)
        except Exception as exc:
            report = fallback_report(matrix, args.freeze_sha256, args.study_sha256, exc)
        encoded = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        if args.capture:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("xb") as stream:
                stream.write(encoded)
        elif args.out.read_bytes() != encoded:
            raise AssertionError("read-only reconstruction differs from first independent report")
        sys.stdout.buffer.write(encoded)
        return 0 if report["status"] == "passed" else 1
    except Exception as exc:
        print(json.dumps({"status": "independent_input_or_verification_error", "error": error_record(exc)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
