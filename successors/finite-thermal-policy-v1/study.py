"""Exclusive finite-policy capture/replay; imports and self-tests run no model."""

import argparse
from collections import Counter
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import sys
import tempfile
import types
from unittest.mock import patch
import zlib


HERE = Path(__file__).resolve().parent
STUDY_ID = "EN05-finite-thermal-policy-v1"
SCHEMA = "en05-finite-thermal-policy-study/1.0.0"
MODEL_FILE = "execution.py"
MANDATORY = (MODEL_FILE, "tests/test_execution.py", "study.py", "independent_check.py",
             "source-contract.json", "matrix.json", "protocol.json", "reference.md", "README.md")
PATHS = ("center", "cold_low", "warm_high", "alternating")
ARMS = ("capped", "uncapped")
STATUSES = {"completed", "partial_unresolved", "unavailable", "execution_error"}
MAX_DECODED_BYTES = 1024 * 1024 * 1024
DECODED_TARGET_BYTES = 512 * 1024 * 1024
COMPRESSED_TARGET_BYTES = 32 * 1024 * 1024
REFERENCE_ZLIB = "1.2.12"
RESULT_PATH = HERE / "results/study.json.gz"
FAILURE_PATH = HERE / "results/capture-failure.json"
CLAIM_PATH = HERE / "results/capture-claim.json"
LOADED_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_NUMERIC = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pairs(rows):
    answer = {}
    for key, value in rows:
        require(key not in answer, "duplicate JSON key: " + key)
        answer[key] = value
    return answer


def strict_json(raw):
    def constant(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=constant)


def serialize(value, maximum=MAX_DECODED_BYTES):
    """Return full bytes or an explicitly incomplete bounded first prefix.

    On absolute exhaustion the caller records an exclusive small diagnostic,
    explicitly stating that the full trace data could not be retained.
    """
    stream = io.BytesIO()
    retained, complete = 0, True
    chunks = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False).iterencode(value)
    with gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0, compresslevel=9) as output:
        for token in chunks:
            raw = token.encode()
            if retained + len(raw) > maximum:
                complete = False
                break
            output.write(raw)
            retained += len(raw)
        if complete:
            if retained + 1 <= maximum:
                output.write(b"\n")
                retained += 1
            else:
                complete = False
    return stream.getvalue(), retained, complete


def decode(raw, maximum=MAX_DECODED_BYTES):
    require(len(raw) <= MAX_DECODED_BYTES, "compressed study exceeds absolute read budget")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as source:
        value = source.read(maximum + 1)
    require(len(value) <= maximum, "decoded study exceeds registered byte budget")
    return strict_json(value)


def pack_trace(trace):
    """Uniform row dictionaries become columns/rows without dropping any cell.

    Irregular partial rows stay verbatim, preserving missing keys versus nulls.
    """
    require(isinstance(trace, list), "core trace list required")
    if not trace:
        return {"codec": "columns/1.0.0", "columns": [], "rows": []}
    if all(isinstance(row, dict) and set(row) == set(trace[0]) for row in trace):
        columns = sorted(trace[0])
        return {"codec": "columns/1.0.0", "columns": columns,
                "rows": [[row[key] for key in columns] for row in trace]}
    return {"codec": "verbatim/1.0.0", "rows": deepcopy(trace)}


def decode_trace(trace, registry=None):
    require(isinstance(trace, dict), "encoded trace object required")
    if set(trace) == {"body_sha256"}:
        key = trace["body_sha256"]
        require(isinstance(registry, dict) and key in registry and sha(canonical(registry[key])) == key,
                "trace body reference/digest differs")
        return decode_trace(registry[key])
    if trace.get("codec") == "verbatim/1.0.0":
        require(set(trace) == {"codec", "rows"} and isinstance(trace["rows"], list), "verbatim trace shape differs")
        return deepcopy(trace["rows"])
    require(trace.get("codec") == "columns/1.0.0" and set(trace) == {"codec", "columns", "rows"},
            "unsupported trace codec")
    columns, rows = trace["columns"], trace["rows"]
    require(isinstance(columns, list) and all(isinstance(k, str) for k in columns)
            and len(columns) == len(set(columns)) and isinstance(rows, list), "trace columns differ")
    require(all(isinstance(row, list) and len(row) == len(columns) for row in rows), "trace row length differs")
    return [dict(zip(columns, deepcopy(row))) for row in rows]


def intern_trace(trace, registry):
    body = pack_trace(trace)
    key = sha(canonical(body))
    require(key not in registry or canonical(registry[key]) == canonical(body), "trace digest collision")
    registry[key] = body
    return {"body_sha256": key}


def _decimal(value):
    """Exact terminating-decimal serialization for differences of JSON strings."""
    f = Fraction(value)
    denominator, twos, fives = f.denominator, 0, 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    require(denominator == 1, "nonterminating decimal difference")
    scale = max(twos, fives)
    integer = f.numerator * 2 ** (scale - twos) * 5 ** (scale - fives)
    digits = str(abs(integer)).rjust(scale + 1, "0")
    token = digits if not scale else digits[:-scale] + "." + digits[-scale:]
    if "." in token:
        token = token.rstrip("0").rstrip(".")
    return ("-" if integer < 0 else "") + token


def differences(a, b, prefix=()):
    answer = {}
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) & set(b)):
            answer.update(differences(a[key], b[key], prefix + (key,)))
    elif isinstance(a, str) and isinstance(b, str) and _NUMERIC.fullmatch(a) and _NUMERIC.fullmatch(b):
        answer[".".join(prefix)] = _decimal(Fraction(a) - Fraction(b))
    return answer


def interval_differences(a, b, prefix=()):
    """Exact outward A-minus-B intervals, including every nested period."""
    answer = {}
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) & set(b)):
            answer.update(interval_differences(a[key], b[key], prefix + (key,)))
    elif prefix and prefix[-1].startswith("interval_"):
        require(isinstance(a, list) and isinstance(b, list) and len(a) == len(b) == 2
                and all(isinstance(v, str) and _NUMERIC.fullmatch(v) for v in a + b), "summary interval shape differs")
        alo, ahi, blo, bhi = map(Fraction, a + b)
        require(alo <= ahi and blo <= bhi, "inverted summary interval")
        answer[".".join(prefix)] = [_decimal(alo - bhi), _decimal(ahi - blo)]
    return answer


def interval_signs(values):
    return {key: "strictly_negative" if Fraction(bounds[1]) < 0 else
            "strictly_positive" if Fraction(bounds[0]) > 0 else
            "exact_zero" if bounds == ["0", "0"] else "contains_zero"
            for key, bounds in values.items()}


def error(exc):
    return {"class": type(exc).__name__, "reason": str(exc)}


def build_study(core, parents, slots, files, freeze_sha256, input_hashes, contract):
    """Retain every slot and pair; accepted strict service is a separate gate."""
    outcomes, registry = [], {}
    for slot in slots:
        parent = parents[slot["parent_case_id"]]
        source_unavailable = parent["status"] == "full_cap_infeasible"
        row = {**deepcopy(slot), "slot_id": slot["case_id"], "source_unavailable": source_unavailable,
               "mode": parent["mode"], "epsilon_c": parent["epsilon_c"]}
        result = None
        try:
            result = core.execute(deepcopy(parent), slot["path"], slot["arm"])
            require(isinstance(result, dict) and result.get("status") in STATUSES, "unknown execution status")
            require(result.get("case_id") == parent["case_id"] and result.get("mode") == parent["mode"]
                    and result.get("epsilon_c") == parent["epsilon_c"] and result.get("path") == slot["path"]
                    and result.get("arm") == slot["arm"] and result.get("source_case_sha256") == sha(canonical(parent))
                    and result.get("source_sha256") == files[MODEL_FILE]
                    and result.get("source_contract_sha256") == input_hashes["source-contract.json"],
                    "execution/source/request identity differs")
            require(all(type(result.get(key)) is bool for key in ("completion", "numeric_support", "strict_path_service")),
                    "three distinct boolean execution gates required")
            require((not result["strict_path_service"] or result["completion"] and result["numeric_support"])
                    and (not result["numeric_support"] or result["completion"])
                    and (not result["completion"] or result["status"] == "completed"),
                    "contradictory completion/support/strict-service gates")
            trace = result.get("trace")
            require(isinstance(trace, list) and len(trace) <= 192, "bounded full/prefix trace required")
            require(not source_unavailable or result["status"] == "unavailable" and not trace
                    and not any(result[k] for k in ("completion", "numeric_support", "strict_path_service")),
                    "source-negative contract cannot claim finite delivery")
            if result["status"] == "completed":
                require(result["completion"] and len(trace) == 192 and isinstance(result.get("summary"), dict),
                        "completed execution must retain full trace and summary")
            row.update(status=result["status"], result={**result, "trace": intern_trace(trace, registry)})
        except Exception as exc:
            row.update(status="driver_error", result=result, error=error(exc))
        outcomes.append(row)
    require(len(outcomes) == 576, "complete 576-slot output required")
    lookup = {(r["parent_case_id"], r["path"], r["arm"]): r for r in outcomes}
    pairs = []
    for parent_id in parents:
        for path in PATHS:
            a, b = (lookup[(parent_id, path, arm)] for arm in ARMS)
            complete = all(row["status"] == "completed" and row["result"]["completion"] for row in (a, b))
            supported = complete and all(row["result"]["numeric_support"] for row in (a, b))
            strict = supported and all(row["result"]["strict_path_service"] for row in (a, b))
            intervals = interval_differences(a["result"]["summary"], b["result"]["summary"]) if supported else None
            pairs.append({"parent_case_id": parent_id, "path": path,
                "mode": parents[parent_id]["mode"], "epsilon_c": parents[parent_id]["epsilon_c"],
                "status": "available" if supported else "unavailable", "completion_both": complete,
                "numeric_support_both": supported, "strict_service_both": strict,
                "source_unavailable": a["source_unavailable"] or b["source_unavailable"],
                "capped_minus_uncapped_summary": differences(a["result"]["summary"], b["result"]["summary"]) if supported else None,
                "capped_minus_uncapped_interval_summary": intervals,
                "interval_difference_signs": interval_signs(intervals) if supported else None,
                "comparison_scope": "Same source contract, forcing path, policy and observation order. Point differences are descriptive; interval signs are mathematical bounds, not physical savings. Numerical support is not strict delivery when strict_service_both is false."})
    require(len(pairs) == 288, "complete 288-pair output required")
    unresolved = any(row["status"] not in {"completed", "unavailable"}
        or row["status"] == "completed" and not row["result"]["numeric_support"]
        or row["status"] == "unavailable" and not row["source_unavailable"] for row in outcomes)
    return {"schema": SCHEMA, "study_id": STUDY_ID,
        "status": "retained_errors_or_numerically_unresolved" if unresolved else "complete_assessment",
        "source_freeze_sha256": freeze_sha256, "source_files_sha256": files, "input_raw_sha256": input_hashes,
        "workspace_files_sha256": contract["workspace_files_sha256"],
        "scheduled_execution_slots": 576, "retained_execution_slots": len(outcomes), "core_execute_calls": len(outcomes),
        "execution_status_counts": dict(sorted(Counter(r["status"] for r in outcomes).items())),
        "strict_service_slots": sum(r["status"] == "completed" and r["result"]["completion"]
            and r["result"]["numeric_support"] and r["result"]["strict_path_service"] for r in outcomes),
        "numeric_support_slots": sum(r["status"] == "completed" and r["result"]["numeric_support"] for r in outcomes),
        "source_unavailable_slots": sum(r["source_unavailable"] for r in outcomes),
        "execution_slots": outcomes, "trace_bodies": registry,
        "trace_body_semantics": "Content-addressed full trace bodies are interned only after every slot independently executes; no numerical field is removed.",
        "paired_analysis": {"scheduled_pairs": 288, "rows": pairs},
        "serialization": {"codec": "gzip", "compresslevel": 9, "mtime": 0, "filename": "",
            "reference_zlib_runtime": REFERENCE_ZLIB, "decoded_limit_bytes": MAX_DECODED_BYTES,
            "decoded_target_bytes": DECODED_TARGET_BYTES,
            "compressed_target_bytes": COMPRESSED_TARGET_BYTES},
        "alternative_semantics": "All source information/band/weather variants concern the same hypothetical physical control and cannot be aggregated.",
        "control_authority": "none", "physical_validation": False,
        "energy_optimization_claim": False, "numeric_support_is_strict_service": False}


def confined_file(root, name, maximum=MAX_DECODED_BYTES):
    require(isinstance(name, str) and name and "\\" not in name, "relative file required")
    relative = Path(name)
    require(not relative.is_absolute() and all(p not in {".", ".."} for p in relative.parts), "file escapes explicit root")
    current = root
    for part in relative.parts:
        current = current / part
        require(not current.is_symlink(), "symlink path refused: " + name)
    require(current.is_file() and current.resolve().is_relative_to(root.resolve()), "confined regular file required: " + name)
    require(current.stat().st_size <= maximum, "file exceeds read budget: " + name)
    return current.read_bytes()


def verify_freeze(expected):
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "external raw freeze SHA256 required")
    raw = confined_file(HERE, "freeze.json")
    require(sha(raw) == expected, "external freeze digest mismatch")
    freeze = strict_json(raw)
    require(freeze.get("study_id") == STUDY_ID and set(freeze.get("files", {})) == set(MANDATORY),
            "complete exact nine-file freeze required")
    files, verified = freeze["files"], {}
    for name in MANDATORY:
        raw = confined_file(HERE, name)
        require(sha(raw) == files[name], "frozen source/input drift: " + name)
        verified[name] = raw
    require(sha(verified["study.py"]) == LOADED_SHA256, "loaded driver source drift")
    return files, verified


def source_inputs(workspace_root, contract):
    """Validate parent certificates as data; never import their algorithms."""
    root = Path(workspace_root)
    require(root.is_dir() and not root.is_symlink(), "explicit regular workspace root required")
    root = root.resolve()
    parent_stage = "demand-flexibility/successors/causal-thermal-admission-v1"
    require(contract.get("schema") == "en05-finite-thermal-source-contract/1.0.0"
            and contract.get("study_id") == STUDY_ID and contract.get("parent_stage") == parent_stage,
            "unsupported source contract")
    identity = {"physical_asset_id": "t2-heating-plant-001", "control_variable": "heat-pump-and-thermal-store",
                "control_owner": "EN-04-thermal-exchange", "control_authority": "none"}
    require(all(contract.get(k) == v for k, v in identity.items()), "source physical/control identity differs")
    pins = contract.get("workspace_files_sha256")
    require(isinstance(pins, dict) and len(pins) == 25, "complete twenty-five-file parent closure required")
    verified, total = {}, 0
    for name, expected in sorted(pins.items()):
        require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "invalid source raw SHA256")
        raw = confined_file(root, name)
        total += len(raw)
        require(total <= 128 * 1024 * 1024, "parent raw closure exceeds byte budget")
        require(sha(raw) == expected, "source raw digest mismatch: " + name)
        verified[name] = raw
    roles = {"parent_freeze_path": parent_stage + "/freeze.json", "parent_study_path": parent_stage + "/results/study.json.gz",
             "parent_independent_path": parent_stage + "/results/independent.json",
             "parent_source_contract_path": parent_stage + "/source-contract.json"}
    require(all(contract.get(k) == v and v in verified for k, v in roles.items()), "parent path/role differs")
    freeze = strict_json(verified[roles["parent_freeze_path"]])
    inherited = strict_json(verified[roles["parent_source_contract_path"]])
    expected_files = {parent_stage + "/" + n: h for n, h in freeze["files"].items()}
    expected_files.update({v: pins[v] for k, v in roles.items() if k != "parent_source_contract_path"})
    expected_files.update({"thermal-efficiency/" + n: h for n, h in inherited["parent_files_sha256"].items()})
    require(len(freeze["files"]) == 9 and expected_files == pins, "parent/transitive closure differs")
    require(pins[parent_stage + "/admission.py"] == contract["source_core_sha256"], "source core pin differs")
    parent = decode(verified[roles["parent_study_path"]])
    independent = strict_json(verified[roles["parent_independent_path"]])
    require(parent.get("study_id") == "EN05-causal-thermal-admission-v1"
            and parent.get("status") == "complete_with_certified_infeasible_cases"
            and parent.get("source_freeze_sha256") == pins[roles["parent_freeze_path"]], "parent study gate/binding differs")
    require(independent.get("status") == "passed" and independent.get("errors") == []
            and independent.get("all_primary_decisions_resolved") is True, "parent independent gate differs")
    rows, registered = parent.get("case_analyses"), contract.get("registered_case_sha256")
    require(isinstance(rows, list) and len(rows) == 72 and isinstance(registered, dict) and len(registered) == 72,
            "complete parent case/digest denominator required")
    require(len({r["case_id"] for r in rows}) == 72 and {r["case_id"] for r in rows} == set(registered), "parent case identities differ")
    for row in rows:
        require(sha(canonical(row)) == registered[row["case_id"]], "parent full-wrapper digest differs")
        require(row["status"] == row["result"]["status"] and row["status"] in {"standby_feasible", "certified_bracket", "full_cap_infeasible"},
                "parent unresolved or contradictory classification")
        require(row["physical_asset_id"] == identity["physical_asset_id"] and row["control_variable"] == identity["control_variable"],
                "parent alternative physical/control key differs")
        require(sha(canonical(row["result"]["context"]["card"])) == contract["source_card_canonical_sha256"], "parent physical card differs")
    require(sum(r["status"] == "full_cap_infeasible" for r in rows) == 6, "six retained source-negative cases required")
    return {r["case_id"]: r for r in rows}


def matrix_shape(contract_raw, matrix, protocol, parents):
    require(matrix.get("schema") == "en05-finite-thermal-policy-matrix/1.0.0"
            and matrix.get("study_id") == protocol.get("study_id") == STUDY_ID, "study identity differs")
    require(matrix.get("source_contract_sha256") == protocol.get("source_contract_sha256") == sha(contract_raw),
            "matrix/protocol/source-contract raw binding differs")
    require(protocol.get("scheduled_execution_slots") == 576 and protocol.get("scheduled_pairs") == 288,
            "registered slot/pair denominator differs")
    require(isinstance(protocol.get("paths"), dict) and set(protocol["paths"]) == set(PATHS)
            and isinstance(protocol.get("arms"), dict) and set(protocol["arms"]) == set(ARMS),
            "registered paths/arms differ")
    slots = matrix.get("cases")
    expected = [(parent, path, arm) for parent in parents for path in PATHS for arm in ARMS]
    require(isinstance(slots, list) and len(slots) == 576 and len(parents) == 72, "complete ordered matrix required")
    for row, (parent, path, arm) in zip(slots, expected):
        require(row == {"case_id": parent + ":" + path + ":" + arm, "parent_case_id": parent, "path": path, "arm": arm},
                "ordered matrix slot identity differs")
    return slots


def _load_core(raw):
    name = "_en05_finite_thermal_sealed_" + sha(raw)[:16]
    module = types.ModuleType(name)
    module.__file__ = str(HERE / MODEL_FILE)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def acquire_capture(directory, metadata):
    """Atomic ownership precedes any registered execution and is never erased."""
    require(not directory.is_symlink(), "symlink results directory refused")
    directory.mkdir(parents=True, exist_ok=True)
    claim = directory / "capture-claim.json"
    with claim.open("xb") as stream:
        stream.write(canonical(metadata) + b"\n")
    return claim


def self_test():
    """Authored mocks only: no registered matrix, parent intake or model call."""
    parents = {"authored-" + str(i).zfill(2): {"case_id": "authored-" + str(i).zfill(2),
        "status": "full_cap_infeasible" if i >= 66 else "certified_bracket",
        "mode": "observe_current", "epsilon_c": "0"} for i in range(72)}
    slots = [{"case_id": p + ":" + path + ":" + arm, "parent_case_id": p, "path": path, "arm": arm}
             for p in parents for path in PATHS for arm in ARMS]
    files, hashes = {MODEL_FILE: "0" * 64}, {"source-contract.json": "1" * 64}
    contract = {"workspace_files_sha256": {}}
    full = [{"index": i, "point_electrical_kw": "1", "interval_electrical_kw": ["1", "1"],
             "negative_integer": -1, "explicit_null": None} for i in range(192)]

    class Mock:
        mode = "normal"
        calls = 0

        def execute(self, parent, path, arm):
            self.calls += 1
            result = {"case_id": parent["case_id"], "mode": parent["mode"], "epsilon_c": parent["epsilon_c"],
                "path": path, "arm": arm, "source_case_sha256": sha(canonical(parent)),
                "source_sha256": files[MODEL_FILE], "source_contract_sha256": hashes["source-contract.json"],
                "status": "unavailable", "completion": False, "numeric_support": False,
                "strict_path_service": False, "trace": [], "summary": None}
            if parent["status"] == "full_cap_infeasible":
                return result
            result.update(status="completed", completion=True, numeric_support=True, trace=deepcopy(full),
                          summary={"electrical_kwh": "2" if arm == "capped" else "1"})
            special = parent["case_id"] == "authored-00" and path == "center" and arm == "capped"
            if special:
                if self.mode == "raise":
                    raise ValueError("retained authored core failure")
                if self.mode in {"partial_unresolved", "execution_error"}:
                    result.update(status=self.mode, completion=False, numeric_support=False,
                                  trace=deepcopy(full[:17]) + [{"reason": "partial row", "explicit_null": None}],
                                  summary=None, prefix_summary={"electrical_kwh": ".25"})
                if self.mode == "numeric_false":
                    result["numeric_support"] = False
                if self.mode == "contradictory_gates":
                    result.update(numeric_support=False, strict_path_service=True)
                if self.mode == "wrong_arm":
                    result["arm"] = "foreign"
            return result

    checks = 0
    for trace in (full, [{"x": None, "n": -2}, {"n": -1}], []):
        registry = {}
        ref = intern_trace(trace, registry)
        intern_trace(trace, registry)
        assert len(registry) == 1 and decode_trace(ref, registry) == trace
    checks += 1
    for bad in ({"codec": "columns/1.0.0", "columns": ["x", "x"], "rows": [[1, 2]]},
                {"codec": "columns/1.0.0", "columns": ["x"], "rows": [[]]}):
        try:
            decode_trace(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("malformed trace accepted")
    checks += 1
    compressed, count, complete = serialize({"fixture": ["same bytes", -2, None, True]})
    assert complete and count == len(gzip.decompress(compressed))
    assert serialize({"fixture": ["same bytes", -2, None, True]})[0] == compressed
    assert compressed[4:8] == b"\0" * 4 and compressed[9] == 255
    assert decode(compressed)["fixture"] == ["same bytes", -2, None, True]
    checks += 1
    _, retained, complete = serialize({"large": "authored"}, maximum=1)
    assert not complete and retained <= 1
    checks += 1
    core = Mock()
    def build():
        return build_study(core, parents, slots, files, "f" * 64, hashes, contract)
    normal = build()
    assert core.calls == 576 and normal["status"] == "complete_assessment"
    assert normal["source_unavailable_slots"] == 48 and normal["numeric_support_slots"] == 528
    assert normal["strict_service_slots"] == 0
    assert len(normal["paired_analysis"]["rows"]) == 288
    assert sum(r["numeric_support_both"] for r in normal["paired_analysis"]["rows"]) == 264
    assert normal["paired_analysis"]["rows"][0]["capped_minus_uncapped_summary"]["electrical_kwh"] == "1"
    assert len(normal["trace_bodies"]) == 2
    checks += 1
    for mode in ("partial_unresolved", "execution_error", "raise", "numeric_false", "wrong_arm", "contradictory_gates"):
        core.mode = mode
        value = build()
        assert value["status"] == "retained_errors_or_numerically_unresolved"
        assert len(value["execution_slots"]) == 576 and len(value["paired_analysis"]["rows"]) == 288
        if mode == "partial_unresolved":
            row = value["execution_slots"][0]
            trace = decode_trace(row["result"]["trace"], value["trace_bodies"])
            assert len(trace) == 18 and trace[-1] == {"reason": "partial row", "explicit_null": None}
            assert row["result"]["prefix_summary"] == {"electrical_kwh": ".25"}
        if mode == "contradictory_gates":
            assert value["execution_slots"][0]["status"] == "driver_error" and value["strict_service_slots"] == 0
        checks += 1
    assert differences({"x": "1.00000000000000000000000000000000000000001"}, {"x": "1"})["x"] == "0.00000000000000000000000000000000000000001"
    checks += 1
    crossed = interval_differences({"periods": {"event": {"interval_electrical_kwh": [".9999", "1.0001"]}}},
                                  {"periods": {"event": {"interval_electrical_kwh": [".9998", "1.0002"]}}})
    assert crossed == {"periods.event.interval_electrical_kwh": ["-0.0003", "0.0003"]}
    assert interval_signs(crossed) == {"periods.event.interval_electrical_kwh": "contains_zero"}
    assert interval_signs({"interval_electrical_kwh": ["-1.1", "-.9"]})["interval_electrical_kwh"] == "strictly_negative"
    checks += 1
    raw = canonical(contract)
    matrix = {"schema": "en05-finite-thermal-policy-matrix/1.0.0", "study_id": STUDY_ID,
              "source_contract_sha256": sha(raw), "cases": slots}
    protocol = {"study_id": STUDY_ID, "source_contract_sha256": sha(raw), "scheduled_execution_slots": 576,
                "scheduled_pairs": 288, "paths": {p: "authored" for p in PATHS},
                "arms": {a: "authored" for a in ARMS}}
    matrix_shape(raw, matrix, protocol, parents)
    bad = deepcopy(matrix)
    bad["cases"][1] = deepcopy(bad["cases"][0])
    try:
        matrix_shape(raw, bad, protocol, parents)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate slot accepted")
    checks += 1
    with tempfile.TemporaryDirectory(prefix="en05-capture-claim-authored-") as folder:
        directory = Path(folder).resolve()
        def contender(_):
            try:
                acquire_capture(directory, {"status": "started", "authored_fixture": True})
                return "claimed"
            except FileExistsError:
                return "refused"
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(contender, range(2))) == ["claimed", "refused"]
        first = (directory / "capture-claim.json").read_bytes()
        assert contender(2) == "refused" and (directory / "capture-claim.json").read_bytes() == first
        assert not (directory / "study.json.gz").exists()
    checks += 1
    with tempfile.TemporaryDirectory(prefix="en05-diagnostic-replay-authored-") as folder:
        base = Path(folder).resolve()
        results = base / "results"
        results.mkdir()
        failure = results / "capture-failure.json"
        failure.write_bytes(canonical({"status": "failed_after_exclusive_claim"}))
        fake_verified = {"source-contract.json": canonical(contract), "matrix.json": canonical(matrix),
                         "protocol.json": canonical(protocol), MODEL_FILE: b"authored inert bytes"}
        fake_bindings = {"study_id": STUDY_ID, "source_freeze_sha256": "f" * 64,
            "source_files_sha256": files, "workspace_files_sha256": {},
            "input_raw_sha256": {n: sha(fake_verified[n]) for n in ("source-contract.json", "matrix.json", "protocol.json")}}
        (results / "capture-claim.json").write_bytes(canonical({**fake_bindings, "status": "started"}))
        imports = []
        def forbidden_core(_):
            imports.append(True)
            raise AssertionError("diagnostic-only replay restarted the core")
        with patch.dict(globals(), {"HERE": base, "RESULT_PATH": results / "study.json.gz",
                "FAILURE_PATH": failure, "CLAIM_PATH": results / "capture-claim.json",
                "verify_freeze": lambda _: (files, fake_verified), "source_inputs": lambda *_: parents,
                "matrix_shape": lambda *_: slots, "_load_core": forbidden_core}):
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(["--check", "--freeze-sha256", "f" * 64, "--workspace-root", str(base)])
            assert code == 1 and not imports and "diagnostic-only" in stderr.getvalue()
    checks += 1
    return {"status": "PASS", "authored_checks": checks, "registered_matrix_read": False,
            "model_calls": 0, "scope": "Mock 576-slot retention, exact pair deltas, trace codec and bounded serialization only"}


def failure_record(value, retained):
    return {"schema": "en05-finite-thermal-capture-failure/1.0.0", "study_id": STUDY_ID,
        "status": "absolute_decoded_budget_exhausted", "source_freeze_sha256": value["source_freeze_sha256"],
        "source_files_sha256": value["source_files_sha256"], "input_raw_sha256": value["input_raw_sha256"],
        "computed_slot_status_counts": value["execution_status_counts"], "decoded_prefix_bytes": retained,
        "absolute_decoded_limit_bytes": MAX_DECODED_BYTES, "all_trace_data_retained": False,
        "scientific_success": False, "reason": "Absolute serialization limit exhausted; only this exclusive failure diagnostic is retained, not a complete trace payload."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--workspace-root", type=Path)
    args = parser.parse_args(argv)
    claimed = False
    try:
        if args.self_test:
            require(args.freeze_sha256 is None and args.workspace_root is None, "self-test uses no registered inputs")
            print(json.dumps(self_test(), sort_keys=True))
            return 0
        require(args.workspace_root is not None, "explicit --workspace-root required")
        files, verified = verify_freeze(args.freeze_sha256)
        if args.capture:
            require(not CLAIM_PATH.exists() and not RESULT_PATH.exists() and not FAILURE_PATH.exists(),
                    "immutable capture claim, result or failure already exists")
        else:
            require(RESULT_PATH.is_file() != FAILURE_PATH.is_file(), "one exclusive first result or failure required")
            if FAILURE_PATH.is_file():
                first_failure = strict_json(confined_file(HERE, "results/capture-failure.json"))
                require(first_failure.get("schema") == "en05-finite-thermal-capture-failure/1.0.0"
                        and first_failure.get("status") == "absolute_decoded_budget_exhausted",
                        "diagnostic-only interrupted/unknown failure has no full payload; automatic restart refused")
        contract, matrix, protocol = (strict_json(verified[n]) for n in ("source-contract.json", "matrix.json", "protocol.json"))
        parents = source_inputs(args.workspace_root, contract)
        slots = matrix_shape(verified["source-contract.json"], matrix, protocol, parents)
        input_hashes = {n: sha(verified[n]) for n in ("source-contract.json", "matrix.json", "protocol.json")}
        bindings = {"study_id": STUDY_ID, "source_freeze_sha256": args.freeze_sha256,
                    "source_files_sha256": files, "input_raw_sha256": input_hashes,
                    "workspace_files_sha256": contract["workspace_files_sha256"]}
        if args.capture:
            acquire_capture(HERE / "results", {**bindings, "status": "started",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "runtime": {"python": platform.python_version(), "implementation": sys.implementation.name,
                            "zlib": zlib.ZLIB_RUNTIME_VERSION}})
            claimed = True
        else:
            claim = strict_json(confined_file(HERE, "results/capture-claim.json"))
            require(claim.get("status") == "started" and all(claim.get(k) == v for k, v in bindings.items()),
                    "first capture claim/input bindings differ")
        value = build_study(_load_core(verified[MODEL_FILE]), parents, slots, files, args.freeze_sha256,
                            input_hashes, contract)
        output, retained, complete_json = serialize(value)
        require(not (HERE / "results").is_symlink(), "symlink result directory refused")
        if not complete_json:
            diagnostic = canonical(failure_record(value, retained)) + b"\n"
            if args.capture:
                FAILURE_PATH.parent.mkdir(parents=True, exist_ok=True)
                with FAILURE_PATH.open("xb") as stream:
                    stream.write(diagnostic)
            else:
                require(not RESULT_PATH.exists() and confined_file(HERE, "results/capture-failure.json") == diagnostic,
                        "absolute-limit failure replay differs")
            print(json.dumps({"status": "absolute_decoded_budget_exhausted", "diagnostic_sha256": sha(diagnostic),
                              "all_trace_data_retained": False, "scientific_success": False}, sort_keys=True))
            return 1
        require(not FAILURE_PATH.exists(), "prior absolute failure cannot be replaced")
        if args.capture:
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
        target_met = retained <= DECODED_TARGET_BYTES and len(output) <= COMPRESSED_TARGET_BYTES
        status = value["status"] if target_met else "storage_target_exceeded_first_output_retained"
        print(json.dumps({"status": status, "assessment_status": value["status"],
            "mode": "capture" if args.capture else "check", "bytes": len(output), "decoded_bytes": retained,
            "sha256": sha(output), "compressed_bytes_match": compressed_match, "zlib_runtime": zlib.ZLIB_RUNTIME_VERSION,
            "storage_targets_met": target_met, "complete_json_retained": True,
            "execution_status_counts": value["execution_status_counts"], "strict_service_slots": value["strict_service_slots"],
            "numeric_support_slots": value["numeric_support_slots"]}, sort_keys=True))
        return 0 if target_met and value["status"] == "complete_assessment" else 1
    except Exception as exc:
        detail = {"status": "driver_error", "error": error(exc)}
        if claimed:
            diagnostic = {"schema": "en05-finite-thermal-capture-error/1.0.0", "study_id": STUDY_ID,
                "source_freeze_sha256": args.freeze_sha256, "status": "failed_after_exclusive_claim",
                "claim_retained": True, "scientific_success": False, "all_trace_data_retained": False,
                "error": {"class": type(exc).__name__, "reason": str(exc)[:2000]},
                "error_reason_truncated": len(str(exc)) > 2000}
            try:
                with FAILURE_PATH.open("xb") as stream:
                    stream.write(canonical(diagnostic) + b"\n")
                detail["failure_diagnostic_retained"] = True
            except Exception as diagnostic_error:
                detail["failure_diagnostic_write_error"] = type(diagnostic_error).__name__
        print(json.dumps(detail, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
