"""Find exact feasible bands before a possible stock-reading outage."""

import argparse
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-missing-reading-v1")
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-missing-reading-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(PARENT))
import run_gap as parent
from run_gap import BandRecovery, claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["announced_receipt_sha256"]
    require(file_hash(RECEIPT) == pin, "pinned announced-outage receipt")
    proof = load(RECEIPT)
    require(proof["byte_identical_replay"] and proof["status"] == proof["independent_audit"]["status"] == "PASS",
            "verified announced-outage evidence")
    for relative, expected in proof["files_sha256_relative_to_workspace"].items():
        path = ROOT / relative
        require(path.resolve() == path and path.is_relative_to(ROOT) and file_hash(path) == expected,
                "confined verified inputs")
    _, refs, earlier, local, method = parent.bind()
    before = PARENT / "results/study.json"
    require(load(PARENT / "freeze.json") == method and file_hash(PARENT / "freeze.json") == proof["freeze_sha256"]
            and file_hash(before) == proof["study_sha256"], "pinned announced-outage method and result")
    freeze = {"study": plan["study"], "announced_receipt_sha256": pin,
              "files_sha256": {name: file_hash(HERE / name) for name in
                               ("protocol.json", "README.md", "run_unannounced.py", "audit_unannounced.py")}}
    return plan, refs, earlier, local, load(before), freeze


def command_bounds(model, fresh, amounts, i, k, following):
    """Bounds a(x), b(x) and r*a(x)+b(x) before observing the next sample."""
    r = model.store.retention
    normal, limited = amounts
    lo, hi = following[k]
    a_low = [(0, model.minimum[i]), (-r, lo)]
    a_high = [(0, normal[i]), (-r, hi)]
    b_low = [(0, model.minimum[i+1])]
    b_high = [(0, normal[i+1])]
    total_low = (-r*r, fresh[i+2][k])
    total_high = (-r*r, model.upper[i+2])
    cuts = []
    if k:
        lock_lo, lock_hi = following[k-1]
        require(lock_lo <= lo <= hi <= lock_hi, "nested next-observation bands")
        cuts.append(((r, limited[i]), (0, lock_lo)))
        skip_lo = fresh[i+2][k-1]
        a_low.append((-r, (skip_lo-limited[i+1])/r))
        b_low.append((-r*r, skip_lo-r*limited[i]))
    if k >= 2:
        cuts.append(((r*r, r*limited[i]+limited[i+1]), (0, fresh[i+2][k-2])))
    return a_low, a_high, b_low, b_high, total_low, total_high, cuts


def project(capacity, r, bounds):
    al, au, bl, bu, ll, uu, cuts = bounds
    relations = [*product(au, al), *product(bu, bl), *cuts]
    relations += [(uu, (r*s+t, r*c+d)) for (s, c), (t, d) in product(al, bl)]
    relations += [((r*s+t, r*c+d), ll) for (s, c), (t, d) in product(au, bu)]
    lo, hi = Q(0), capacity
    for (a, b), (c, d) in relations:
        slope, intercept = a-c, d-b
        if slope > 0:
            lo = max(lo, intercept/slope)
        elif slope < 0:
            hi = min(hi, intercept/slope)
        elif intercept > 0:
            return None
    return (lo, hi) if lo <= hi else None


def solve(model, cap, budget):
    fresh_table, obstruction = model.viability(cap, budget)
    require(obstruction is None, "fresh-stock feasibility at comparable cap")
    fresh, amounts = fresh_table
    r, capacity = model.store.retention, model.store.capacity
    pending = [[(lo, model.upper[i]) for lo in fresh[i]] for i in range(model.n+1)]
    for i in reversed(range(model.n-1)):
        following = pending[i+1]
        pending[i] = [project(capacity, r, command_bounds(model, fresh, amounts, i, k, following))
                      if following[k] is not None else None for k in range(budget+1)]
    return pending, fresh, amounts


def admits(model, table, budget):
    interval = table[0][0][budget]
    return interval is not None and interval[0] <= model.opening <= interval[1]


def threshold(model, budget, announced, precision):
    lo, hi = map(Q, announced)
    table = solve(model, hi, budget)
    if admits(model, table, budget):
        return "within_announced_bracket", [lo, hi], table
    lo, hi = hi, model.ceiling
    table = solve(model, hi, budget)
    if not admits(model, table, budget):
        return "excluded_at_full_plant", None, table
    while hi - lo > precision:
        mid = (lo + hi) / 2
        check = solve(model, mid, budget)
        if admits(model, check, budget):
            hi, table = mid, check
        else:
            lo = mid
    return "increased", [lo, hi], table


def commands(x, r, bounds):
    al, au, bl, bu, ll, uu, _ = bounds
    lo_a = max(s*x+c for s, c in al)
    lo_b = max(s*x+c for s, c in bl)
    hi_b = min(s*x+c for s, c in bu)
    goal = ll[0]*x + ll[1]
    a = max(lo_a, (goal-hi_b)/r)
    b = max(lo_b, goal-r*a)
    require(a <= min(s*x+c for s, c in au) and b <= hi_b and r*a+b <= uu[0]*x+uu[1],
            "construct common command and reserved fallback")
    return a, b


def dispatch(model, table, budget, gap, locks):
    pending, fresh, amounts = table
    _, limited = amounts
    r = model.store.retention
    stock, remaining, requests, reserve = [model.opening], [budget], [], []
    pending_outage = True
    i = 0
    while i < model.n:
        start, k = stock[-1], remaining[-1]
        b = None
        if pending_outage and i < model.n-1:
            a, b = commands(start, r, command_bounds(model, fresh, amounts, i, k, pending[i+1]))
        else:
            a = max(model.minimum[i], fresh[i+1][k]-r*start)
        requests.append(a)
        reserve.append(b)
        delivered = min(a, limited[i]) if i in locks else a
        next_stock = r*start + delivered
        stock.append(next_stock)
        if gap == i+1:
            require(b is not None, "reserved command chosen before blackout")
            requests.append(b)
            reserve.append(None)
            after = r*next_stock + (min(b, limited[i+1]) if i+1 in locks else b)
            explanations = [u+v for u, v in product((False, True), repeat=2) if u+v <= k
                            and r*(r*start + (min(a, limited[i]) if u else a))
                            + (min(b, limited[i+1]) if v else b) == after]
            require(explanations, "restored stock has compatible restriction history")
            stock.append(after)
            remaining.extend((None, k-min(explanations)))
            pending_outage = False
            i += 2
        else:
            remaining.append(k-(delivered < a))
            i += 1
    return {"remaining_budget": remaining, "requested_increment_kWh_th": requests, "reserve_increment_kWh_th": reserve,
            "path": evaluate_stock(model.rows, model.store, stock)}


def build(plan, refs, earlier, local, prior, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    scenarios = {}
    precision = Q(plan["cap_enclosure_width_kW"])
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, rows, base, treated = setup(case, {a: programs[tag, a] for a in ("baseline", "treatment")})
        baseline = [r["electrical_kw"] for r in base[end:stop]]
        band = tuple(map(Q, earlier["scenarios"][tag]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(rows[end:stop], baseline, store, round_stock(treated[end-1]["store_kwh"]), band)
        old_cases = prior["scenarios"][tag]["cases"]
        cases = []
        for row in old_cases:
            k, peak = row["allowed_locked_hours"], row["fresh_minimum_kW"]
            announced = row.get("minimum_for_all_missing_hours_kW")
            record = {"allowed_locked_hours": k, "fresh_minimum_kW": peak, "announced_minimum_kW": announced}
            cases.append(record)
            if announced is None:
                record["status"] = "excluded_with_announcement" if peak else "excluded_with_fresh_stock"
                continue
            status, bracket, table = threshold(model, k, announced, precision)
            witnesses = []
            if bracket is not None and k in plan["witness_budgets"]:
                for gap in (None, *plan["witness_missing_hours"]):
                    tail = tuple(range(model.n-k, model.n))
                    tapes = {(), tail}
                    if gap:
                        tapes.update({(gap-1,), (gap,), (gap-1, gap)})
                    for tape in sorted(t for t in tapes if len(t) <= k):
                        witnesses.append({"missing_hour": gap, "lock_hours": tape,
                                          **dispatch(model, table, k, gap, set(tape))})
            record.update(status=status, minimum_unannounced_cap_kW=bracket,
                          opening_band_at_upper_kWh_th=table[0][0][k], witnesses=witnesses)
        baseline_cap = Q(old_cases[0]["fresh_minimum_kW"])
        headrooms = {}
        for margin in plan["headroom_kW"]:
            cap = baseline_cap + Q(margin)
            budgets = [row["allowed_locked_hours"] for row in old_cases if row["fresh_minimum_kW"] is not None
                       and Q(row["fresh_minimum_kW"]) <= cap]
            headrooms[margin] = max((k for k in budgets if admits(model, solve(model, cap, k), k)), default=None)
        scenarios[tag] = {"cases": cases, "guaranteed_restricted_hours_by_headroom_kW": headrooms}
    return marker | {"event_end_hour": end, "recovery_end_hour": stop, "scenarios": scenarios}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh unannounced-outage study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned unannounced-outage freeze")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        claim(study, build(*inputs, marker))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned unannounced-outage result")
    if args.action == "audit":
        from audit_unannounced import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study), marker) | {"study_sha256": args.study_sha256}))
    else:
        require(study.read_bytes() == encode(build(*inputs, marker)), "byte-identical unannounced-outage replay")
        print(args.study_sha256)


if __name__ == "__main__":
    main()
