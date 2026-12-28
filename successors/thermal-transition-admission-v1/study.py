"""Exclusive input registration and source-bound admission/replay; offline."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import thermal_admission as model

HERE = Path(__file__).resolve().parent


def freeze_check():
    frozen = model.strict_json((HERE/"freeze.json").read_bytes())
    for name, expected in frozen["files"].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen admission file changed: "+name)
    model.source_contract()


def register(raw):
    contract = model.source_contract()
    value = model.strict_json(raw)
    if value["schema"] != model.SOURCE or value["source_binding"] != contract["source_binding"] or model.digest(value["protocol"]) != contract["producer_protocol_sha256"]:
        raise ValueError("unregistered producer source/protocol")
    if value["artifact_id"] != model.digest({k:v for k,v in value.items() if k != "artifact_id"}):
        raise ValueError("producer artifact identity")
    # Registration records bytes only, before numerical admission or selection.
    return {"schema":"en05-thermal-transition-input-seal/1.0.0",
            "source_contract_sha256":model.BINDING_SHA256,
            "producer_payload_file_sha256":hashlib.sha256(raw).hexdigest(),
            "producer_payload_canonical_sha256":model.digest(value),
            "producer_artifact_id":value["artifact_id"]}


def envelope(path, value):
    parent = value["producer_artifact_id"]
    return {"schema_version":"0.1.0", "artifact_id":"EN-05:"+value["admission_id"],
            "project_id":"EN-05", "artifact_type":"ThermalTransitionAdmission",
            "producer_version":model.VERSION, "payload_path":path.name,
            "payload_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "payload_schema":model.VERSION, "evidence_class":"simulated",
            "units":{"power":"kW", "electrical_energy":"kWh", "thermal_energy":"kWh_th",
                     "temperature":"degC", "flow":"kg/s", "time":"UTC"},
            "provenance":{"source_refs":["en05-thermal-transition-admission-v1"],
                          "created_at":datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                          "producer_revision":value["implementation_sha256"],
                          "parent_artifact_ids":["EN-04:"+parent] if isinstance(parent, str) else []},
            "limitations":["Independent arithmetic admission of an invented finite graph; no empirical probabilities or control authority.",
                           "Whole-path continuity, terminal states and complete site electrical supply remain required."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("seal", "run", "replay"))
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--seal", type=Path)
    parser.add_argument("--seal-sha256")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    freeze_check()
    raw = args.graph.read_bytes()  # Unavailable source refuses; no substitute.
    if args.operation == "seal":
        value = register(raw)
        model.write_new(args.out, value)
        print(json.dumps({"seal_canonical_sha256":model.digest(value),
                          "seal_file_sha256":hashlib.sha256(args.out.read_bytes()).hexdigest()}))
        return
    if args.seal is None or args.seal_sha256 is None:
        parser.error("run/replay require --seal and separately trusted --seal-sha256")
    seal = model.strict_json(args.seal.read_bytes())
    value = model.admit(raw, seal, args.seal_sha256)
    if args.operation == "replay":
        if model.canonical(model.strict_json(args.out.read_bytes())) != model.canonical(value):
            raise ValueError("admission replay differs")
    else:
        sidecar = args.out.with_name(args.out.name+".artifact.json")
        if args.out.exists() or sidecar.exists():
            raise ValueError("refusing existing admission evidence")
        model.write_new(args.out, value)
        model.write_new(sidecar, envelope(args.out, value))
    print(json.dumps({"admission_status":value["admission_status"], "counts":value["counts"],
                      "issues":value["issues"], "admission_id":value["admission_id"]}))


if __name__ == "__main__":
    main()
