"""Use a stock reserve to protect causal recovery while choosing its energy schedule."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
LOCAL = HERE.with_name("thermal-recovery-local-cap-v1")
ENERGY = HERE.with_name("thermal-recovery-energy-v1")
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-local-cap-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path[:0] = [str(LOCAL), str(ENERGY)]
import run_feedback as old
from run_feedback import BandRecovery, claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup
from energy import clip, cost_curve, interpolate
from audit_energy import lower_chain

ARMS = ("minimum_safe_stock", "guarded_nominal_energy")


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["local_cap_receipt_sha256"]
    require(file_hash(RECEIPT) == pin, "pinned local-cap receipt")
    proof = load(RECEIPT)
    require(proof["byte_identical_replay"] and proof["status"] == proof["independent_audit"]["status"] == "PASS",
            "verified service anchor")
    for relative, expected in proof["files_sha256_relative_to_workspace"].items():
        path = ROOT / relative
        require(path.resolve() == path and path.is_relative_to(ROOT) and file_hash(path) == expected, "confined verified input")
    refs, earlier, prior_method = old.bind()
    before = LOCAL / "results/study.json"
    require(load(LOCAL / "freeze.json") == prior_method and file_hash(LOCAL / "freeze.json") == proof["freeze_sha256"]
            and file_hash(before) == proof["study_sha256"] and tuple(plan["policies"]) == ARMS, "same stock-maximizing anchor")
    files = ("protocol.json", "README.md", "run_reserve.py", "audit_reserve.py")
    method = {"study": plan["study"], "local_cap_receipt_sha256": pin,
              "files_sha256": {name: file_hash(HERE / name) for name in files}}
    return refs, earlier, load(before), method


def backward(model, caps):
    """Convex relaxed electricity from each opening stock to the recovery band."""
    curves = [cost_curve(row, model.store, cap, None) for row, cap in zip(model.rows, caps, strict=True)]
    last = sorted({(x, Q(0)) for x in (model.target, model.upper[-1])})
    values = [last]
    r = model.store.retention
    for i in reversed(range(model.n)):
        hull = lower_chain([((after - change) / r, cost + now)
                            for after, cost in values[-1] for change, now in curves[i]])
        previous = clip(hull, Q(0), model.upper[i]) if hull else []
        require(previous, "nonempty feasible relaxed suffix")
        values.append(previous)
    return values[::-1], curves


def prefer(after_cost, action_cost, retained):
    lo = max(after_cost[0][0], retained + action_cost[0][0])
    hi = min(after_cost[-1][0], retained + action_cost[-1][0])
    require(lo <= hi, "nominal relaxed dispatch admits the current state")
    knots = {lo, hi}
    knots.update(x for x, _ in after_cost if lo < x < hi)
    knots.update(retained + x for x, _ in action_cost if lo < retained + x < hi)
    return min((interpolate(action_cost, x - retained)[1] + interpolate(after_cost, x)[1], x) for x in knots)[1]


def policies(model, budget, table, nominal, locks):
    lower, (normal, locked) = table
    values, curves = nominal
    output = {}
    for arm in ARMS:
        stock, free_budget, desired, requested = [model.opening], [budget], [], []
        for i in range(model.n):
            before, left = stock[-1], free_budget[-1]
            require(lower[i][left] <= before <= model.upper[i], "opening stock and remaining planning budget are viable")
            retained = model.store.retention * before
            minimum = max(lower[i + 1][left], retained + model.minimum[i])
            maximum = min(model.upper[i + 1], retained + normal[i])
            ideal = prefer(values[i + 1], curves[i], retained) if arm == "guarded_nominal_energy" else minimum
            require(minimum <= maximum, "nonempty safe command band")
            target = min(maximum, max(minimum, ideal))
            delivered = min(target, retained + locked[i]) if i in locks else target
            left -= delivered < target
            require(left >= 0 and lower[i + 1][left] <= delivered <= model.upper[i + 1], "feedback reserve invariant")
            stock.append(delivered)
            free_budget.append(left)
            desired.append(ideal)
            requested.append(target)
        path = evaluate_stock(model.rows, model.store, stock)
        output[arm] = {"path": path, "recovery_kWh": sum(path["electrical_path_kW"]),
                       "nominal_preference_kWh_th": desired, "requested_stock_kWh_th": requested,
                       "remaining_budget": free_budget}
    return output


def compare(model, case, cap, table, nominal, tape, role):
    budget = case["allowed_locked_hours"]
    locks = set(tape)
    caps = [min(cap, b) if i in locks else cap for i, b in enumerate(model.baseline)]
    perfect, _ = backward(model, caps)
    oracle = interpolate(perfect[0], model.opening)[1]
    prior = sum(old.dispatch(model, cap, locks)["electrical_path_kW"])
    arms = policies(model, budget, table, nominal, locks)
    require(all(oracle <= arm["recovery_kWh"] for arm in arms.values()) and oracle <= prior,
            "clairvoyant relaxation bounds legal cost")
    return {"role": role, "lock_hours": tape, "stock_maximizing_kWh": prior,
            "clairvoyant_lower_kWh": oracle, "arms": arms}


def summarize(scenarios):
    result = {}
    for role in ("archived", "single_lock_sweep"):
        rows = [t for s in scenarios.values() for case in s["cases"] for t in case["tapes"] if t["role"] == role]
        statistics = {}
        for arm in ARMS:
            differences = [t["arms"][arm]["recovery_kWh"] - t["stock_maximizing_kWh"] for t in rows]
            gaps = [t["arms"][arm]["recovery_kWh"] - t["clairvoyant_lower_kWh"] for t in rows]
            statistics[arm] = {
                "lower_equal_higher_count": [sum(d < 0 for d in differences), sum(d == 0 for d in differences), sum(d > 0 for d in differences)],
                "electricity_difference_kWh": [min(differences), max(differences)],
                "mean_difference_kWh": sum(differences) / len(differences),
                "max_gap_to_clairvoyant_lower_kWh": max(gaps),
            }
        result[role] = {"tapes": len(rows), "statistics": statistics,
                        "stock_maximizing_max_gap_to_clairvoyant_lower_kWh":
                            max(t["stock_maximizing_kWh"] - t["clairvoyant_lower_kWh"] for t in rows)}
    return result


def build(refs, inherited, local, marker):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end, stop = (local[k] for k in ("event_end_hour", "recovery_end_hour"))
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    scenarios = {}
    for case in producer["cases"]:
        tag = case["scenario_id"]
        store, rows, base, treated = setup(case, {a: programs[tag, a] for a in ("baseline", "treatment")})
        baseline = [r["electrical_kw"] for r in base[end:stop]]
        band = tuple(map(Q, inherited["scenarios"][tag]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(rows[end:stop], baseline, store, round_stock(treated[end - 1]["store_kwh"]), band)
        cases = []
        for row in local["scenarios"][tag]["cases"]:
            budget, cap = row["allowed_locked_hours"], row["minimum_peak_kW"]
            table, obstruction = model.viability(Q(cap) if cap is not None else model.ceiling, budget)
            require((obstruction is None) == (cap is not None), "all prior recovery thresholds preserved")
            tapes = []
            if cap is not None and (row["plant_witnesses"] or budget == 1):
                cap = Q(cap)
                nominal = backward(model, [cap] * model.n)
                for witness in row["plant_witnesses"]:
                    tape = witness["lock_hours"]
                    card = compare(model, row, cap, table, nominal, tape, "archived")
                    require(card["stock_maximizing_kWh"] == sum(map(Q, witness["path"]["electrical_path_kW"])),
                            "same archived plant witness")
                    tapes.append(card)
                if budget == 1:
                    for tape in [[], *([i] for i in range(model.n))]:
                        tapes.append(compare(model, row, cap, table, nominal, tape, "single_lock_sweep"))
            cases.append({"allowed_locked_hours": budget, "minimum_peak_kW": row["minimum_peak_kW"], "tapes": tapes})
        scenarios[tag] = {"cases": cases}
    return marker | {"event_end_hour": end, "recovery_end_hour": stop,
                     "scenarios": scenarios, "summary": summarize(scenarios)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh reserve energy study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned reserve energy method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        claim(study, build(*inputs, marker))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned reserve energy result")
    if args.action == "audit":
        from audit_reserve import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study, exact=True), marker) | {"study_sha256": args.study_sha256}))
    else:
        require(study.read_bytes() == encode(build(*inputs, marker)), "byte-identical reserve energy replay")
        print(args.study_sha256)


if __name__ == "__main__":
    main()
