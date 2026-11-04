"""Discrete equipment models. All electrical powers are positive consumption."""
from datetime import datetime, timedelta
import hashlib
import json
import math

VERSION = "1.0.0"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def number(value, name, low=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < low:
        raise ValueError(f"invalid {name}")
    return value


def integer(value, name, low=0):
    if type(value) is not int or value < low:
        raise ValueError(f"invalid {name}")
    return value


def utc(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamps must use UTC Z")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def timestamp(scenario, step):
    return (utc(scenario["start_utc"]) + timedelta(
        seconds=step * scenario["interval_s"])).isoformat().replace("+00:00", "Z")


def validate_scenario(s):
    if s["schema_version"] != VERSION or s["source_timezone"] != "UTC":
        raise ValueError("unsupported version or timezone")
    utc(s["start_utc"])
    n = integer(s["steps"], "steps", 1)
    integer(s["interval_s"], "interval_s", 1)
    integer(s["simulator_s"], "simulator_s", 1)
    if s["interval_s"] % s["simulator_s"]:
        raise ValueError("simulator step must divide scheduling step")
    start, end = s["event"]
    integer(start, "event start", 1)
    integer(end, "event end", start + 1)
    if end >= n:
        raise ValueError("missing recovery horizon")
    for key in ("heat_units", "uncontrolled_kw"):
        if len(s[key]) != n:
            raise ValueError("time-series gap/length mismatch")
        for v in s[key]:
            (integer if key == "heat_units" else number)(v, key)


def validate_asset(a, s):
    validate_scenario(s)
    if a["model_version"] != VERSION or a["type"] not in ("thermal", "job", "charging"):
        raise ValueError("unsupported asset model")
    for field in ("asset_id", "physical_id", "control_owner"):
        if not isinstance(a[field], str) or not a[field]:
            raise ValueError(f"missing {field}")
    if a["control_variable"] != "input_power_kw":
        raise ValueError("unsupported control variable")
    number(a["quantum_kwh"], "quantum", 1e-9)
    number(a["efficiency"], "efficiency", 1e-9)
    if a["type"] != "thermal" and a["efficiency"] > 1:
        raise ValueError("conversion efficiency exceeds one")
    integer(a["max_units"], "maximum action", 1)
    if len(a["available"]) != s["steps"] or any(type(v) is not bool for v in a["available"]):
        raise ValueError("invalid availability mask")
    if a["type"] == "thermal":
        integer(a["capacity_units"], "capacity", 1)
        integer(a["initial_units"], "initial state")
        if a["initial_units"] > a["capacity_units"]:
            raise ValueError("initial state out of bounds")
        number(a["heat_capacity_kwh_per_k"], "heat capacity", 1e-9)
        number(a["lower_temperature_c"], "lower temperature", -273.15)
    else:
        integer(a["arrival"], "arrival")
        integer(a["deadline"], "deadline", a["arrival"] + 1)
        if a["deadline"] > s["steps"]:
            raise ValueError("deadline outside horizon")
        integer(a["required_units"], "obligation", 1)
        if a["type"] == "job":
            if a["required_units"] % a["max_units"] or type(a["interruptible"]) is not bool:
                raise ValueError("invalid fixed-power job")


def power(a, units, s):
    return units * a["quantum_kwh"] / a["efficiency"] / (s["interval_s"] / 3600)


def initial(a):
    return a["initial_units"] if a["type"] == "thermal" else 0


def target(a):
    return initial(a) if a["type"] == "thermal" else a["required_units"]


def actions(a, t):
    if not a["available"][t] or (a["type"] != "thermal" and not a["arrival"] <= t < a["deadline"]):
        return (0,)
    if a["type"] == "job":
        return (0, a["max_units"])
    return range(a["max_units"] + 1)


def transition(a, s, t, state, u):
    if u not in actions(a, t):
        return None
    if a["type"] == "thermal":
        nxt = state + u - s["heat_units"][t]
        return nxt if 0 <= nxt <= a["capacity_units"] else None
    if a["type"] == "job" and not a["interruptible"] and 0 < state < target(a) and u == 0:
        return None
    nxt = state + u
    if nxt > target(a) or (t >= a["deadline"] - 1 and nxt < target(a)):
        return None
    return nxt


def reference_action(a, s, t, state):
    if not a["available"][t]:
        return 0
    if a["type"] == "thermal":
        return max(0, min(a["max_units"], initial(a) - state + s["heat_units"][t]))
    if a["arrival"] <= t < a["deadline"]:
        return min(a["max_units"], target(a) - state)
    return 0


def reference(a, s):
    state, result = initial(a), []
    for t in range(s["steps"]):
        u = reference_action(a, s, t, state)
        result.append(power(a, u, s))
        state += u - (s["heat_units"][t] if a["type"] == "thermal" else 0)
    return result
