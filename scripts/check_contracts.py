"""Read-only reuse of FND-01 and installed JSON Schema validation dependencies."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from study import ROOT, write_json


def check(contracts_repo):
    sys.path.insert(0, str(contracts_repo.resolve() / "src"))
    from research_contracts import validate, validate_bundle
    from jsonschema import Draft202012Validator, FormatChecker
    from demand_flexibility import compose
    count = 0
    for path in sorted((ROOT / "results/contracts").glob("*.json")):
        if path.name == "bundle.json":
            continue
        doc = json.loads(path.read_text())
        kind = "artifact" if path.name.endswith(".artifact.json") else "result" if path.name.endswith(".result.json") else path.stem
        errors = validate(doc, kind, root=ROOT)
        if errors:
            raise ValueError(f"{path.name}: {errors}")
        count += 1
    bundle = json.loads((ROOT / "results/contracts/bundle.json").read_text())
    errors = validate_bundle(bundle, root=ROOT)
    if errors:
        raise ValueError(errors)
    bad = deepcopy(bundle)
    bad["result"]["arm_id"] = "unknown"
    assert validate_bundle(bad, root=ROOT)
    artifact = json.loads((ROOT / "results/contracts/portfolio.artifact.json").read_text())
    bad = deepcopy(artifact)
    bad["payload_sha256"] = "0" * 64
    assert validate(bad, "artifact", root=ROOT)
    bad["payload_path"] = "../escape.json"
    assert validate(bad, "artifact", root=ROOT)
    schema = json.loads((ROOT / "schemas/flex.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for name in ("asset", "envelope", "portfolio", "request", "schedule", "delivery"):
        validator.validate(json.loads((ROOT / f"examples/{name}.json").read_text()))
    bad = json.loads((ROOT / "examples/envelope.json").read_text())
    bad["units"]["power"] = "W"
    assert list(validator.iter_errors(bad))
    p = json.loads((ROOT / "examples/portfolio.json").read_text())
    assert compose(p["envelopes"], p["uncertainty"]) == p
    receipt = {"FND01_envelopes": count, "linked_bundle": "PASS", "tamper_rejections": 4,
               "domain_record_schemas": 6, "portable_composition": "PASS",
               "dependency_use": "Existing read-only environment; bytecode writes disabled, no installation"}
    write_json(ROOT / "docs/results/2026/11-04/contracts.json", receipt)
    print(json.dumps(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--contracts-repo", type=Path, required=True)
    check(p.parse_args().contracts_repo)
