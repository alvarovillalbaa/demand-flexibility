"""Capture/replay FND-01 byte bindings only; never execute a numerical study."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys


HELPER = Path(__file__).resolve()
STAGE = HELPER.parents[4] / "successors/causal-thermal-admission-v1"
VERSION = "en05-causal-thermal-contract-check/1.0.0"
INPUTS = {"freeze": "freeze.json", "study": "results/study.json.gz",
          "independent": "results/independent.json", "source_contract": "source-contract.json",
          "matrix": "matrix.json", "protocol": "protocol.json"}
ARTIFACT = STAGE / "results/study.artifact.json"
REPORT = STAGE / "results/contract-validation.json"
LOADED_SHA256 = hashlib.sha256(HELPER.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    require(path.is_file() and not path.is_symlink(), "regular bound file required: " + path.name)
    require(path.stat().st_size <= 50 * 1024 * 1024, "bound file exceeds50MiB: " + path.name)
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def envelope(pins, created_at):
    return {"schema_version": "0.1.0", "artifact_id": "EN-05:" + pins["study"],
        "project_id": "EN-05", "artifact_type": "CausalThermalAdmissionStudyGzip",
        "producer_version": "en05-causal-thermal-study/1.0.0", "payload_path": "study.json.gz",
        "payload_sha256": pins["study"], "payload_schema": "en05-causal-thermal-study/1.0.0",
        "evidence_class": "synthetic_fixture",
        "units": {"power": "kW", "temperature": "degC", "time": "h"},
        "provenance": {"created_at": created_at, "producer_revision": pins["freeze"],
            "source_refs": [INPUTS[key] + " SHA256 " + pins[key] for key in INPUTS],
            "parent_artifact_ids": []},
        "limitations": [
            "The payload digest covers raw compressed study.json.gz bytes. This helper does not decompress, replay or numerically validate the study.",
            "Freeze, study, independent-report, source-contract, matrix and protocol raw digests are checked separately against caller-supplied pins. FND-01 itself verifies the primary payload locator, not digest-only source_refs.",
            "The thirteen-parent-file closure and physical/control identities are checked separately by the sealed study driver and independent checker; this helper does not traverse or admit that closure.",
            "The registered variants are alternative contracts for one hypothetical physical control, not additive scalar capacity. This envelope grants neither domain admission nor actuator authority.",
            "Authored numerical certificates do not establish physical equipment validation, statistical availability, empirical confirmation, finite execution, energy savings or optimality.",
            "Hashes do not authenticate authorship, data rights, registration chronology or trusted storage-owner rewrites. No installation or source-export proof is supplied."]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--contracts-repo", type=Path, required=True)
    for key in INPUTS:
        parser.add_argument("--" + key.replace("_", "-") + "-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        require(sha(HELPER) == LOADED_SHA256, "loaded helper source drift")
        pins = {key: getattr(args, key + "_sha256") for key in INPUTS}
        for key, relative in INPUTS.items():
            require(re.fullmatch(r"[0-9a-f]{64}", pins[key]) is not None, "external raw SHA256 required: " + key)
            path = STAGE / relative
            require(path.resolve(strict=True).is_relative_to(STAGE.resolve(strict=True)), "bound file escapes stage")
            require(sha(path) == pins[key], "external raw digest mismatch: " + relative)
        if args.capture:
            require(not ARTIFACT.exists() and not REPORT.exists(), "immutable contract result already exists")
            created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        else:
            require(ARTIFACT.is_file() and REPORT.is_file(), "first contract capture missing")
            created_at = json.loads(ARTIFACT.read_bytes())["provenance"]["created_at"]
        repository = args.contracts_repo.resolve(strict=True)
        sys.path.insert(0, str(repository / "src"))
        import research_contracts
        from research_contracts import validate
        import research_contracts.validator as validator
        require(Path(research_contracts.__file__).resolve().is_relative_to(repository / "src"),
                "validator did not load from supplied contracts repository")
        artifact = envelope(pins, created_at)
        errors = validate(artifact, "artifact", root=ARTIFACT.parent)
        require(not errors, "FND artifact validation failed: " + json.dumps(errors))
        refusals = {}
        for name, field, value in (("wrong_digest", "payload_sha256", "0" * 64),
                ("traversal", "payload_path", "../freeze.json"),
                ("missing_file", "payload_path", "__missing_causal_thermal_payload__.bin")):
            if name == "missing_file":
                require(not (ARTIFACT.parent / value).exists(), "missing-file probe path unexpectedly exists")
            bad = deepcopy(artifact)
            bad[field] = value
            rejected = validate(bad, "artifact", root=ARTIFACT.parent)
            require(bool(rejected), "FND tamper unexpectedly accepted: " + name)
            refusals[name] = sorted({error["code"] for error in rejected})
        artifact_bytes = encode(artifact)
        report = {"schema": VERSION, "status": "PASS_ENVELOPE_INTEGRITY",
            "raw_file_bindings": {INPUTS[key]: pins[key] for key in INPUTS},
            "artifact_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "helper_sha256": LOADED_SHA256, "FND_version": research_contracts.__version__,
            "FND_validator_source_sha256": sha(Path(validator.__file__)),
            "jsonschema_version": version("jsonschema"), "referencing_version": version("referencing"),
            "artifact_envelopes": 1, "tamper_refusals": refusals,
            "existing_environment_read_only": True, "fresh_installation": False,
            "numerical_study_executed_by_helper": False, "parent_closure_checked_by_helper": False,
            "physical_validation": False,
            "scope": "Six raw file pins, one ordinary FND-01 envelope and three malformed-reference/digest refusals only. Parent closure and numerical acceptance are established separately by the sealed driver and independent checker."}
        report_bytes = encode(report)
        if args.capture:
            with ARTIFACT.open("xb") as stream:
                stream.write(artifact_bytes)
            with REPORT.open("xb") as stream:
                stream.write(report_bytes)
        else:
            require(ARTIFACT.read_bytes() == artifact_bytes, "artifact replay bytes differ")
            require(REPORT.read_bytes() == report_bytes, "contract-check replay bytes differ")
        print(json.dumps({"status": report["status"], "mode": "capture" if args.capture else "check",
            "artifact_sha256": report["artifact_sha256"],
            "report_sha256": hashlib.sha256(report_bytes).hexdigest(), "tamper_refusals": len(refusals)}, sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "class": type(exc).__name__, "reason": str(exc)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
