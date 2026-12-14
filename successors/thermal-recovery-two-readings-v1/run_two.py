"""Compute exact recovery bands for a burst or two separate reading losses."""

import argparse
from fractions import Fraction as Q
from itertools import combinations, product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-unannounced-reading-v1")
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-unannounced-reading-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
ARMS = ("single_burst", "any_two")

sys.path.insert(0, str(PARENT))
import run_unannounced as prior
from run_unannounced import BandRecovery, claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup


def bind():
    plan = load(HERE / "protocol.json")
    receipt = load(RECEIPT)
    pin = plan["single_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"]
            and receipt["status"] == receipt["independent_audit"]["status"] == "PASS", "verified single-loss result")
    paths = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)): pin}
    for path, expected in paths.items():
        src = ROOT / path
        require(src.resolve() == src and src.is_relative_to(ROOT) and file_hash(src) == expected, "confined verified input")
    _, refs, earlier, local, _, previous_method = prior.bind()
    before = PARENT / "results/study.json"
    require(file_hash(before) == receipt["study_sha256"] and file_hash(prior.FREEZE) == receipt["freeze_sha256"]
            and load(prior.FREEZE) == previous_method, "same frozen single-loss study")
    files = ("protocol.json", "README.md", "run_two.py", "audit_two.py")
    freeze = {"study": plan["study"], "source_sha256": paths,
              "files_sha256": {name: file_hash(HERE / name) for name in files}}
    return plan, refs, earlier, local, load(before), freeze


def tighten(rows):
    compressed = {}
    for a, bound in rows:
        key = next((abs(v) for v in a if v), 1)
        direction = tuple(Q(v, key) for v in a) if key != 1 else a
        limit = bound/key if key != 1 else bound
        compressed[direction] = min(limit, compressed.get(direction, limit))
    return list(compressed.items())


def reduce_last(rows):
    up, down, flat = [], [], []
    for a, rhs in rows:
        z = a[-1]
        if z:
            (up if z > 0 else down).append((a, rhs))
        else:
            flat.append((a[:-1], rhs))
    flat.extend((tuple(a[i]*(-b[-1])+b[i]*a[-1] for i in range(len(a)-1)),
                 u*(-b[-1])+v*a[-1]) for (a, u), (b, v) in product(up, down))
    return tighten(flat)


def interval(rows, prior=()):
    lower, upper = [], []
    for a, rhs in rows:
        b = rhs - sum(x*y for x, y in zip(a[:-1], prior, strict=True))
        coefficient = a[-1]
        if coefficient == 0:
            if b < 0:
                return None
        else:
            (upper if coefficient > 0 else lower).append(b/coefficient)
    require(lower and upper, "explicit finite variable bounds")
    lo, hi = max(lower), min(upper)
    return (lo, hi) if lo <= hi else None


def split_rows(model, amounts, i, budget, continuations):
    r = model.store.retention
    normal, limited = amounts
    size = len(continuations)
    scale = [r**(k+1) for k in range(size)]
    limit = [limited[i+k]/scale[k] for k in range(size)]
    if any(bands[budget] is None for bands in continuations):
        return None
    rows = [((-1, *([0]*size)), Q(0)), ((1, *([0]*size)), model.store.capacity)]
    for k in range(size):
        for sign, bound in ((-1, -model.minimum[i+k]), (1, normal[i+k])):
            a = (0, *(sign if j == k else 0 for j in range(size)))
            rows.append((a, bound/scale[k]))
    for n, bands in enumerate(continuations, 1):
        rows.append(((1, *(int(j < n) for j in range(size))), bands[budget][1]/scale[n-1]))
        for p in range(min(n, budget)+1):
            floor = bands[budget-p][0]
            for replaced in combinations(range(n), p):
                a = (-1, *(-int(j < n and j not in replaced) for j in range(size)))
                rows.append((a, sum(limit[j] for j in replaced)-floor/scale[n-1]))
    return tighten(rows)


def layers(planes):
    if planes is None:
        return None
    stack = [planes]
    while len(stack[-1][0][0]) > 1:
        stack.append(reduce_last(stack[-1]))
    return stack


def branches(pending, one, fresh, i, remaining, arm, n):
    tail = [pending[i+1]]
    for missing in range(1, min(remaining, n-i-1)+1):
        after = one if missing == 1 and remaining == 2 and arm == "any_two" else fresh
        tail.append(after[i+missing+1])
    return tail


def solve(model, cap, budget, arm):
    one, raw, amounts = prior.solve(model, cap, budget)
    fresh = [[(lo, model.upper[i]) for lo in row] for i, row in enumerate(raw)]
    tables = list(fresh)
    for i in reversed(range(model.n)):
        tails = branches(tables, one, fresh, i, 2, arm, model.n)
        row = []
        for k in range(budget+1):
            stack = layers(split_rows(model, amounts, i, k, tails))
            found = interval(stack[-1]) if stack is not None else None
            if found is not None and k:
                previous = row[-1]
                require(previous is not None and previous[0] <= found[0] <= found[1] <= previous[1],
                        "fewer restrictions leave a wider stock band")
            row.append(found)
        tables[i] = row
    return tables, one, fresh, amounts


def recover(model, table, budget, lost, locks, arm):
    pending, one, fresh, amounts = table
    _, limited = amounts
    stock, requests, plans = [model.opening], [], []
    i, remaining = 0, 2
    r = model.store.retention
    while i < model.n:
        start = stock[-1]
        current = (fresh, one, pending)[remaining]
        tails = branches(current, one, fresh, i, remaining, arm, model.n)
        stack = layers(split_rows(model, amounts, i, budget, tails))
        require(stack is not None, "viable observation opens a planned block")
        solution = [start]
        for rows in reversed(stack[:-1]):
            limits = interval(rows, tuple(solution))
            require(limits is not None, "exact viable back substitution")
            solution.append(limits[0])
        planned = [a*r**(k+1) for k, a in enumerate(solution[1:])]
        plans.append({"hour": i, "remaining_locks": budget, "remaining_losses": remaining, "commands": planned})
        used = []
        for u in planned:
            actual = min(u, limited[i+len(used)]) if i+len(used) in locks else u
            requests.append(u)
            stock.append(r*stock[-1]+actual)
            used.append(u)
            if i+len(used) not in lost:
                break
        require(i+len(used) not in lost, "restored stock by end of the reserved block")
        candidates = []
        for bits in product((False, True), repeat=len(used)):
            if sum(bits) > budget:
                continue
            x = start
            for offset, (flag, u) in enumerate(zip(bits, used, strict=True)):
                x = r*x + (min(u, limited[i+offset]) if flag else u)
            if x == stock[-1]:
                candidates.append(sum(bits))
        require(candidates, "available reading explained by admissible locks")
        budget -= min(candidates)
        if len(used) > 1:
            remaining = remaining-(len(used)-1) if arm == "any_two" else 0
        i += len(used)
    return {"requested_increment_kWh_th": requests, "plans": plans,
            "path": evaluate_stock(model.rows, model.store, stock)}


def build(plan, refs, earlier, local, previous, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    scenarios = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, rows, base, treated = setup(case, {a: programs[tag, a] for a in ("baseline", "treatment")})
        baseline = [r["electrical_kw"] for r in base[end:stop]]
        band = tuple(map(Q, earlier["scenarios"][tag]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(rows[end:stop], baseline, store, round_stock(treated[end-1]["store_kwh"]), band)
        old = previous["scenarios"][tag]
        zero = Q(old["cases"][0]["fresh_minimum_kW"])
        maximum = max(r["allowed_locked_hours"] for r in old["cases"] if r.get("minimum_unannounced_cap_kW") is not None)
        cases = {}
        for label in (*plan["headroom_kW"], "full_plant"):
            cap = model.ceiling if label == "full_plant" else zero + Q(label)
            bound = maximum if label == "full_plant" else old["guaranteed_restricted_hours_by_headroom_kW"][label]
            output = {}
            for arm in ARMS:
                table = solve(model, cap, bound, arm)
                bands = table[0][0]
                accepted = [k for k, b in enumerate(bands) if b is not None and b[0] <= model.opening <= b[1]]
                fits = max(accepted, default=None)
                witnesses = []
                if label != "full_plant" and fits is not None:
                    dropouts = [(), (1,), (1, 2), (12, 13), (22, 23)]
                    if arm == "any_two":
                        dropouts.extend(((1, 23), (8, 17)))
                    for missing in dropouts:
                        locks = tuple(range(model.n-fits, model.n))
                        witnesses.append({"missing": missing, "locked_hours": locks,
                                          **recover(model, table, fits, set(missing), set(locks), arm)})
                output[arm] = {"maximum_locked_hours": fits, "opening_bands_kWh_th": bands, "witnesses": witnesses}
            cases[label] = {"cap_kW": cap, "single_loss_maximum_locked_hours": bound, "arms": output}
        scenarios[tag] = cases
        print(f"Checked {tag}", file=sys.stderr, flush=True)
    return marker | {"event_end_hour": end, "recovery_end_hour": stop, "scenarios": scenarios}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh two-reading study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned two-reading freeze")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        data = encode(build(*inputs, marker))
        with study.open("xb") as file:
            file.write(data)
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned two-reading result")
    if args.action == "replay":
        require(study.read_bytes() == encode(build(*inputs, marker)), "byte-identical two-reading replay")
        print(args.study_sha256)
    else:
        from audit_two import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study), marker) | {"study_sha256": args.study_sha256}))


if __name__ == "__main__":
    main()
