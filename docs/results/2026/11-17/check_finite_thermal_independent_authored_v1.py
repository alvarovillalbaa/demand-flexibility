"""Bounded in-memory software fixtures; no registered finite matrix is read."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[5]
STAGE = ROOT/"demand-flexibility/successors/finite-thermal-policy-v1"
EXPECTED_CORE = "024379312fb12f8fcb55c4337bcdecfc2a5fd4eada18c1fbf2896f6b15e4a8e7"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def repin(case):
    analysis = case["result"]
    card, forcing = analysis["context"]["card"], analysis["context"]["forcing"]
    pins = {"card": c.digest(card), "forcing": c.digest(forcing),
            "request": c.digest({"mode": case["mode"], "epsilon_c": case["epsilon_c"]})}
    analysis.update(mode=case["mode"], epsilon_c=case["epsilon_c"], input_sha256=pins)
    for role in ("baseline_kernel", "capped_kernel"):
        kernel = analysis[role]
        kernel.update(mode=case["mode"], epsilon_c=case["epsilon_c"], input_sha256=pins)


def brief(case, result):
    audit = c.check_execution(case, result, expected_core_sha256=EXPECTED_CORE)
    audit.pop("phases", None)
    return {"fixture_sha256": c.digest(case), "trace_sha256": c.digest(result["trace"]),
            "checkpoint_audits_sha256": c.digest(result["checkpoint_exact_audits"]), **audit}


if __name__ == "__main__":
    actual_core = hashlib.sha256((STAGE/"execution.py").read_bytes()).hexdigest()
    assert actual_core == EXPECTED_CORE, "authored fixture requires reviewed final core"
    recipe = json.loads((ROOT/"demand-flexibility/docs/results/2026/11-17/thermal-policy-footprint-probe.json").read_bytes())
    # The retained factory contains no registered matrix or parent solver call.
    namespace = {}
    import os
    old = Path.cwd()
    try:
        os.chdir(ROOT)
        exec(recipe["stdin_python"].split("result=m.execute(case,")[0], namespace)
    finally:
        os.chdir(old)
    m, positive = namespace["m"], namespace["case"]
    c = load("independent_finite_authored", STAGE/"independent_check.py")
    result_positive = m.execute(positive, "center", "capped")
    assert c.digest(positive) == "87ba2197f3aadf53c97a97f4a0708d98ddac109a336e165e89b8853cb88102bf"
    assert c.digest(result_positive["trace"]) == "a662e34718af80aedeca766c086b32754a6a6d7b90598be44be1edecbf1aaf58"
    reports = {"positive_epsilon_192": brief(positive, result_positive)}
    zero = deepcopy(positive)
    zero["case_id"] = "authored-192-eps0-contract"
    zero["epsilon_c"] = "0"
    for role in ("baseline_kernel", "capped_kernel"):
        for index in (176, 192):
            zero["result"][role]["inner"][index] = ["20", "20"]
            zero["result"][role]["outer"][index] = ["20", "20"]
    repin(zero)
    result_zero = m.execute(zero, "center", "capped")
    reports["epsilon_zero_192"] = brief(zero, result_zero)
    assert result_zero["completion"] and result_zero["numeric_support"] and not result_zero["strict_path_service"]
    assert result_zero["trace"][176]["support_only_checkpoint_continuation"]
    assert result_zero["trace"][176]["temperature_before_interval_c"] == result_zero["trace"][175]["temperature_after_interval_c"]
    assert all(a["conclusion"] == "proved_not_exact_rational_sequence" for a in result_zero["checkpoint_exact_audits"])
    hold = deepcopy(zero)
    hold["case_id"] = "authored-exact-hold20-contract"
    hold["result"]["context"]["card"]["checkpoint_indices"] = [2]
    hold["result"]["context"]["forcing"]["rows"] = [
        {"index": i, "outdoor_c": "15", "internal_kw": "1", "outdoor_halfwidth_K": "0", "internal_halfwidth_kw": "0"} for i in range(2)]
    for role in ("baseline_kernel", "capped_kernel"):
        hold["result"][role]["inner"] = [["20", "20"] for _ in range(3)]
        hold["result"][role]["outer"] = [["20", "20"] for _ in range(3)]
    repin(hold)
    result_hold = m.execute(hold, "center", "capped")
    reports["exact_hold20_positive_control"] = brief(hold, result_hold)
    assert result_hold["strict_path_service"] and result_hold["checkpoint_exact_audits"][0]["conclusion"] == "proved_exact_identity"
    denied = {}
    # A clean supported prefix is not an actual unresolved/error outcome. Build
    # its truthful prefix totals to isolate termination rather than summary math.
    truncated = json.loads(json.dumps(result_hold))
    truncated.update(status="partial_unresolved", completion=False, numeric_support=False,
                     strict_path_service=False, summary=None, checkpoint_exact_audits=[], reason=None)
    truncated["trace"] = truncated["trace"][:1]
    last = truncated["trace"][-1]
    truncated["prefix_summary"] = m._summary(truncated["trace"], m.number(last["temperature_after_c"]),
                                            m.interval(last["temperature_after_interval_c"]), False, False)
    try:
        c.check_execution(hold, truncated, expected_core_sha256=EXPECTED_CORE)
    except (AssertionError, ValueError) as exc:
        denied["clean_supported_prefix_truncation"] = {"class": type(exc).__name__, "reason": str(exc)}
    else:
        raise AssertionError("clean supported prefix accepted as a first terminal failure")
    mutations = {
        "raw44_state_reset": lambda r: r["trace"][176].update(temperature_before_interval_c=["20", "20"]),
        "future_observation_in_selector_hash": lambda r: r["trace"][0].update(observed_current_at_selection={"outdoor_c": "5.6", "internal_kw": ".70"}),
        "energy_channel": lambda r: r["trace"][0].update(point_electrical_kwh="0"),
        "exact_audit_nonzero_hidden": lambda r: r["checkpoint_exact_audits"][0].update(nonzero_count=0),
    }
    for label, mutate in mutations.items():
        changed = deepcopy(result_zero)
        mutate(changed)
        try:
            c.check_execution(zero, changed, expected_core_sha256=EXPECTED_CORE)
        except (AssertionError, ValueError) as exc:
            denied[label] = {"class": type(exc).__name__, "reason": str(exc)}
        else:
            raise AssertionError("tampered authored trace accepted: "+label)
    # A common pre-observation action has the same prefix input for either fork;
    # actual forcing is then used only in the plant branch.
    fork = deepcopy(hold)
    fork["case_id"], fork["mode"], fork["epsilon_c"] = "authored-committed-prefix-fork", "commit_all_heat", ".05"
    fork["result"]["context"]["forcing"]["rows"] = [
        {"index": i, "outdoor_c": "10", "internal_kw": "1", "outdoor_halfwidth_K": "1", "internal_halfwidth_kw": ".2"} for i in range(2)]
    for role in ("baseline_kernel", "capped_kernel"):
        fork["result"][role]["inner"] = [["19.5", "20.5"] for _ in range(2)]+[["19.95", "20.05"]]
        fork["result"][role]["outer"] = deepcopy(fork["result"][role]["inner"])
    repin(fork)
    cold, warm = (m.execute(fork, path, "capped") for path in ("cold_low", "warm_high"))
    assert cold["trace"][0]["heat_kw"] == warm["trace"][0]["heat_kw"]
    assert cold["trace"][0]["selection_input_sha256"] == warm["trace"][0]["selection_input_sha256"]
    reports["committed_cold_fork"] = brief(fork, cold)
    reports["committed_warm_fork"] = brief(fork, warm)
    # Hand-authored deliberately unusable K tests genuine terminal retention,
    # rather than asserting that these layers are a universal certificate.
    unresolved = deepcopy(fork)
    unresolved["case_id"], unresolved["epsilon_c"] = "authored-unresolved-blind-singleton", "0"
    for role in ("baseline_kernel", "capped_kernel"):
        unresolved["result"][role]["inner"] = [["20", "20"] for _ in range(3)]
        unresolved["result"][role]["outer"] = [["20", "20"] for _ in range(3)]
    repin(unresolved)
    result_unresolved = m.execute(unresolved, "center", "capped")
    assert result_unresolved["status"] == "partial_unresolved" and len(result_unresolved["trace"]) == 1
    reports["genuine_terminal_selection_refusal"] = brief(unresolved, result_unresolved)
    changed = deepcopy(cold)
    changed["trace"][0]["observed_current_at_selection"] = {"outdoor_c": "9", "internal_kw": ".8"}
    try:
        c.check_execution(fork, changed, expected_core_sha256=EXPECTED_CORE)
    except (AssertionError, ValueError) as exc:
        denied["committed_current_observation"] = {"class": type(exc).__name__, "reason": str(exc)}
    else:
        raise AssertionError("committed observation accepted")
    print(json.dumps({"status": "AUTHORED_ONLY_PASS", "core_sha256": actual_core,
        "checker_sha256": hashlib.sha256((STAGE/"independent_check.py").read_bytes()).hexdigest(),
        "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "reports": reports,
        "tamper_denials": denied, "registered_matrix_loaded": False, "registered_execution_calls": 0,
        "raw_trace_written": False, "limits": "Hand-authored source K software fixtures are not parent viability proofs, registered results, field data or energy-optimality evidence."}, sort_keys=True))
