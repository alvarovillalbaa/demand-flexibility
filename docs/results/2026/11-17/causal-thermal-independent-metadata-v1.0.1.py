"""Additive authored regression for JSON-decoupled compact diagnostics.

The original authored harness stays unchanged.  No registered matrix or parent
data is loaded; the outer fixture generator alone imports the primary model.
"""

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
    previous = Path(__file__).with_name("causal-thermal-independent-authored-checks.py")
    assert sha256(previous.read_bytes()).hexdigest() == "967026ca95c549398249b3b0362f181340570715c8ed9a40af32c875132829df"
    spec = importlib.util.spec_from_file_location("_original_authored_causal_thermal", previous)
    harness = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = harness
    spec.loader.exec_module(harness)
    owner = Path(__file__).resolve().parents[4]
    stage = owner/"successors/causal-thermal-admission-v1"
    primary = harness.load("_metadata_primary", stage/"admission.py", args.expected_core_sha256)
    checker = harness.load("_metadata_independent", stage/"independent_check.py", args.expected_checker_sha256)
    result = harness.run(primary, checker)
    audit = checker.Audit()
    card = dict(primary.FIXED_CARD, checkpoint_indices=[2])
    forcing = {"case_id": "authored-json-compact", "rows": [{"index": i, "outdoor_c": "10", "internal_kw": "1",
        "outdoor_halfwidth_K": "1", "internal_halfwidth_kw": ".2"} for i in range(2)]}
    clean = primary.minimum_cap(card, forcing, "commit_all_heat", "0")
    checker.check_analysis(card, forcing, "commit_all_heat", "0", clean, audit, primary.SOURCE_SHA256)
    denied = []
    for label in ("first-block-index", "first-block-committed", "first-empty-index"):
        # deepcopy preserves aliases between compact/full dictionaries; JSON
        # roundtrip reproduces the distinct objects in a captured study file.
        forged = json.loads(json.dumps(clean))
        query = forged["cap_tests"][0]
        if label == "first-block-index":
            query["first_width_block_outer"]["index"] = 0
        elif label == "first-block-committed":
            query["first_width_block_outer"]["committed"] = False
        else:
            query["empty_witness"]["outer_first_empty_index"] = 0
        try:
            checker.check_analysis(card, forcing, "commit_all_heat", "0", forged, audit, primary.SOURCE_SHA256)
        except AssertionError as exc:
            assert str(exc) == "complete declared-precision query diagnostics", str(exc)
            denied.append({"mutation": label, "reason": str(exc)})
        else:
            raise AssertionError("contradictory compact/full diagnostics accepted")

    card = dict(primary.FIXED_CARD, checkpoint_indices=[82])
    forcing = {"case_id": "authored-intermediate-compact", "rows": [{"index": i, "outdoor_c": "0", "internal_kw": "1",
        "outdoor_halfwidth_K": "1", "internal_halfwidth_kw": ".2"} for i in range(82)]}
    clean = primary.minimum_cap(card, forcing, "commit_event_heat", "0")
    checker.check_analysis(card, forcing, "commit_event_heat", "0", clean, audit, primary.SOURCE_SHA256)
    assert clean["status"] == "certified_bracket" and len(clean["cap_tests"]) > 3
    forged = json.loads(json.dumps(clean))
    query = forged["cap_tests"][2]
    counts = query["width_gate_counts"]["inner"]
    assert counts.get("pass", 0) > 0
    counts["pass"] -= 1
    counts["no_next"] = counts.get("no_next", 0)+1
    try:
        checker.check_analysis(card, forcing, "commit_event_heat", "0", forged, audit, primary.SOURCE_SHA256)
    except AssertionError as exc:
        assert str(exc) == "complete declared-precision query diagnostics", str(exc)
        denied.append({"mutation": "intermediate-width-counts", "reason": str(exc)})
    else:
        raise AssertionError("contradictory intermediate query diagnostics accepted")
    result.update(metadata_regression_comparisons=audit.comparisons,
                  metadata_tamper_refusals=denied, extra_clean_authored_analyses=2,
                  checker_sha256=args.expected_checker_sha256, core_sha256=args.expected_core_sha256,
                  original_harness_sha256=sha256(previous.read_bytes()).hexdigest(),
                  harness_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
