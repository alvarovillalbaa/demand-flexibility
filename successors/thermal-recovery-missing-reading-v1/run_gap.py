"""Certify a robust peak with one announced absent stock reading."""

import argparse
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-reserve-energy-v1")
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-reserve-energy-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(PARENT))
import run_reserve as parent
from run_reserve import BandRecovery, claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup


def bind():
    plan = load(HERE / "protocol.json")
    pin = plan["reserve_receipt_sha256"]
    require(file_hash(RECEIPT) == pin, "pinned reserve-energy receipt")
    proof = load(RECEIPT)
    require(proof["byte_identical_replay"] and proof["status"] == proof["independent_audit"]["status"] == "PASS",
            "verified inherited recovery thresholds")
    for relative, expected in proof["files_sha256_relative_to_workspace"].items():
        path = ROOT / relative
        require(path.resolve() == path and path.is_relative_to(ROOT) and file_hash(path) == expected, "confined verified input")
    refs, earlier, local, prior_method = parent.bind()
    before = PARENT / "results/study.json"
    require(load(PARENT / "freeze.json") == prior_method and file_hash(PARENT / "freeze.json") == proof["freeze_sha256"]
            and file_hash(before) == proof["study_sha256"], "same recovery parent and result")
    files = ("protocol.json", "README.md", "run_gap.py", "audit_gap.py")
    method = {"study": plan["study"], "reserve_receipt_sha256": pin,
              "files_sha256": {name: file_hash(HERE / name) for name in files}}
    return plan, refs, earlier, local, method


def gap_constraints(r, capacity, minimum, normal, restricted, floors, top, k):
    """All scalar affine inequalities left >= right, plus request intervals."""
    m, n = minimum
    a, b = normal
    c, d = restricted
    l0 = floors[k]
    ax = [(Q(0), m), (-r, Q(0))]
    au = [(Q(0), a), (-r, capacity)]
    bx = [(Q(0), n)]
    bu = [(Q(0), b)]
    extra = []
    if k:
        l1 = floors[k - 1]
        ax.append((-r, (l1 - d) / r))
        bx.append((-r**2, l1 - r*c))
        extra.append(((r, c), (Q(0), Q(0))))
    if k >= 2:
        extra.append(((r**2, r*c+d), (Q(0), floors[k - 2])))
    relations = [*product(au, ax), *product(bu, bx), *extra]
    relations += [((-r**2, top), (r*sa+sb, r*ca+cb)) for (sa, ca), (sb, cb) in product(ax, bx)]
    relations += [((r*sa+sb, r*ca+cb), (-r**2, l0)) for (sa, ca), (sb, cb) in product(au, bu)]
    return relations, ax, bx


def projection(r, capacity, minimum, normal, restricted, floors, top, k):
    relations, _, _ = gap_constraints(r, capacity, minimum, normal, restricted, floors, top, k)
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


def prefix(r, capacity, minimum, normal, limited, bands):
    """Preimage with deterministic clipping and detection at the next reading."""
    before = []
    for k, ordinary in enumerate(bands):
        if ordinary is None:
            before.append(None)
            continue
        low, high = ordinary
        lo = max(Q(0), (low - normal)/r)
        if k:
            constrained = bands[k - 1]
            require(constrained is not None and constrained[0] <= low <= high <= constrained[1],
                    "nested optimal feasible domains")
            lo = max(lo, (constrained[0] - limited)/r)
        hi = min(capacity, (high - minimum)/r)
        before.append((lo, hi) if lo <= hi else None)
    return before


def missing(model, fresh, amounts, gap, budget):
    normal, limited = amounts
    r, capacity = model.store.retention, model.store.capacity
    i = gap - 1
    floors, top = fresh[i+2], model.upper[i+2]
    at_gap = [projection(r, capacity, model.minimum[i:i+2], normal[i:i+2], limited[i:i+2], floors, top, k)
              for k in range(budget+1)]
    bands = [at_gap]
    for j in reversed(range(i)):
        bands.append(prefix(r, capacity, model.minimum[j], normal[j], limited[j], bands[-1]))
    opening = bands[-1][budget]
    fits = opening is not None and opening[0] <= model.opening <= opening[1]
    return fits, bands[::-1]


def admissions(model, cap, budget, stop_at_first=False):
    table, obstruction = model.viability(cap, budget)
    if obstruction is not None:
        return []
    fresh, amounts = table
    fits = []
    for gap in range(1, model.n):
        if missing(model, fresh, amounts, gap, budget)[0]:
            fits.append(gap)
        elif stop_at_first:
            break
    return fits


def minimum_for_all(model, cap, budget, precision):
    original = admissions(model, cap, budget)
    if len(original) == model.n - 1:
        return original, [cap, cap], None
    higher = admissions(model, model.ceiling, budget)
    if len(higher) < model.n - 1:
        return original, None, sorted(set(range(1, model.n)) - set(higher))
    lo, hi = cap, model.ceiling
    while hi - lo > precision:
        mid = (lo + hi) / 2
        if len(admissions(model, mid, budget, True)) == model.n - 1:
            hi = mid
        else:
            lo = mid
    return original, [lo, hi], None


def planned_pair(model, fresh, normal, limited, i, start, budget):
    r = model.store.retention
    floors = fresh[i+2]
    _, a_bounds, b_bounds = gap_constraints(r, model.store.capacity, model.minimum[i:i+2], normal[i:i+2],
                                            limited[i:i+2], floors, model.upper[i+2], budget)
    target = floors[budget] - r**2*start
    a = max((target - normal[i+1])/r, *(s*start + b for s, b in a_bounds))
    b = max(target - r*a, *(s*start + c for s, c in b_bounds))
    require(all(m <= value <= n for m, n, value in zip(model.minimum[i:i+2], normal[i:i+2], (a, b), strict=True)),
            "common pair of commands inside nominal capacity")
    return a, b


def dispatch(model, cap, budget, missing_hour, locks):
    table, obstruction = model.viability(cap, budget)
    require(obstruction is None, "fresh rolling viability")
    fresh, amounts = table
    normal, limited = amounts
    possible, before_gap = missing(model, fresh, amounts, missing_hour, budget)
    require(possible, "opening reaches the announced blackout")
    r = model.store.retention
    stock, remaining, requests = [model.opening], [budget], []
    i = 0
    while i < model.n:
        before, k = stock[-1], remaining[-1]
        if i == missing_hour - 1:
            a, b = planned_pair(model, fresh, normal, limited, i, before, k)
            requests.extend((a, b))
            realized = [min(q, limited[j]) if j in locks else q for j, q in zip((i, i+1), (a, b), strict=True)]
            between = r*before+realized[0]
            after = r*between+realized[1]
            nominal = r*(r*before+a)+b
            losses = (r*max(Q(0), a-limited[i]), max(Q(0), b-limited[i+1]))
            explanations = [u+v for u, v in product((0, 1), repeat=2)
                            if u+v <= k and nominal-u*losses[0]-v*losses[1] == after]
            require(explanations, "resumed stock is explained by an admissible tape")
            rem = k-min(explanations)
            require(0 <= between <= model.store.capacity and fresh[i+2][rem] <= after <= model.upper[i+2],
                    "gap remains safe and resumed reading restores a viable stock")
            stock.extend((between, after))
            remaining.extend((None, rem))
            i += 2
            continue
        after_band = before_gap[i+1][k] if i < missing_hour-1 else (fresh[i+1][k], model.upper[i+1])
        retained = r*before
        requested = max(model.minimum[i], after_band[0]-retained)
        actual = min(requested, limited[i]) if i in locks else requested
        requests.append(requested)
        stock.append(retained+actual)
        left = k-(actual<requested)
        next_band = before_gap[i+1][left] if i < missing_hour-1 else (fresh[i+1][left], model.upper[i+1])
        require(model.minimum[i] <= requested <= normal[i] and next_band[0] <= stock[-1] <= next_band[1],
                "observed stock and request remain in the certified bands")
        remaining.append(left)
        i += 1
    return {"remaining_budget": remaining, "requested_increment_kWh_th": requests, "path": evaluate_stock(model.rows, model.store, stock)}


def witness_roster(plan, model, budget):
    if budget not in plan["witness_budgets"]:
        return []
    cases = []
    for gap in plan["witness_missing_hours"]:
        tapes = [(), (gap-1,), (gap,), (gap-1, gap), tuple(range(model.n-budget, model.n))]
        cases.extend((gap, tape) for tape in sorted(set(tapes)) if len(tape) <= budget)
    return cases


def build(plan, refs, earlier, local, marker):
    source, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    end, stop = (local[k] for k in ("event_end_hour", "recovery_end_hour"))
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    scenarios = {}
    precision = Q(plan["cap_enclosure_width_kW"])
    for case in source["cases"]:
        tag = case["scenario_id"]
        store, rows, base, treated = setup(case, {a: programs[tag, a] for a in ("baseline", "treatment")})
        baseline = [r["electrical_kw"] for r in base[end:stop]]
        band = tuple(map(Q, earlier["scenarios"][tag]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(rows[end:stop], baseline, store, round_stock(treated[end-1]["store_kwh"]), band)
        cases = []
        prior = local["scenarios"][tag]["cases"]
        for row in prior:
            k, peak = row["allowed_locked_hours"], row["minimum_peak_kW"]
            cases.append({"allowed_locked_hours": k, "fresh_minimum_kW": peak})
            if peak is None:
                cases[-1]["status"] = "excluded_with_fresh_stock"
                continue
            original, bracket, excluded = minimum_for_all(model, Q(peak), k, precision)
            witnesses = [{"missing_hour": hour, "lock_hours": tape, **dispatch(model, bracket[1], k, hour, set(tape))}
                         for hour, tape in witness_roster(plan, model, k)] if bracket else []
            cases[-1].update({"status": "excluded_at_full_plant" if bracket is None else "same_exact_minimum" if bracket[0] == bracket[1] else "increased",
                              "admitted_missing_hours_at_fresh_cap": original, "minimum_for_all_missing_hours_kW": bracket,
                              "excluded_missing_hours_at_full_plant": excluded, "witnesses": witnesses})
        scenarios[tag] = {"cases": cases}
    return marker | {"event_end_hour": end, "recovery_end_hour": stop, "scenarios": scenarios}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh missing-reading study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned missing-reading method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        claim(study, build(*inputs, marker))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned missing-reading result")
    if args.action == "audit":
        from audit_gap import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study), marker) | {"study_sha256": args.study_sha256}))
    else:
        require(study.read_bytes() == encode(build(*inputs, marker)), "byte-identical missing-reading replay")
        print(args.study_sha256)


if __name__ == "__main__":
    main()
