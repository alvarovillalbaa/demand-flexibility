"""Minimize predetermined stock-read slots for synthetic thermal recovery."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-meter-backup-v1")
RECEIPT = OWNER / "docs/results/2026/12-04/thermal-recovery-meter-backup-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0, str(PARENT))
import run_backup as parent
from run_backup import Band, BandRecovery, claim, contains, encode, file_hash, load, require, round_stock, setup, step
from run_meter import command_limits


def bind():
    plan = load(HERE / "protocol.json")
    receipt = load(RECEIPT)
    pin = plan["backup_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"] and receipt["gitless"] and
            receipt["independent_audit"]["status"] == receipt["status"] == "PASS", "verified adaptive backup baseline")
    sources = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)): pin}
    for path, want in sources.items():
        source = ROOT / path
        require(source.resolve() == source and path.split("/", 1)[0] in {OWNER.name, "thermal-efficiency"}
                and file_hash(source) == want, "confined pinned backup and producer bytes")
    inherited, refs, earlier, local, _, method = parent.bind()
    previous = parent.OUT / "study.json"
    require(load(parent.FREEZE) == method and file_hash(parent.FREEZE) == receipt["freeze_sha256"]
            and file_hash(previous) == receipt["study_sha256"], "same audited adaptive thresholds")
    files = ("README.md", "protocol.json", "run_calendar.py", "audit_calendar.py")
    freeze = {"study": plan["study"], "source_sha256": sources, "files_sha256": {n: file_hash(HERE / n) for n in files}}
    return inherited, refs, earlier, local, load(previous), freeze


@dataclass(frozen=True)
class Case:
    model: BandRecovery
    increments: list
    restrictions: int
    adaptive: int

    def terminal(self):
        return ((Band(self.model.target, self.model.upper[-1]),),) * (self.restrictions + 1)

    def preceding(self, hour, after, reserved):
        branches = step(self.model, self.increments, hour, self.restrictions, after, after if reserved else None)
        return tuple(tuple(band) for band in branches)

    def opening(self, calendar):
        table = self.terminal()
        for i in reversed(range(self.model.n)):
            table = self.preceding(i, table, i in calendar)
        return table[self.restrictions]


def mandatory_hours(case):
    entire = set(range(case.model.n))
    if not case.adaptive:
        return set()
    return {i for i in entire if not contains(case.opening(entire - {i}), case.model.opening)}


def covers(outer, inner):
    """Both unions contain ordered, disjoint, maximally joined intervals."""
    next_outer = iter(outer)
    bound = next(next_outer, None)
    for component in inner:
        edge = component.hi, not component.right_open
        while bound is not None and (bound.hi, not bound.right_open) < edge:
            bound = next(next_outer, None)
        if bound is None or (bound.lo, bound.left_open) > (component.lo, component.left_open):
            return False
    return True


def minimum_calendar(cases, mandatory, n):
    active = tuple(case for case in cases if case.adaptive)
    if not active:
        return ()
    frontier = [((), tuple(case.terminal() for case in active))]
    for i in reversed(range(n)):
        first = [max(0, case.restrictions - i) for case in active]
        options = {}
        for slots, tail in frontier:
            for reserved in ((True,) if i in mandatory else (False, True)):
                after = tuple(case.preceding(i, vector, reserved) for case, vector in zip(active, tail, strict=True))
                footprint = tuple(union for vector, start in zip(after, first, strict=True) for union in vector[start:])
                calendar = (i,) + slots if reserved else slots
                if footprint not in options or (len(calendar), calendar) < options[footprint][:2]:
                    options[footprint] = (len(calendar), calendar, after)
        ordered = sorted(options.items(), key=lambda entry: entry[1][:2])
        if i == 0:
            for unions, (_, calendar, _) in ordered:
                if all(contains(band, case.model.opening) for band, case in zip(unions, active, strict=True)):
                    return calendar
            raise ValueError("a full fixed calendar must be feasible")
        frontier = []
        kept = []
        for unions, (_, calendar, after) in ordered:
            if any(all(covers(larger, smaller) for larger, smaller in zip(other, unions, strict=True)) for other in kept):
                continue
            kept.append(unions)
            frontier.append((calendar, after))
    raise ValueError("recovery requires a positive horizon")


def describe(cases, required, n, search=None):
    calendar = minimum_calendar(cases if search is None else search, required, n)
    unions = [case.opening(calendar) for case in cases]
    require(all(contains(band, case.model.opening) for band, case in zip(unions, cases, strict=True)), "calendar covers each original case")
    return {"reserved_hours": calendar, "mandatory_hours": sorted(required), "minimum_slots": len(calendar),
            "maximum_adaptive_minimum": max(case.adaptive for case in cases), "opening_bands_kWh_th": unions}


def build(plan, refs, earlier, local, before, marker):
    producer, archive = (load(refs[k], exact=True) for k in ("EN-04", "EN-05"))
    start, stop = (local[key] for key in ("event_end_hour", "recovery_end_hour"))
    n = stop - start
    programs = {(p["scenario_id"], p["arm_id"]): p for p in archive["programs"]}
    cases = {}
    for plant in producer["cases"]:
        name = plant["scenario_id"]
        store, tape, base, treated = setup(plant, {arm: programs[name, arm] for arm in ("baseline", "treatment")})
        terminal = tuple(map(Q, earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(tape[start:stop], [r["electrical_kw"] for r in base[start:stop]], store,
                             round_stock(treated[start - 1]["store_kwh"]), terminal)
        for label in plan["registered_cap_labels"]:
            prior = before["scenarios"][name][label]
            for e, record in prior["cases"].items():
                increments = command_limits(model, Q(prior["cap_kW"]), Q(e) / 1000)
                cases[name, label, e] = Case(model, increments, record["fresh_restriction_hours"], record["minimum_backups"])

    mandatory = {key: mandatory_hours(case) for key, case in cases.items()}

    def report(keys, search=None):
        result = describe([cases[key] for key in keys], set().union(*(mandatory[key] for key in keys)), n, search)
        return result | {"members": keys}

    keys = sorted(cases)
    cap_groups = {label: {e: report([key for key in keys if key[1:] == (label, e)]) for e in plan["meter_halfwidth_W"]}
                  for label in plan["registered_cap_labels"]}
    most_error = str(max(map(int, plan["meter_halfwidth_W"])))
    all_cases = report(keys, [cases[key] for key in keys if key[2] == most_error])
    return marker | {"recovery_hours": n, "case_calendars": [report([key]) for key in keys],
                     "shared_by_cap_and_meter": cap_groups, "shared_across_all_cases": all_cases}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("seal", "capture", "replay", "audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh fixed calendar study")
        claim(FREEZE, method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned fixed calendar method")
    marker = {"study": method["study"], "freeze_sha256": args.freeze_sha256}
    first, study = OUT / "first-attempt.json", OUT / "study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first, marker)
        with study.open("xb") as out:
            out.write(encode(build(*inputs, marker)))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned fixed calendar result")
    if args.action == "replay":
        require(encode(build(*inputs, marker)) == study.read_bytes(), "byte-identical fixed calendar replay")
        print(args.study_sha256)
    else:
        from audit_calendar import audit
        sys.stdout.buffer.write(encode(audit(*inputs, load(study), marker) | {"study_sha256": args.study_sha256}))


if __name__ == "__main__":
    main()
