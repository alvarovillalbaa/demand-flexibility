"""Source-sealed, data-only thermal-admission study and exact gzip replay.

Import and --self-test read no registered matrix and execute no plant model.
The 72 cases are alternative information/observation contracts for one asset,
not simultaneous offers. No finite execution or energy comparison is produced.
"""

import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import types
import zlib


HERE = Path(__file__).resolve().parent
STUDY_ID = "EN05-causal-thermal-admission-v1"
SCHEMA = "en05-causal-thermal-study/1.0.0"
MODEL_FILE = "admission.py"
MANDATORY = (MODEL_FILE, "tests/test_admission.py", "study.py", "independent_check.py",
             "source-contract.json", "matrix.json", "protocol.json", "reference.md", "README.md")
PARENT_STAGE = "successors/causal-zone-envelope-v1"
PARENT_IDS = tuple("heating-" + regime + "-" + uncertainty
                   for regime in ("mild", "cold", "warm") for uncertainty in ("nominal", "box"))
MODES = ("observe_current", "commit_event_heat", "commit_all_heat")
EPSILONS = ("0", "0.0199", "0.02", "0.05")
CASE_STATUSES = {"certified_bracket", "standby_feasible", "full_cap_infeasible",
                 "numerically_unresolved", "search_budget_exhausted"}
IDENTITY = {"physical_asset_id": "t2-heating-plant-001",
            "control_variable": "heat-pump-and-thermal-store",
            "control_owner": "EN-04-thermal-exchange"}
MAX_BYTES = 50 * 1024 * 1024
MAX_SOURCE_BYTES = 64 * 1024 * 1024
REFERENCE_ZLIB = "1.2.12"
RESULT_PATH = HERE / "results/study.json.gz"
LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _pairs(rows):
    value = {}
    for key, item in rows:
        require(key not in value, "duplicate JSON key: " + key)
        value[key] = item
    return value


def strict_json(raw):
    def constant(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=constant)


def serialize(value):
    raw = canonical(value) + b"\n"
    require(len(raw) <= MAX_BYTES, "decoded study exceeds byte budget")
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0, compresslevel=9) as output:
        output.write(raw)
    return stream.getvalue()


def decode(raw, maximum=MAX_BYTES):
    require(len(raw) <= MAX_BYTES, "compressed input exceeds byte budget")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as source:
        decoded = source.read(maximum + 1)
    require(len(decoded) <= maximum, "decoded input exceeds byte budget")
    return strict_json(decoded)


def confined_file(root, relative, maximum=MAX_BYTES):
    require(isinstance(relative, str) and relative and "\\" not in relative,
            "relative file name required")
    name = Path(relative)
    require(not name.is_absolute() and all(part not in {".", ".."} for part in name.parts),
            "file path escapes explicit root")
    current = root
    for part in name.parts:
        current = current / part
        require(not current.is_symlink(), "symlink file path refused: " + relative)
    require(current.is_file() and current.resolve().is_relative_to(root.resolve()),
            "required confined regular file: " + relative)
    require(current.stat().st_size <= maximum, "file exceeds byte budget: " + relative)
    return current.read_bytes()


def verify_freeze(expected):
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected),
            "external raw freeze SHA256 required")
    raw = confined_file(HERE, "freeze.json")
    require(sha(raw) == expected, "external freeze digest mismatch")
    freeze = strict_json(raw)
    require(freeze.get("study_id") == STUDY_ID, "unsupported frozen study")
    files = freeze.get("files")
    require(isinstance(files, dict) and set(files) == set(MANDATORY),
            "complete exact nine-file freeze required")
    verified = {}
    for name in MANDATORY:
        raw = confined_file(HERE, name)
        require(sha(raw) == files[name], "frozen source/input drift: " + name)
        verified[name] = raw
    require(sha(verified["study.py"]) == LOADED_SHA256, "loaded driver source drift")
    return files, verified


def source_inputs(source_root, contract):
    """Read only explicit raw-pinned parent files; never import parent code."""
    root = Path(source_root)
    require(not root.is_symlink() and root.is_dir(), "explicit regular source root required")
    root = root.resolve()
    require(contract.get("schema") == "en05-causal-thermal-source-contract/1.0.0"
            and contract.get("source_stage") == PARENT_STAGE, "unsupported source contract")
    require(all(contract.get(k) == v for k, v in IDENTITY.items()), "physical/control identity mismatch")
    require(contract.get("admission_owner") == "EN-05-causal-thermal-admission"
            and contract.get("control_authority") == "none", "unsupported admission authority")
    pins = contract.get("parent_files_sha256")
    require(isinstance(pins, dict) and len(pins) == 13, "complete thirteen-file parent closure required")
    verified = {}
    total = 0
    for name, expected in sorted(pins.items()):
        require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "invalid parent raw SHA256")
        raw = confined_file(root, name)
        total += len(raw)
        require(total <= MAX_SOURCE_BYTES, "parent closure exceeds byte budget")
        require(sha(raw) == expected, "parent raw digest mismatch: " + name)
        verified[name] = raw
    fixed = {"card_path": PARENT_STAGE + "/card.json", "matrix_path": PARENT_STAGE + "/matrix.json",
             "protocol_path": PARENT_STAGE + "/protocol.json", "study_path": PARENT_STAGE + "/results/study.json.gz",
             "independent_path": PARENT_STAGE + "/results/independent.json"}
    require(all(contract.get(k) == v and v in verified for k, v in fixed.items()),
            "parent role/path mismatch")
    identity_path = contract.get("identity_source_path")
    require(identity_path in verified, "pinned legacy identity source required")
    freeze_name = PARENT_STAGE + "/freeze.json"
    require(contract.get("freeze_path") == freeze_name and freeze_name in verified, "pinned parent freeze required")
    parent_freeze = strict_json(verified[freeze_name])
    parent_files = parent_freeze.get("files")
    require(isinstance(parent_files, dict) and len(parent_files) == 9, "complete parent source freeze required")
    expected_names = {PARENT_STAGE + "/" + name for name in parent_files}
    expected_names |= {freeze_name, fixed["study_path"], fixed["independent_path"], identity_path}
    require(set(verified) == expected_names, "parent file closure differs from declared freeze")
    require(all(pins[PARENT_STAGE + "/" + name] == digest for name, digest in parent_files.items()),
            "parent source pins disagree with parent freeze")
    card = strict_json(verified[fixed["card_path"]])
    matrix = strict_json(verified[fixed["matrix_path"]])
    protocol = strict_json(verified[fixed["protocol_path"]])
    study = decode(verified[fixed["study_path"]])
    identity = strict_json(verified[identity_path])
    require(matrix.get("study_id") == protocol.get("study_id") == study.get("study_id")
            == "EN04-causal-zone-envelope-v1", "parent study identity mismatch")
    require(matrix.get("card_sha256") == pins[fixed["card_path"]], "parent matrix/card mismatch")
    require(study.get("source_freeze_sha256") == pins[freeze_name], "parent study/freeze mismatch")
    require(contract.get("parent_card_canonical_sha256") == sha(canonical(card)), "parent canonical card mismatch")
    cases = matrix.get("cases")
    require(isinstance(cases, list) and [c.get("case_id") for c in cases] == list(PARENT_IDS),
            "complete ordered six-case parent matrix required")
    registered = contract.get("registered_parent_cases")
    require(isinstance(registered, list) and len(registered) == 6, "six declared parent identities required")
    for case, declared in zip(cases, registered):
        require(declared == {k: case[k] for k in ("case_id", "origin_start_utc", "source_scenario_id", "uncertainty_id")},
                "parent case/origin declaration mismatch")
    forcing_pins = contract.get("parent_forcing_sha256")
    require(isinstance(forcing_pins, dict) and set(forcing_pins) == set(PARENT_IDS), "six forcing pins required")
    require(all(forcing_pins[c["case_id"]] == sha(canonical(c["forcing"])) for c in cases),
            "parent canonical forcing mismatch")
    analyses = study.get("case_analyses")
    require(isinstance(analyses, list) and [a.get("case_id") for a in analyses] == list(PARENT_IDS),
            "complete ordered six-case parent analyses required")
    identities = identity.get("cases")
    require(isinstance(identities, list) and identities, "legacy case identity rows required")
    require(all(all(c.get(k) == v for k, v in IDENTITY.items()) for c in identities),
            "legacy physical/control identity mismatch")
    return card, {c["case_id"]: c for c in cases}, {a["case_id"]: a for a in analyses}


def matrix_shape(contract_raw, matrix, protocol, parent_cases):
    require(matrix.get("schema") == "en05-causal-thermal-matrix/1.0.0"
            and protocol.get("schema") == "en05-causal-thermal-protocol/1.0.0"
            and matrix.get("study_id") == protocol.get("study_id") == STUDY_ID, "study identity mismatch")
    require(matrix.get("source_contract_sha256") == protocol.get("source_contract_sha256") == sha(contract_raw),
            "matrix/protocol/source-contract raw mismatch")
    require(protocol.get("scheduled_case_attempts") == 72 and protocol.get("steps") == 192,
            "registered denominator mismatch")
    require(protocol.get("modes") == list(MODES) and protocol.get("epsilon_c_values") == list(EPSILONS),
            "registered information/observation alternatives differ")
    require(all(protocol.get(k) == v for k, v in IDENTITY.items()), "protocol physical/control identity mismatch")
    cases = matrix.get("cases")
    expected = [(parent, mode, epsilon) for parent in PARENT_IDS for mode in MODES for epsilon in EPSILONS]
    require(isinstance(cases, list) and len(cases) == len(expected), "complete 72-case matrix required")
    for row, (parent, mode, epsilon) in zip(cases, expected):
        require(row.get("case_id") == parent + ":" + mode + ":eps" + epsilon
                and row.get("parent_case_id") == parent and row.get("mode") == mode
                and row.get("epsilon_c") == epsilon, "ordered case identity mismatch")
        require(all(row.get(k) == IDENTITY[k] for k in ("physical_asset_id", "control_variable")),
                "alternative physical/control identity mismatch")
        require(parent in parent_cases, "missing parent forcing case")
        forcing = parent_cases[parent].get("forcing")
        require(isinstance(forcing, dict) and forcing.get("case_id") == parent
                and isinstance(forcing.get("rows"), list) and len(forcing["rows"]) == 192,
                "matching complete parent forcing required")
    return cases


def _load_core(raw):
    name = "_en05_causal_thermal_sealed_" + sha(raw)[:16]
    module = types.ModuleType(name)
    module.__file__ = str(HERE / MODEL_FILE)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def _error(exc):
    return {"class": type(exc).__name__, "reason": str(exc)}


def _number(value):
    require(isinstance(value, str), "decimal string required")
    number = Decimal(value)
    require(number.is_finite(), "finite decimal required")
    return number


def parent_parity(analyses, parent_analyses):
    rows = []
    for row in analyses:
        if row["mode"] != "observe_current" or row["epsilon_c"] != "0":
            continue
        expected = parent_analyses[row["parent_case_id"]]
        check = {"case_id": row["case_id"], "parent_case_id": row["parent_case_id"],
                 "status": "unavailable", "expected_status": expected["status"]}
        if row["status"] == "error":
            check["reason"] = "case_analysis_failed"
        else:
            try:
                a, b = row["result"], expected["result"]
                differences = []
                if a["status"] != expected["status"] or b["status"] != expected["status"]:
                    differences.append("status")
                for key in ("cap_lower_kw", "cap_upper_kw"):
                    check["expected_" + key] = b[key]
                    check["actual_" + key] = a[key]
                    if (a[key] is None) != (b[key] is None) or (a[key] is not None and _number(a[key]) != _number(b[key])):
                        differences.append(key)
                check.update(status="mismatch" if differences else "matched", actual_status=a["status"])
                if differences:
                    check["error"] = {"class": "ParentParityMismatch", "reason": ",".join(differences)}
            except Exception as exc:
                check.update(status="mismatch", error=_error(exc))
        rows.append(check)
    require(len(rows) == 6, "six parent parity slots required")
    return {"scheduled": 6, "status_counts": dict(sorted(Counter(r["status"] for r in rows).items())),
            "comparison": "Exact classification and Decimal-valued cap endpoints; no tolerance or kernel-width relaxation. Independent reconstruction checks interval enclosures.",
            "rows": rows}


def build_study(core, card, parent_cases, parent_analyses, matrix, contract, files, freeze_sha256, input_hashes):
    """The complete driver pipeline also accepts purely authored mock cores."""
    analyses = []
    for case in matrix["cases"]:
        row = deepcopy(case)
        forcing = parent_cases[case["parent_case_id"]]["forcing"]
        row["forcing_sha256"] = sha(canonical(forcing))
        result = None
        try:
            result = core.minimum_cap(card, forcing, case["mode"], case["epsilon_c"])
            require(isinstance(result, dict) and result.get("status") in CASE_STATUSES,
                    "unknown core minimum-cap status")
            require(result.get("case_id") == case["parent_case_id"] and result.get("mode") == case["mode"]
                    and _number(result.get("epsilon_c")) == _number(case["epsilon_c"]),
                    "core result/request identity mismatch")
            row.update(status=result["status"], result=result)
        except Exception as exc:
            row.update(status="error", error=_error(exc), result=result)
        analyses.append(row)
    require(len(analyses) == 72, "complete output denominator required")
    parity = parent_parity(analyses, parent_analyses)
    counts = dict(sorted(Counter(r["status"] for r in analyses).items()))
    unresolved = any(r["status"] in {"error", "numerically_unresolved", "search_budget_exhausted"} for r in analyses)
    unresolved |= parity["status_counts"].get("matched", 0) != 6
    status = ("retained_errors_or_numerically_unresolved" if unresolved else
              "complete_with_certified_infeasible_cases" if counts.get("full_cap_infeasible", 0) else "complete_supported")
    return {"schema": SCHEMA, "study_id": STUDY_ID, "status": status,
            "source_freeze_sha256": freeze_sha256, "source_files_sha256": files,
            "input_raw_sha256": input_hashes, "parent_files_sha256": contract["parent_files_sha256"],
            "physical_asset_id": IDENTITY["physical_asset_id"], "control_variable": IDENTITY["control_variable"],
            "control_owner": IDENTITY["control_owner"], "admission_owner": "EN-05-causal-thermal-admission",
            "scheduled_case_attempts": 72, "attempted_cases": len(analyses), "core_minimum_cap_calls": len(analyses),
            "case_status_counts": counts, "case_analyses": analyses, "parent_parity": parity,
            "alternative_semantics": "All 72 variants are alternative contracts for one physical control; they cannot be aggregated or sold as independent scalar power bids.",
            "serialization": {"codec": "gzip", "compresslevel": 9, "mtime": 0, "filename": "", "reference_zlib_runtime": REFERENCE_ZLIB},
            "evidence_class": "authored_software_sensitivity", "empirical_validation": False,
            "independent_measured_units": 0, "control_authority": "none",
            "finite_execution_claim": False, "energy_comparison_claim": False}


def self_test():
    """Authored mock tests only; no registered matrix or actual core import."""
    contract = {"fixture": "authored_driver_only", "parent_files_sha256": {}}
    contract_raw = canonical(contract)
    parent_cases = {n: {"case_id": n, "source_scenario_id": n.rsplit("-", 1)[0],
                       "uncertainty_id": n.rsplit("-", 1)[1], "origin_start_utc": "2030-01-01T00:00:00Z",
                       "forcing": {"case_id": n, "rows": [{} for _ in range(192)]}} for n in PARENT_IDS}
    parents = {n: {"status": "certified_bracket", "result": {"status": "certified_bracket", "cap_lower_kw": "1", "cap_upper_kw": "1.00001"}} for n in PARENT_IDS}
    cases = [{"case_id": n + ":" + mode + ":eps" + epsilon, "parent_case_id": n,
              "mode": mode, "epsilon_c": epsilon, "physical_asset_id": IDENTITY["physical_asset_id"],
              "control_variable": IDENTITY["control_variable"]} for n in PARENT_IDS for mode in MODES for epsilon in EPSILONS]
    matrix = {"schema": "en05-causal-thermal-matrix/1.0.0", "study_id": STUDY_ID,
              "source_contract_sha256": sha(contract_raw), "cases": cases}
    protocol = {"schema": "en05-causal-thermal-protocol/1.0.0", "study_id": STUDY_ID,
                "source_contract_sha256": sha(contract_raw), "scheduled_case_attempts": 72, "steps": 192,
                "modes": list(MODES), "epsilon_c_values": list(EPSILONS), **IDENTITY}

    class MockCore:
        special = "normal"

        def minimum_cap(self, card, forcing, mode, epsilon):
            selected = forcing["case_id"] == PARENT_IDS[0] and mode == MODES[1] and epsilon == EPSILONS[0]
            if selected and self.special == "error":
                raise ValueError("retained authored failure")
            status = self.special if selected and self.special in CASE_STATUSES else "certified_bracket"
            return {"status": status, "case_id": forcing["case_id"], "mode": mode,
                    "epsilon_c": epsilon, "cap_lower_kw": "1", "cap_upper_kw": "1.00001",
                    "fixture_only": True, "baseline_kernel": {"inner": [None], "outer": [None]},
                    "capped_kernel": None, "lower_kernel": None, "cap_tests": [{"kept": True}]}

    checks = 0
    data = {"fixture": ["exact strings", 2, False, None]}
    raw = serialize(data)
    assert decode(raw) == data and raw == serialize(data)
    assert raw[3] == 0 and raw[4:8] == b"\0" * 4 and raw[9] == 255
    checks += 1
    for bad in (b'{"a":1,"a":2}', b'{"a":NaN}'):
        try:
            strict_json(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("malformed JSON accepted")
    checks += 1
    try:
        decode(raw, maximum=1)
    except ValueError:
        pass
    else:
        raise AssertionError("decoded budget ignored")
    checks += 1
    matrix_shape(contract_raw, matrix, protocol, parent_cases)
    checks += 1
    core = MockCore()
    def build(m=matrix, p=parents):
        return build_study(core, {}, parent_cases, p, m, contract, {}, "0" * 64, {})
    normal = build()
    assert normal["status"] == "complete_supported" and normal["attempted_cases"] == 72
    assert normal["parent_parity"]["status_counts"] == {"matched": 6}
    assert len(normal["case_analyses"][0]["result"]["cap_tests"]) == 1
    checks += 1
    for special in ("full_cap_infeasible", "numerically_unresolved", "search_budget_exhausted", "error"):
        core.special = special
        result = build()
        expected = "complete_with_certified_infeasible_cases" if special == "full_cap_infeasible" else "retained_errors_or_numerically_unresolved"
        assert result["status"] == expected and len(result["case_analyses"]) == 72
        assert result["case_status_counts"][special] == 1
        checks += 1
    core.special = "normal"
    changed = deepcopy(parents)
    changed[PARENT_IDS[0]]["result"]["cap_upper_kw"] = "1.000010000000000000000000000000000000000000000000000000000001"
    mismatch = build(p=changed)
    assert mismatch["status"] == "retained_errors_or_numerically_unresolved"
    assert mismatch["parent_parity"]["status_counts"] == {"matched": 5, "mismatch": 1}
    checks += 1
    for mutation in ("duplicate", "wrong_contract", "wrong_owner"):
        bad = deepcopy(matrix)
        if mutation == "duplicate": bad["cases"][1] = deepcopy(bad["cases"][0])
        if mutation == "wrong_contract": bad["source_contract_sha256"] = "f" * 64
        if mutation == "wrong_owner": bad["cases"][0]["physical_asset_id"] = "foreign-asset"
        try:
            matrix_shape(contract_raw, bad, protocol, parent_cases)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid matrix accepted: " + mutation)
    checks += 1
    with tempfile.TemporaryDirectory(prefix="en05-driver-authored-") as folder:
        root = Path(folder).resolve()
        (root / "small.json").write_bytes(b"{}")
        (root / "link.json").symlink_to(root / "small.json")
        assert confined_file(root, "small.json") == b"{}"
        for bad in ("../small.json", "link.json"):
            try:
                confined_file(root, bad)
            except ValueError:
                pass
            else:
                raise AssertionError("root/symlink refusal missing")
        checks += 1
        fixture_card = canonical({"authored_data_only": True})
        fixture_files = {"card.json": fixture_card,
                         "matrix.json": canonical({"study_id": "EN04-causal-zone-envelope-v1",
                             "card_sha256": sha(fixture_card), "cases": list(parent_cases.values())}),
                         "protocol.json": canonical({"study_id": "EN04-causal-zone-envelope-v1"})}
        for name in ("README.md", "reference.md", "causal_zone.py", "study.py", "independent_check.py", "tests/test_causal_zone.py"):
            fixture_files[name] = b"inert authored data, never executed\n"
        fixture_freeze = canonical({"files": {n: sha(b) for n, b in fixture_files.items()}})
        parent_raw = {PARENT_STAGE + "/" + n: b for n, b in fixture_files.items()}
        parent_raw[PARENT_STAGE + "/freeze.json"] = fixture_freeze
        parent_raw[PARENT_STAGE + "/results/study.json.gz"] = serialize({
            "study_id": "EN04-causal-zone-envelope-v1", "source_freeze_sha256": sha(fixture_freeze),
            "case_analyses": [{"case_id": n, **parents[n]} for n in PARENT_IDS]})
        parent_raw[PARENT_STAGE + "/results/independent.json"] = b"{}"
        identity_path = "successors/thermal-response-exchange-v1/results/producer.json"
        parent_raw[identity_path] = canonical({"cases": [IDENTITY]})
        fixture_contract = {"schema": "en05-causal-thermal-source-contract/1.0.0", "source_stage": PARENT_STAGE,
            "parent_files_sha256": {n: sha(b) for n, b in parent_raw.items()}, **IDENTITY,
            "admission_owner": "EN-05-causal-thermal-admission", "control_authority": "none",
            "card_path": PARENT_STAGE + "/card.json", "matrix_path": PARENT_STAGE + "/matrix.json",
            "protocol_path": PARENT_STAGE + "/protocol.json", "freeze_path": PARENT_STAGE + "/freeze.json",
            "study_path": PARENT_STAGE + "/results/study.json.gz", "independent_path": PARENT_STAGE + "/results/independent.json",
            "identity_source_path": identity_path, "parent_card_canonical_sha256": sha(fixture_card),
            "parent_forcing_sha256": {n: sha(canonical(c["forcing"])) for n, c in parent_cases.items()},
            "registered_parent_cases": [{k: c[k] for k in ("case_id", "origin_start_utc", "source_scenario_id", "uncertainty_id")} for c in parent_cases.values()]}
        for name, value in parent_raw.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        loaded_card, loaded_cases, loaded_analyses = source_inputs(root, fixture_contract)
        assert loaded_card == {"authored_data_only": True} and set(loaded_cases) == set(loaded_analyses) == set(PARENT_IDS)
        checks += 1
        (root / identity_path).write_bytes(parent_raw[identity_path] + b" ")
        try:
            source_inputs(root, fixture_contract)
        except ValueError:
            pass
        else:
            raise AssertionError("parent raw payload drift accepted")
    checks += 1
    return {"status": "PASS", "authored_checks": checks, "registered_matrix_read": False,
            "model_calls": 0, "scope": "T2 mock-driver, retained denominators/parity, confinement and deterministic-gzip checks only"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            require(args.freeze_sha256 is None and args.source_root is None, "self-test uses no registered inputs")
            print(json.dumps(self_test(), sort_keys=True))
            return 0
        require(args.source_root is not None, "explicit --source-root required")
        files, verified = verify_freeze(args.freeze_sha256)
        require(not RESULT_PATH.exists() if args.capture else RESULT_PATH.is_file(),
                "first result already exists" if args.capture else "first result missing")
        contract, matrix, protocol = (strict_json(verified[n]) for n in ("source-contract.json", "matrix.json", "protocol.json"))
        card, parent_cases, parent_analyses = source_inputs(args.source_root, contract)
        matrix_shape(verified["source-contract.json"], matrix, protocol, parent_cases)
        core = _load_core(verified[MODEL_FILE])
        value = build_study(core, card, parent_cases, parent_analyses, matrix, contract, files,
                            args.freeze_sha256, {n: sha(verified[n]) for n in ("source-contract.json", "matrix.json", "protocol.json")})
        output = serialize(value)
        if args.capture:
            require(not (HERE / "results").is_symlink(), "symlink results directory refused")
            RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
            with RESULT_PATH.open("xb") as stream:
                stream.write(output)
            compressed_match = None
        else:
            first = confined_file(HERE, "results/study.json.gz")
            require(decode(first) == value, "decoded study replay differs")
            compressed_match = first == output
            if zlib.ZLIB_RUNTIME_VERSION == REFERENCE_ZLIB:
                require(compressed_match, "same-zlib compressed replay differs")
        print(json.dumps({"status": value["status"], "mode": "capture" if args.capture else "check",
                          "case_status_counts": value["case_status_counts"],
                          "parent_parity_status_counts": value["parent_parity"]["status_counts"],
                          "bytes": len(output), "sha256": sha(output), "compressed_bytes_match": compressed_match,
                          "zlib_runtime": zlib.ZLIB_RUNTIME_VERSION}, sort_keys=True))
        return 0 if value["status"].startswith("complete_") else 1
    except Exception as exc:
        print(json.dumps({"status": "driver_error", "error": _error(exc)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
