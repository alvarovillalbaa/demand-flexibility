"""Minimal file-only EN-03-style consumer; no downstream repository mutation."""
import argparse
import hashlib
import json
from pathlib import Path
from demand_flexibility import compose


def consume(root, artifact_path):
    root = root.resolve()
    path = (root / artifact_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("artifact outside allowed root")
    record = json.loads(path.read_text())
    if record["schema_version"] != "0.1.0" or record["project_id"] != "EN-05" or record["artifact_type"] != "FlexPortfolio":
        raise ValueError("unsupported artifact")
    if record["units"]["power"] != "kW" or record["units"]["energy"] != "kWh":
        raise ValueError("unit mismatch")
    payload = (root / record["payload_path"]).resolve()
    if not payload.is_relative_to(root):
        raise ValueError("payload outside allowed root")
    content = payload.read_bytes()
    if hashlib.sha256(content).hexdigest() != record["payload_sha256"]:
        raise ValueError("payload digest mismatch")
    p = json.loads(content)
    if compose(p["envelopes"], p["uncertainty"]) != p:
        raise ValueError("portfolio changed")
    return {"accepted_artifact_id": record["artifact_id"], "payload_sha256": record["payload_sha256"],
            "assets": len(p["envelopes"]), "control_ownership": "unique", "physical_dispatch_authorized": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--artifact", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(consume(args.root, args.artifact)))
