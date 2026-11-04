from copy import deepcopy
from .assets import VERSION, digest, timestamp, validate_asset


def estimate(asset_state, scenario, horizon):
    validate_asset(asset_state, scenario)
    if type(horizon) is not int or horizon != scenario["steps"]:
        raise ValueError("estimate requires the complete service/recovery horizon")
    return {"type": "FlexEnvelope", "schema_version": VERSION,
            "asset": deepcopy(asset_state), "scenario": deepcopy(scenario),
            "snapshot_sha256": digest({"asset": asset_state, "scenario": scenario}),
            "valid_from_utc": timestamp(scenario, 0), "valid_until_utc": timestamp(scenario, horizon),
            "units": {"power": "kW", "electrical_energy": "kWh", "thermal_energy": "kWh_th"},
            "coupling": ["state_balance", "terminal_service", "arrival_deadline", "noninterruptible_job"],
            "initial_state": asset_state.get("initial_units", 0),
            "uncertainty_method": "calibration_joint_participation_samples",
            "validity": "Exact state, participation, model and forecast snapshot; revalidate at activation"}


def validate_envelope(e):
    if e["type"] != "FlexEnvelope" or e["schema_version"] != VERSION:
        raise ValueError("unsupported envelope")
    expected = estimate(e["asset"], e["scenario"], e["scenario"]["steps"])
    if e != expected:
        raise ValueError("stale or tampered envelope")
