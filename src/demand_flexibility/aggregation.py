from copy import deepcopy
from .assets import VERSION, digest
from .envelopes import validate_envelope


def compose(envelopes, uncertainty_model):
    if not envelopes:
        raise ValueError("empty portfolio")
    ids, controls = set(), set()
    scenario = envelopes[0]["scenario"]
    for e in envelopes:
        validate_envelope(e)
        a = e["asset"]
        key = (a["physical_id"], a["control_variable"])
        if a["asset_id"] in ids or key in controls:
            raise ValueError("duplicate asset/control ownership")
        if e["scenario"] != scenario:
            raise ValueError("unaligned horizons or exogenous scenarios")
        ids.add(a["asset_id"])
        controls.add(key)
    if uncertainty_model["method"] not in ("joint_empirical", "independent"):
        raise ValueError("unsupported uncertainty model")
    samples = uncertainty_model["samples"]
    if not samples or any(set(row) != ids or any(type(v) is not bool for v in row.values()) for row in samples):
        raise ValueError("invalid participation calibration samples")
    return {"type": "FlexPortfolio", "schema_version": VERSION,
            "envelopes": deepcopy(envelopes), "uncertainty": deepcopy(uncertainty_model),
            "snapshot_sha256": digest(envelopes)}


def distribution(capacities, model):
    """Both methods use exactly the same raw calibration rows."""
    samples = model["samples"]
    if model["method"] == "joint_empirical":
        return [(sum(c * row[k] for k, c in capacities.items()), 1 / len(samples)) for row in samples]
    mass = [(0.0, 1.0)]
    for k, c in capacities.items():
        p = sum(row[k] for row in samples) / len(samples)
        mass = [(x, w * (1 - p)) for x, w in mass] + [(x + c, w * p) for x, w in mass]
    return mass


def availability_prediction(capacities, requested_kw, model):
    mass = sorted(distribution(capacities, model))
    def quantile(q):
        cumulative = 0.0
        for x, w in mass:
            cumulative += w
            if cumulative >= q - 1e-12:
                return x
        return mass[-1][0]
    return {"method": model["method"], "probability_meeting_request":
            sum(w for x, w in mass if x >= requested_kw - 1e-9),
            "nominal_coverage": 0.9, "reduction_interval_kw": [quantile(0.05), quantile(0.95)],
            "calibration_samples": len(model["samples"]), "calibration_only": True}
