"""Certify thermal recovery with one failed scheduled backup stock read."""

import argparse
from fractions import Fraction as Q
from itertools import combinations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-fixed-calendar-v1")
RECEIPT = OWNER / "docs/results/2026/12-04/thermal-recovery-fixed-calendar-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(PARENT))
import run_calendar as parent
from run_backup import BandRecovery, claim, combine, contains, encode, file_hash, intersection, load, require, round_stock, setup
from run_calendar import Case, covers
from run_meter import command_limits


def bind():
    plan = load(HERE / "protocol.json")
    receipt = load(RECEIPT)
    pin = plan["calendar_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"] and receipt["gitless"] and
            receipt["independent_audit"]["status"] == receipt["status"] == "PASS", "verified fixed calendar baseline")
    sources = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)): pin}
    for path, want in sources.items():
        source = ROOT / path
        require(source.resolve() == source and path.split("/", 1)[0] in {OWNER.name, "thermal-efficiency"}
                and file_hash(source) == want, "confined pinned calendar and producer bytes")
    inherited, refs, earlier, local, backup, method = parent.bind()
    before = parent.OUT / "study.json"
    require(load(parent.FREEZE) == method and file_hash(parent.FREEZE) == receipt["freeze_sha256"]
            and file_hash(before) == receipt["study_sha256"] and plan["outage_budget"] == 1, "same audited fixed calendars and one loss")
    files = ("README.md", "protocol.json", "run_loss.py", "audit_loss.py")
    freeze = {"study": plan["study"], "source_sha256": sources, "files_sha256": {n: file_hash(HERE / n) for n in files}}
    return inherited, refs, earlier, local, backup, load(before), freeze


def meet(first, second):
    return tuple(tuple(combine(intersection(a, b) for a in left for b in right))
                 for left, right in zip(first, second, strict=True))


def restriction_hours(case, vector):
    return max(k for k, band in enumerate(vector) if contains(band, case.model.opening))


def causal(case, slots):
    n = case.model.n
    ready = case.terminal()
    nominal = [None] * n + [ready]
    for i in reversed(range(n)):
        booked = i in slots
        ready = case.preceding(i, ready, booked)
        if booked:
            ready = meet(ready, case.preceding(i, nominal[i + 1], False))
        nominal[i] = case.preceding(i, nominal[i + 1], booked)
    return nominal, ready


def evaluate(case, slots, meter):
    nominal, early = causal(case, slots)
    announced = nominal[0]
    omitted = {}
    for last in sorted(slots):
        path = case.preceding(last, nominal[last + 1], False)
        for i in reversed(range(last)):
            path = case.preceding(i, path, i in slots)
        omitted[last] = restriction_hours(case, path)
        announced = meet(announced, path)
    for m, r, a in zip(meter, early, announced, strict=True):
        require(covers(a, r) and covers(r, m), "notice obeys the information hierarchy")
    return {"reserved_hours": sorted(slots), "nominal_hours": restriction_hours(case, nominal[0]),
            "before_command_hours": restriction_hours(case, early), "before_recovery_hours": restriction_hours(case, announced),
            "omission_hours_guaranteed": omitted, "before_command_opening_kWh_th": early, "before_recovery_opening_kWh_th": announced}


def prepare(refs, earlier, local, backup):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    start, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    cases, meters = {}, {}
    for plant in producer["cases"]:
        name = plant["scenario_id"]
        store, tape, base, treated = setup(plant, {arm: programs[name, arm] for arm in ("baseline", "treatment")})
        terminal = tuple(map(Q, earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(tape[start:stop], [r["electrical_kw"] for r in base[start:stop]], store,
                             round_stock(treated[start - 1]["store_kwh"]), terminal)
        for label, saved in backup["scenarios"][name].items():
            for e, prior in saved["cases"].items():
                key = name, label, e
                increments = command_limits(model, Q(saved["cap_kW"]), Q(e) / 1000)
                cases[key] = Case(model, increments, prior["fresh_restriction_hours"], prior["minimum_backups"])
                meters[key] = prior["meter_only_restriction_hours"]
    return cases, meters, stop - start


def harden(cases, hours, common):
    active = {key: case for key, case in cases.items() if case.adaptive}
    ceilings = {key: restriction_hours(case, causal(case, hours)[1]) for key, case in active.items()}

    def rejected(slots):
        for key, case in active.items():
            nominal, available = causal(case, slots)
            if restriction_hours(case, nominal[0]) != case.restrictions or restriction_hours(case, available) != ceilings[key]:
                return key
        return None

    inherited = set(common["mandatory_hours"])
    forced = {}
    for i in sorted(hours - inherited):
        reason = rejected(hours - {i})
        if reason is not None:
            forced[i] = reason
    mandatory = inherited.union(forced)
    for size in range(max(len(mandatory), common["minimum_slots"]), len(hours) + 1):
        feasible = [sorted(mandatory.union(extra)) for extra in combinations(sorted(hours - mandatory), size - len(mandatory))
                    if rejected(mandatory.union(extra)) is None]
        if feasible:
            return {"minimum_slots": size, "mandatory_hours": sorted(mandatory), "new_mandatory_witnesses": forced,
                    "optimal_calendars": feasible}
    raise ValueError("the every-hour calendar must attain its own bound")


def build(plan, refs, earlier, local, backup, before, marker):
    cases, meters, n = prepare(refs, earlier, local, backup)
    require(len(cases) == len(before["case_calendars"]) == len(plan["registered_cap_labels"]) * len(plan["meter_halfwidth_W"]) * 3,
            "complete inherited calendar study")
    hours = set(range(n))
    common = before["shared_across_all_cases"]
    hardened = harden(cases, hours, common)
    individual = {tuple(row["members"][0]): row["reserved_hours"] for row in before["case_calendars"]}
    rows = []
    for key, case in sorted(cases.items()):
        _, label, e = key
        nominal, meter = causal(case, set())
        require(restriction_hours(case, nominal[0]) == meters[key], "pinned meter-only guarantee under post-command notice")
        fixed = {"individual": individual[key], "shared_cap": before["shared_by_cap_and_meter"][label][e]["reserved_hours"],
                 "shared_all": common["reserved_hours"], "hardened": hardened["optimal_calendars"][0], "every_hour": sorted(hours)}
        cache = {}
        scores = {}
        for arm, slots in fixed.items():
            schedule = tuple(slots)
            if schedule not in cache:
                cache[schedule] = evaluate(case, frozenset(slots), meter)
            scores[arm] = cache[schedule]
        require(all(score["nominal_hours"] == case.restrictions for score in scores.values()) and
                scores["hardened"]["before_command_hours"] == scores["every_hour"]["before_command_hours"], "all reported safeguards attained")
        rows.append({"case": key, "restriction_target_hours": case.restrictions, "after_command_hours": meters[key],
                     "after_command_opening_kWh_th": meter, "calendars": scores})
    return marker | {"recovery_hours": n, "hardened_common_calendar": hardened, "cases": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh calendar loss study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned calendar loss method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        with study.open("xb") as out:
            out.write(encode(build(*inputs, marker)))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned calendar loss result")
    if args.action == "replay":
        require(encode(build(*inputs, marker)) == study.read_bytes(), "byte-identical calendar loss replay")
        print(args.study_sha256)
    else:
        from audit_loss import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study), marker) | {"study_sha256": args.study_sha256}))


if __name__ == "__main__":
    main()
