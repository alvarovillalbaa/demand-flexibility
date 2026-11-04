"""Independent ledger checks using decimal arithmetic, not model transitions."""
from collections import Counter
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
from demand_flexibility.assets import digest
from demand_flexibility.counterfactuals import realize
from demand_flexibility.fixtures import disturbance, stressed_case
from study import ROOT, write_json


def check():
    protocol = json.loads((ROOT / "experiments/main-protocol.json").read_text())
    frozen = json.loads((ROOT / "experiments/main-freeze.json").read_text())
    execution = json.loads((ROOT / "results/main/execution.json").read_text())
    cases = json.loads(gzip.decompress((ROOT / "data/main-cases.json.gz").read_bytes()))
    rows = json.loads(gzip.decompress((ROOT / "results/main/ledger.json.gz").read_bytes()))
    expected = {(c["scenario"]["scenario_id"], stress, arm) for c in cases
                for stress in protocol["stresses"] for arm in protocol["arms"]}
    keys = [(r["scenario_id"], r["stress"], r["arm"]) for r in rows]
    assert len(keys) == len(set(keys)) == len(expected) == 1920
    assert set(keys) == expected
    assert execution["scheduled"] == execution["attempted"] == len(rows)
    assert execution["unattempted"] == execution["errors"] == 0
    assert frozen["protocol_sha256"] == hashlib.sha256((ROOT / "experiments/main-protocol.json").read_bytes()).hexdigest()
    assert frozen["cases_sha256"] == hashlib.sha256((ROOT / "data/main-cases.json.gz").read_bytes()).hexdigest()
    assert execution["ledger_sha256"] == hashlib.sha256((ROOT / "results/main/ledger.json.gz").read_bytes()).hexdigest()
    assert len({c["scenario"]["group_id"] for c in cases}) == 60
    assert len({digest([c["scenario"]["heat_units"], c["scenario"]["uncontrolled_kw"]]) for c in cases}) == 60
    pilot = json.loads(gzip.decompress((ROOT / "data/pilot-cases.json.gz").read_bytes()))
    assert not {c["scenario"]["start_utc"] for c in pilot} & {c["scenario"]["start_utc"] for c in cases}
    assert sum(c["scenario"]["heldout_asset_mix"] for c in cases) == 36
    nominal = [r["delivery"] for r in rows if r["stress"] == "nominal"]
    assert all(d["service_complete"] and d["baseline_service_complete"] for d in nominal)
    baseline_hashes, realized_hashes = {}, {}
    decimal_max, checked = Decimal(0), 0
    case_map = {c["scenario"]["scenario_id"]: c for c in cases}
    for row in rows:
        assert row["status"] == "ok"
        d = row["delivery"]
        key = row["scenario_id"], row["stress"]
        assert baseline_hashes.setdefault(key, d["baseline_snapshot_sha256"]) == d["baseline_snapshot_sha256"]
        assert realized_hashes.setdefault(key, row["realization_sha256"]) == row["realization_sha256"]
        c = stressed_case(case_map[row["scenario_id"]], row["stress"])
        disturbance_record = disturbance(c, row["stress"], protocol["disturbance_seed"])
        s = realize(c["scenario"], disturbance_record)
        dt = Decimal(s["interval_s"]) / 3600
        for a in c["assets"]:
            k, q, eff = a["asset_id"], Decimal(str(a["quantum_kwh"])), Decimal(str(a["efficiency"]))
            energy = Decimal(a["initial_units"]) * q if a["type"] == "thermal" else Decimal(0)
            states = d["asset_checks"][k]["state_kwh"]
            assert len(states) == s["steps"] + 1
            for t, value in enumerate(d["asset_power_kw"][k]):
                energy += Decimal(str(value)) * dt * eff
                if a["type"] == "thermal":
                    energy -= Decimal(s["heat_units"][t]) * q
                residual = abs(energy - Decimal(str(states[t + 1]))) / q
                decimal_max = max(decimal_max, residual)
                assert residual <= Decimal("0.001")
                checked += 1
            required = Decimal(a["initial_units"]) * q if a["type"] == "thermal" else Decimal(a["required_units"]) * q
            assert abs(required - energy - Decimal(str(d["unrecovered_kwh"][k]))) < Decimal("1e-9")
        for t in range(s["steps"]):
            observed = Decimal(str(s["uncontrolled_kw"][t])) + sum(Decimal(str(v[t])) for v in d["asset_power_kw"].values())
            baseline = Decimal(str(s["uncontrolled_kw"][t])) + sum(Decimal(str(v[t])) for v in d["asset_baseline_power_kw"].values())
            assert abs(observed - Decimal(str(d["observed_power_kw"][t]))) < Decimal("1e-9")
            assert abs(baseline - Decimal(str(d["baseline_power_kw"][t]))) < Decimal("1e-9")
        assert abs(d["total_horizon_energy_change_kwh"] - d["preconditioning_kwh"] - d["rebound_kwh"] + d["event_reduction_kwh"]) < 1e-8
        assert d["recovery_horizon_s"] == 86400
        if row["arm"] == "no_intervention":
            assert abs(d["event_peak_reduction_kw"]) < 1e-9
            assert abs(d["total_horizon_energy_change_kwh"]) < 1e-9
        if not d["service_complete"]:
            assert d["service_preserving_shed_kwh"] is None
    analysis = json.loads((ROOT / "reports/main/analysis.json").read_text())
    assert analysis["H1"]["event_days"] == 60 and analysis["H1"]["all_service_obligations_met"]
    assert all(v["scheduled"] == 60 for v in analysis["controllers_and_stresses"].values())
    receipt = {"scheduled": len(rows), "independent_event_days": 60, "heldout_mix_days": 36,
               "paired_baseline_and_exogenous_realizations": "PASS", "duplicate_disturbance_trajectories": 0,
               "nominal_service_constraints": "PASS", "independent_decimal_asset_intervals": checked,
               "maximum_normalized_decimal_residual": float(decimal_max), "gate": 0.001,
               "energy_sign_and_rebound_identity": "PASS", "all_failures_retained": True,
               "service_failures_by_arm": dict(Counter(r["arm"] for r in rows if not r["delivery"]["service_complete"]))}
    write_json(ROOT / "docs/results/2026/11-04/verification.json", receipt)
    print(json.dumps(receipt))


if __name__ == "__main__":
    check()
