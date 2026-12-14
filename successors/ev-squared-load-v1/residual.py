"""Test necessary thermal constraints on the remaining schedule roles."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations
import json

import study
from verify_study import feasible_charge, verify_proxy


def waterfill(weight, centre, cap, energy):
    breaks = sorted({w * c for w, c in zip(weight, centre, strict=True)} |
                    {w * (c + h) for w, c, h in zip(weight, centre, cap, strict=True)})

    def used(level):
        return [min(h, max(Q(0), level / w - c)) for w, c, h in zip(weight, centre, cap, strict=True)]

    if not energy:
        return [Q(0)] * len(cap)
    if energy == sum(cap):
        return list(cap)
    previous, last = breaks[0], Q(0)
    for knot in breaks[1:]:
        mass = sum(used(knot))
        if last < energy <= mass:
            return used(previous + (knot - previous) * (energy - last) / (mass - last))
        previous, last = knot, mass
    raise ValueError("weighted source fits registered headroom")


def anchor(proof, plan):
    ordered = [(Q(t), Q(proof["anchor_changes_kW2"][t])) for t in plan["retention_anchors"] if t != "0"]
    positive = [(a, v) for a, v in ordered if v > 0]
    if positive:
        return max(positive, key=lambda x: x[1])[0]
    for leaf in proof["leaves"]:
        if leaf["sign"] == "higher":
            return Q(2 * leaf["index"] + 1, 1 << (leaf["depth"] + 1))
    for trial in proof["refinements"]:
        if trial["status"] == "raised":
            return Q(trial["retention"])
    study.need(Q(proof["anchor_changes_kW2"]["0"]) > 0, "exact zero-only witness")
    return None


def solve_role(plan, supplement, data, earlier, toolkit):
    _, audit, thermal, refine, _, _, _ = toolkit
    ev, base, _, jobs, limits, _, _ = data
    observed = {b: study.applied(c, ev) for b, c in base.items()}
    recorded = {b: thermal.losses(v) for b, v in observed.items()}
    constraints = {}
    for variant in earlier["variants"].values():
        charge = list(map(Q, variant["schedule_kWh"]))
        for name, proof in variant["thermal"].items():
            if proof["status"] != "raised":
                continue
            a = anchor(proof, plan)
            if a is None:
                continue
            curves = thermal.losses(study.applied(base[name], charge))
            j = max(range(24), key=lambda i: thermal.horner(curves[i], a))
            key = name, a, j
            if key not in constraints:
                norm = sum(a ** i for i in range(24))
                weights = [a ** ((j - i) % 24) / norm for i in range(24)]
                constraints[key] = weights, audit.periodic(observed[name], a)
    all_constraints = list(constraints)
    evidence = [{"boundary": k, "retention": a, "hour": hr, "limit_kW2": constraints[k, a, hr][1]}
                for k, a, hr in all_constraints]

    def violation(x, key):
        weights, limit = constraints[key]
        return sum(w * l ** 2 for w, l in zip(weights, study.applied(base[key[0]], x), strict=True)) - limit

    combinations_to_test = [(key, None, Q(0)) for key in all_constraints]
    combinations_to_test.extend((a, b, Q(w)) for a, b in combinations(all_constraints, 2)
                                for w in supplement["pair_weights"])
    seen = set()
    tried_curves = 0
    for count, (left, right, blend) in enumerate(combinations_to_test, 1):
        weights, background = constraints[left][0], base[left[0]]
        if right is None:
            coeff = weights
            mean = background
        else:
            other = constraints[right][0]
            coeff = [(1 - blend) * a + blend * b for a, b in zip(weights, other, strict=True)]
            mean = [((1 - blend) * a * u + blend * b * v) / w
                    for a, b, u, v, w in zip(weights, other, background, base[right[0]], coeff, strict=True)]
        charge = [Q(0)] * 24
        for first, _, end, energy, _ in jobs:
            charge[first:end] = waterfill(coeff[first:end], mean[first:end], limits[first:end], energy)
        feasible_charge(charge, [(range(first, end), energy, rate) for first, _, end, energy, rate in jobs], limits)
        for start, _, stop, _, _ in jobs:
            donors = [coeff[i] * (mean[i] + charge[i]) for i in range(start, stop) if charge[i]]
            receivers = [coeff[i] * (mean[i] + charge[i]) for i in range(start, stop) if charge[i] < limits[i]]
            study.need(not donors or not receivers or max(donors) <= min(receivers), "optimal weighted marginal order")
        v = (1 - blend) * violation(charge, left)
        if right is not None:
            v += blend * violation(charge, right)
        if v > 0:
            return {"status": "incompatible_under_hard_caps", "tested_objectives": count, "tested_full_curves": tried_curves,
                    "constraints": evidence, "positive_lower_bound_kW2": v, "schedule_kWh": charge,
                    "left_index": all_constraints.index(left), "right_index": None if right is None else all_constraints.index(right),
                    "right_weight": blend}
        if tuple(charge) in seen:
            continue
        seen.add(tuple(charge))
        if any(violation(charge, key) > 0 for key in all_constraints):
            continue
        tried_curves += 1
        proofs = {}
        for b in observed:
            after = study.applied(base[b], charge)
            proof = study.heating(observed[b], after, thermal, refine, plan)
            _, _, outcome = verify_proxy(audit, plan, observed[b], after, json.loads(study.encode(proof)))
            if outcome != "certified_nonincrease":
                break
            proofs[b] = proof
        if len(proofs) == 2:
            return {"status": "jointly_certified", "tested_objectives": count, "tested_full_curves": tried_curves,
                    "constraints": evidence, "schedule_kWh": charge, "thermal": proofs}
    return {"status": "unresolved", "tested_objectives": len(combinations_to_test), "tested_full_curves": tried_curves,
            "constraints": evidence}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    args = cli.parse_args()
    here = study.HERE
    p = study.load(here / "residual-protocol.json")
    base_path = here / "results/study.json"
    study.need(study.sha(here / "freeze.json") == p["base_freeze_sha256"]
               and study.sha(base_path) == p["base_study_sha256"], "pin and retain the first study")
    for name, digest in study.load(here / "freeze.json")["files_sha256"].items():
        study.need(study.sha(here / name) == digest, "unchanged predecessor code")
    plan = study.load(here / "protocol.json")
    original = study.bind(plan)
    freeze = here / "residual-freeze.json"
    baseline = {"study": p["study"], "frozen_before_residual_proof": True,
                "files_sha256": {n: study.sha(here / n) for n in ("residual.py", "residual-protocol.json")}}
    if args.mode == "freeze":
        with freeze.open("xb") as stream:
            stream.write(study.encode(baseline))
        print(study.sha(freeze))
        return
    study.need(study.sha(freeze) == args.freeze_sha256 and study.load(freeze) == baseline, "frozen supplemental rule")

    def retain(name, data):
        path = here / "results" / name
        raw = study.encode(data)
        if args.mode == "capture":
            with path.open("xb") as stream:
                stream.write(raw)
        else:
            study.need(path.read_bytes() == raw, "exact residual replay")

    retain("residual-first-attempt.json", {"freeze_sha256": args.freeze_sha256, "exclusive": True})
    rows = []
    for (day, role, data), predecessor in zip(study.input_roles(plan, original), study.load(base_path)["days"], strict=True):
        study.need(day == predecessor["day"] and role == predecessor["status"], "same cohort")
        if role == "analyzed":
            for extension, prior in predecessor["extensions"].items():
                if prior["selected"] is None:
                    rows.append({"day": day, "extension": extension,
                                 **solve_role(plan, p, data[extension], prior, original)})
    result = {"study": p["study"], "rows": rows, "counts": Counter(row["status"] for row in rows)}
    retain("residual.json", result)
    print(study.encode({"status": "PASS", "rows": len(rows), "counts": result["counts"],
                        "sha256": study.sha(here / "results/residual.json")}).decode().strip())


if __name__ == "__main__":
    main()
