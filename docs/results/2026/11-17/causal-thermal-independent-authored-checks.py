"""Prefreeze authored adapter checks; no registered matrix/parent data loaded.

The outer harness imports primary code solely to generate invented fixtures.
The independent checker itself imports neither the primary nor parent solver.
"""

import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys


def load(name, path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise AssertionError("reviewed authored input source changed: "+path.name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run(primary, checker):
    audit = checker.Audit()
    analyses = 0
    examples = []
    for label, outside, gains, wo, wg in (("nominal", "0", "1", "0", "0"),
            ("box", "0", "1", "1", ".2"), ("hot-no-cooling", "60", "1", "1", ".2")):
        card = dict(primary.FIXED_CARD, checkpoint_indices=[2])
        forcing = {"case_id": "authored-"+label, "rows": [{"index": i, "outdoor_c": outside,
            "internal_kw": gains, "outdoor_halfwidth_K": wo, "internal_halfwidth_kw": wg} for i in range(2)]}
        for mode in checker.MODES:
            for epsilon in checker.EPSILONS:
                result = primary.minimum_cap(card, forcing, mode, epsilon)
                checker.check_analysis(card, forcing, mode, epsilon, result, audit, primary.SOURCE_SHA256)
                analyses += 1
                examples.append({"fixture": label, "mode": mode, "epsilon_c": epsilon, "status": result["status"]})
        if label == "box":
            negative_fixture = card, forcing

    # An exposed constant-forcing80-quarter fixture covers first-day event
    # bisection. It is neither a retained192-quarter parent forcing nor a row of
    # the registered72-case matrix.
    card = dict(primary.FIXED_CARD, checkpoint_indices=[80])
    forcing = {"case_id": "authored-event-bisection", "rows": [{"index": i, "outdoor_c": "0",
        "internal_kw": "1", "outdoor_halfwidth_K": "0", "internal_halfwidth_kw": "0"} for i in range(80)]}
    result = primary.minimum_cap(card, forcing, "observe_current", "0")
    checker.check_analysis(card, forcing, "observe_current", "0", result, audit, primary.SOURCE_SHA256)
    assert result["status"] == "certified_bracket", result["status"]
    analyses += 1
    examples.append({"fixture": "event-bisection", "mode": "observe_current", "epsilon_c": "0", "status": result["status"]})

    card, forcing = negative_fixture
    intact = primary.kernel(card, forcing, "commit_all_heat", "0", "13")
    refusals = []
    for mutation, expected_reason in (("hybrid-mask", "hybrid mask / witness order"),
                                      ("checkpoint-band", "explicit changed checkpoint service")):
        forged = deepcopy(intact)
        if mutation == "hybrid-mask":
            forged["width_witnesses"][-1]["committed"] = False
        else:
            forged["checkpoint_band_c"] = ["19.95", "20.05"]
        try:
            checker.check_kernel(card, forcing, "commit_all_heat", "0", forged, audit, primary.SOURCE_SHA256)
        except AssertionError as exc:
            assert str(exc) == expected_reason, str(exc)
            refusals.append({"mutation": mutation, "reason": str(exc)})
        else:
            raise AssertionError("authored certificate tamper accepted")
    return {"status": "PASS", "authored_analysis_count": analyses, "comparisons": audit.comparisons,
            "fixture_outcomes": examples, "expected_tamper_refusals": refusals,
            "registered_matrix_loaded": False, "registered_parent_data_loaded": False,
            "registered_case_solves": 0, "independent_checker_primary_imports": False,
            "scope": "Authored short-horizon/cap-bisection API fixtures only; no physical/field or independent-confirmatory evidence."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-checker-sha256", required=True)
    parser.add_argument("--expected-core-sha256", required=True)
    args = parser.parse_args()
    owner = Path(__file__).resolve().parents[4]
    stage = owner/"successors/causal-thermal-admission-v1"
    primary = load("_authored_thermal_primary", stage/"admission.py", args.expected_core_sha256)
    checker = load("_authored_thermal_independent", stage/"independent_check.py", args.expected_checker_sha256)
    value = run(primary, checker)
    value.update(core_sha256=args.expected_core_sha256, checker_sha256=args.expected_checker_sha256,
                 harness_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(value, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
