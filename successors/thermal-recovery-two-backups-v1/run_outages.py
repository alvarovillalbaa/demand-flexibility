"""Verify fixed thermal recovery calendars under two backup outages."""

import argparse
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-calendar-loss-v1")
RECEIPT = OWNER / "docs/results/2026/12-04/thermal-recovery-calendar-loss-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(PARENT))
import run_loss as parent
from run_loss import claim, covers, encode, file_hash, load, meet, prepare, require, restriction_hours


def bind():
    plan = load(HERE / "protocol.json")
    receipt = load(RECEIPT)
    pin = plan["one_outage_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"] and receipt["gitless"]
            and receipt["status"] == receipt["independent_audit"]["status"] == "PASS", "certified one-outage predecessor")
    sources = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)): pin}
    for path, digest in sources.items():
        src = ROOT / path
        require(src.resolve() == src and path.split("/", 1)[0] in {OWNER.name, "thermal-efficiency"}
                and file_hash(src) == digest, "confined verified thermal and calendar bytes")
    inherited, refs, earlier, local, backup, _, old = parent.bind()
    before = parent.OUT / "study.json"
    require(load(parent.FREEZE) == old and file_hash(parent.FREEZE) == receipt["freeze_sha256"]
            and file_hash(before) == receipt["study_sha256"], "same one-outage results")
    names = ("README.md", "protocol.json", "run_outages.py", "audit_outages.py")
    method = {"study": plan["study"], "source_sha256": sources, "files_sha256": {p: file_hash(HERE / p) for p in names}}
    return plan, refs, earlier, local, backup, load(before), method


def opening_vectors(case, slots):
    nominal = one = adjacent = twice = next_only = case.terminal()
    for i in reversed(range(case.model.n)):
        booked = i in slots

        @lru_cache(maxsize=12)
        def pre(vector, reserved):
            return case.preceding(i, vector, reserved)

        intact = pre(nominal, booked)
        if booked:
            miss = pre(nominal, False)
            one, twice, adjacent, next_only = (
                meet(pre(one, True), miss),
                meet(pre(twice, True), pre(one, False)),
                meet(pre(adjacent, True), pre(next_only, False)),
                meet(intact, miss),
            )
        else:
            one, twice, adjacent = (pre(v, False) for v in (one, twice, adjacent))
            next_only = intact
        nominal = intact
    return {"none": nominal, "one": one, "adjacent_two": adjacent, "any_two": twice}


def calendars(mandatory, n):
    free = sorted(set(range(n)) - set(mandatory))
    for count in range(len(free) + 1):
        for extra in combinations(free, count):
            yield tuple(sorted((*mandatory, *extra)))


def build(plan, refs, earlier, local, backup, before, marker):
    cases, meters, n = prepare(refs, earlier, local, backup)
    old = {tuple(row["case"]): row for row in before["cases"]}
    require(len(cases) == 24 and old.keys() == cases.keys() and before["recovery_hours"] == n, "complete inherited case set")
    shared = {tuple(row["calendars"]["shared_all"]["reserved_hours"]) for row in old.values()}
    original = before["hardened_common_calendar"]
    require(len(shared) == 1 and len(original["optimal_calendars"]) == 1, "unique original shared schedules")
    labelled = {"previous_twenty": shared.pop(), "previous_twenty_two": tuple(original["optimal_calendars"][0]),
                "every_hour": tuple(range(n))}
    mandatory = tuple(original["mandatory_hours"])
    require(mandatory == labelled["previous_twenty_two"] and len(mandatory) == original["minimum_slots"],
            "inherited lower bound specifies every slot of the one-outage optimum")

    @lru_cache(maxsize=24 * 7)
    def evaluate(key, slots):
        case = cases[key]
        vectors = opening_vectors(case, frozenset(slots))
        require(list(vectors) == plan["outage_modes"], "registered outage modes")
        chain = tuple(vectors.values())
        for outer, inner in zip(chain, chain[1:]):
            require(all(covers(a, b) for a, b in zip(outer, inner, strict=True)), "opening-state inclusion by outage class")
        guarantees = {mode: restriction_hours(case, v) for mode, v in vectors.items()}
        require(guarantees["any_two"] >= meters[key], "meter-only fallback remains attainable")
        return {"guaranteed_hours": guarantees, "opening_kWh_th": vectors}

    all_scores = {key: evaluate(key, labelled["every_hour"])["guaranteed_hours"] for key in cases}
    candidates = tuple(calendars(mandatory, n))
    trials = {}
    for slots in candidates:
        failures = {name: None for name in plan["calendar_objectives"]}
        for key in sorted(cases):
            actual = evaluate(key, slots)["guaranteed_hours"]
            for name, modes in plan["calendar_objectives"].items():
                if failures[name] is None:
                    loss = next((mode for mode in modes if actual[mode] < all_scores[key][mode]), None)
                    if loss is not None:
                        failures[name] = {"case": key, "mode": loss, "attained": actual[loss], "target": all_scores[key][loss]}
        trials[slots] = failures
    optima = {}
    for name in plan["calendar_objectives"]:
        feasible = [slots for slots in candidates if trials[slots][name] is None]
        require(bool(feasible), "every-hour calendar attains target")
        size = min(map(len, feasible))
        optima[name] = {"minimum_slots": size, "calendars": [slots for slots in feasible if len(slots) == size]}

    # Score each distinct calendar once in the complete case table.
    calendar_pool = tuple(sorted(set(labelled.values()) | set(candidates), key=lambda x: (len(x), x)))
    rows = []
    for key in sorted(cases):
        for label, slots in labelled.items():
            saved = old[key]["calendars"][{"previous_twenty": "shared_all", "previous_twenty_two": "hardened"}.get(label, label)]
            current = evaluate(key, slots)
            require(current["guaranteed_hours"]["none"] == saved["nominal_hours"]
                    and current["guaranteed_hours"]["one"] == saved["before_command_hours"]
                    and encode(current["opening_kWh_th"]["one"]) == encode(saved["before_command_opening_kWh_th"]),
                    "identical original one-outage values and opening bands")
        rows.append({"case": key, "scores": [evaluate(key, slots) for slots in calendar_pool]})
    return marker | {"recovery_hours": n, "mandatory_hours": mandatory, "reference_calendars": labelled,
                     "calendar_pool": calendar_pool, "optima": optima,
                     "trials": [{"slots": s, "first_failed_case": trials[s]} for s in candidates], "cases": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh two-outage study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned two-outage method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        claim(study, build(*inputs, marker))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned two-outage outcome")
    if args.action == "replay":
        require(encode(build(*inputs, marker)) == study.read_bytes(), "byte-identical two-outage replay")
        print(args.study_sha256)
    else:
        from audit_outages import audit
        proof = audit(*inputs, load(study), marker)
        sys.stdout.buffer.write(encode(proof | {"study_sha256": args.study_sha256}))


if __name__ == "__main__":
    main()
