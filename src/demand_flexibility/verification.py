"""Trajectory gate and independently expressed physical accounting."""
import math
from .assets import validate_asset


def trajectory(a, values, s):
    validate_asset(a, s)
    if len(values) != s["steps"]:
        raise ValueError("schedule has time-series gaps")
    dt = s["interval_s"] / 3600
    q, eff = a["quantum_kwh"], a["efficiency"]
    energy = a["initial_units"] * q if a["type"] == "thermal" else 0.0
    state, violations, residuals = [energy], [], []
    started, completed, previous_on = False, False, False
    delivered = 0.0
    for t, p in enumerate(values):
        if type(p) not in (int, float) or not math.isfinite(p):
            raise ValueError("nonfinite/non-numeric power")
        units = p * dt * eff / q
        if p < -1e-9 or units > a["max_units"] + 1e-8 or abs(units - round(units)) > 1e-8:
            violations.append({"step": t, "reason": "power_or_quantization"})
        if not a["available"][t] and p > 1e-9:
            violations.append({"step": t, "reason": "unavailable"})
        if a["type"] != "thermal" and not a["arrival"] <= t < a["deadline"] and p > 1e-9:
            violations.append({"step": t, "reason": "arrival_departure"})
        before = energy
        added = p * dt * eff
        draw = s["heat_units"][t] * q if a["type"] == "thermal" else 0
        energy += added - draw
        delivered += added
        if a["type"] == "thermal":
            for sub in range(1, s["interval_s"] // s["simulator_s"] + 1):
                e = before + (added - draw) * sub * s["simulator_s"] / s["interval_s"]
                if e < -1e-8 or e > a["capacity_units"] * q + 1e-8:
                    violations.append({"step": t, "reason": "thermal_service"})
                    break
        else:
            required = a["required_units"] * q
            if energy > required + 1e-8:
                violations.append({"step": t, "reason": "overdelivery"})
            if t == a["deadline"] - 1 and abs(energy - required) > 1e-8:
                violations.append({"step": t, "reason": "deadline_completion"})
            if a["type"] == "job":
                on = p > 1e-9
                if on and abs(units - a["max_units"]) > 1e-8:
                    violations.append({"step": t, "reason": "job_fixed_power"})
                if not a["interruptible"] and started and not completed and previous_on and not on:
                    violations.append({"step": t, "reason": "job_interrupted"})
                started = started or on
                completed = completed or energy >= required - 1e-8
                previous_on = on
        residuals.append(abs(energy - before - added + draw) / max(q, abs(added), abs(draw)))
        state.append(energy)
    expected = a["initial_units"] * q if a["type"] == "thermal" else a["required_units"] * q
    deficit = expected - energy
    if abs(deficit) > 1e-8:
        violations.append({"step": s["steps"], "reason": "terminal_obligation"})
    return {"valid": not violations, "violations": violations, "state_kwh": state,
            "input_kwh": sum(values) * dt, "useful_input_kwh": delivered,
            "conversion_loss_kwh": sum(values) * dt - delivered if a["type"] != "thermal" else None,
            "unrecovered_kwh": deficit, "max_normalized_residual": max(residuals, default=0)}
