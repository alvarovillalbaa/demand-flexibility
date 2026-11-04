"""T2: file-only consumer abuse fixtures in an owned temporary directory."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("en05_consumer", ROOT / "scripts/consume.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class Consumer(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="en05-consumer-")
        self.addCleanup(self.directory.cleanup)
        self.parent = Path(self.directory.name)
        self.root = self.parent / "allowed"
        self.root.mkdir()
        data = (ROOT / "examples/portfolio.json").read_bytes()
        (self.root / "portfolio.json").write_bytes(data)
        self.artifact = json.loads((ROOT / "results/contracts/portfolio.artifact.json").read_text())
        self.artifact.update(payload_path="portfolio.json", payload_sha256=hashlib.sha256(data).hexdigest())
        self.write(self.artifact)

    def write(self, record):
        (self.root / "artifact.json").write_text(json.dumps(record))

    def test_confined_payload_accepted_without_dispatch_authority(self):
        result = MODULE.consume(self.root, Path("artifact.json"))
        self.assertEqual(result["assets"], 4)
        self.assertFalse(result["physical_dispatch_authorized"])

    def test_tampered_hash_and_unknown_version_rejected(self):
        for key, value in (("payload_sha256", "0" * 64), ("schema_version", "99.0.0")):
            record = {**self.artifact, key: value}
            self.write(record)
            with self.subTest(key=key), self.assertRaises(ValueError):
                MODULE.consume(self.root, Path("artifact.json"))

    def test_payload_traversal_symlink_and_artifact_escape_rejected(self):
        (self.parent / "outside.json").write_text("{}")
        (self.root / "link.json").symlink_to(self.parent / "outside.json")
        for path in ("../outside.json", "link.json", str(self.parent / "outside.json")):
            self.write({**self.artifact, "payload_path": path})
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "outside allowed root"):
                MODULE.consume(self.root, Path("artifact.json"))
        with self.assertRaisesRegex(ValueError, "outside allowed root"):
            MODULE.consume(self.root, Path("../outside.json"))
