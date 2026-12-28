"""Three authored JSON type regressions; no registered inputs are read."""

import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-checker-sha256", required=True)
    parser.add_argument("--expected-core-sha256", required=True)
    args = parser.parse_args()
    helper = Path(__file__).with_name("causal-thermal-independent-authored-checks.py")
    assert sha256(helper.read_bytes()).hexdigest() == "967026ca95c549398249b3b0362f181340570715c8ed9a40af32c875132829df"
    spec = importlib.util.spec_from_file_location("_type_fixture_loader", helper)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    stage = Path(__file__).resolve().parents[4]/"successors/causal-thermal-admission-v1"
    primary = module.load("_type_fixture_primary", stage/"admission.py", args.expected_core_sha256)
    checker = module.load("_type_fixture_checker", stage/"independent_check.py", args.expected_checker_sha256)
    card = dict(primary.FIXED_CARD, checkpoint_indices=[2])
    forcing = {"case_id": "authored-json-types", "rows": [{"index": i, "outdoor_c": "10", "internal_kw": "1",
        "outdoor_halfwidth_K": "1", "internal_halfwidth_kw": ".2"} for i in range(2)]}
    clean = primary.minimum_cap(card, forcing, "commit_all_heat", "0")
    audit, refusals = checker.Audit(), []
    checker.check_analysis(card, forcing, "commit_all_heat", "0", clean, audit, primary.SOURCE_SHA256)
    for label, value in (("committed-string", "1"), ("committed-integer", 1), ("membership-integer", 0)):
        forged = json.loads(json.dumps(clean))
        query = forged["cap_tests"][0]
        if label == "membership-integer":
            query["initial"]["inside_outer"] = value
        else:
            query["first_width_block_outer"]["committed"] = value
        try:
            checker.check_analysis(card, forcing, "commit_all_heat", "0", forged, audit, primary.SOURCE_SHA256)
        except AssertionError as exc:
            assert str(exc) in ("complete declared-precision query diagnostics", "exact outer initial membership"), str(exc)
            refusals.append({"mutation": label, "reason": str(exc)})
        else:
            raise AssertionError("JSON Boolean type mutation accepted")
    print(json.dumps({"status": "PASS", "comparisons": audit.comparisons, "expected_refusals": refusals,
        "checker_sha256": args.expected_checker_sha256, "core_sha256": args.expected_core_sha256,
        "harness_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "registered_matrix_loaded": False,
        "registered_case_solves": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
