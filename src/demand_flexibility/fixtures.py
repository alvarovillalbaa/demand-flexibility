"""Seeded, original synthetic fixtures. No measured inputs or personal records."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import math
import random
from .assets import VERSION

STRESSES = ("nominal", "correlated_optout", "communication_loss", "delayed_instructions",
            "changed_departure", "weather_bias", "depleted_headroom", "simultaneous_recovery")


def case(index, split="main", seed=50100):
    rng = random.Random(seed + index)
    regime = index % 3
    begin, duration = 8, (4, 8, 12)[index % 3]
    end = begin + duration
    n = end + 96
    holdout = split == "main" and index >= 24
    heat = [1 + int(regime == 2 or rng.random() < (0.12 + regime * 0.12)) for _ in range(n)]
    uncontrolled = [round(3.5 + regime * 0.6 + 0.5 * math.sin(t * math.pi / 48) + rng.random(), 5) for t in range(n)]
    start = datetime(2030, 1, 1, tzinfo=timezone.utc) + timedelta(days=index + {"pilot": 0, "main": 100}[split])
    s = {"schema_version": VERSION, "scenario_id": f"{split}-{index:03d}",
         "group_id": f"{split}-day-{index:03d}", "regime": ("mild", "variable", "high_heat")[regime],
         "heldout_asset_mix": holdout, "source_timezone": "UTC", "dst_policy": "UTC_no_DST",
         "start_utc": start.isoformat().replace("+00:00", "Z"), "steps": n,
         "interval_s": 900, "simulator_s": 300, "event": [begin, end],
         "heat_units": heat, "uncontrolled_kw": uncontrolled}
    common = {"model_version": VERSION, "control_owner": "demand-flexibility",
              "control_variable": "input_power_kw", "quantum_kwh": 0.25, "available": [True] * n}
    assets = [
        {**deepcopy(common), "asset_id": "thermal-1", "physical_id": "building-buffer-1", "type": "thermal",
         "efficiency": 3.0, "max_units": 4, "capacity_units": 8, "initial_units": 4,
         "lower_temperature_c": 20, "heat_capacity_kwh_per_k": 0.5},
        {**deepcopy(common), "asset_id": "job-1", "physical_id": "process-1", "type": "job",
         "efficiency": 1.0, "max_units": 2, "arrival": begin - 2, "deadline": end + 8,
         "required_units": 12 if holdout else 8, "interruptible": index % 2 == 0},
        {**deepcopy(common), "asset_id": "charge-1", "physical_id": "charger-1", "type": "charging",
         "efficiency": 0.9, "max_units": 3, "arrival": begin - 1, "deadline": end + 12,
         "required_units": 20 if holdout else 12}]
    if holdout:
        other = deepcopy(assets[-1])
        other.update(asset_id="charge-2", physical_id="charger-2", arrival=begin + 1, required_units=15)
        assets.append(other)
    return {"scenario": s, "assets": assets}


def disturbance(c, stress, seed=88000):
    index = int(c["scenario"]["scenario_id"].split("-")[-1])
    ids = [a["asset_id"] for a in c["assets"]]
    rng = random.Random(seed + index)
    # Same nominal draw underlies all controller arms. Correlation is a common
    # Bernoulli participation shock, plus individual failures.
    common = rng.random() < 0.12
    optouts = [k for k in ids if common or rng.random() < 0.04]
    if stress == "correlated_optout":
        optouts = ids if rng.random() < 0.6 else optouts
    return {"stress": stress, "optout_ids": optouts,
            "communication_loss": stress == "communication_loss",
            "delay_steps": 2 if stress == "delayed_instructions" else 0,
            "deadline_shift": -10 if stress == "changed_departure" else 0,
            "thermal_bias": 1 if stress == "weather_bias" else 0}


def calibration(assets, count=80, seed=77000):
    rng = random.Random(seed)
    rows = []
    for _ in range(count):
        common = rng.random() < 0.12
        rows.append({a["asset_id"]: not (common or rng.random() < 0.04) for a in assets})
    return {"method": "joint_empirical", "samples": rows, "split": "calibration-only-77000"}


def stressed_case(c, stress):
    c = deepcopy(c)
    if stress == "depleted_headroom":
        c["assets"][0]["initial_units"] = 0
    if stress == "simultaneous_recovery":
        for a in c["assets"]:
            if a["type"] != "thermal":
                a["deadline"] = c["scenario"]["event"][1] + 2
    return c
