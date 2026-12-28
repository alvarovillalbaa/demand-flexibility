"""Certify minimum exact backup reads under a bounded delivered-power meter."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-meter-readout-v1")
RECEIPT = OWNER / "docs/results/2026/12-03/thermal-recovery-meter-readout-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"

sys.path.insert(0,str(PARENT))
import run_meter as parent
from run_meter import (Band, BandRecovery, claim, combine, command_limits, contains, encode, evaluate_stock,
                       file_hash, intersection, load, power_of, preimage, require, round_stock, setup)


def bind():
    plan = load(HERE/"protocol.json")
    receipt = load(RECEIPT)
    pin = plan["meter_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"] and receipt["gitless"] and
            receipt["independent_audit"]["status"] == receipt["status"] == "PASS", "verified exact-meter baseline")
    paths = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)):pin}
    for path, want in paths.items():
        src = ROOT/path
        require(src.resolve() == src and path.split("/",1)[0] in {OWNER.name,"thermal-efficiency"}
                and file_hash(src) == want, "confined pinned meter and producer bytes")
    inherited, refs, earlier, local, two, method = parent.bind()
    before = PARENT/"results/study.json"
    require(load(parent.FREEZE) == method and file_hash(parent.FREEZE) == receipt["freeze_sha256"]
            and file_hash(before) == receipt["study_sha256"] and inherited["cap_labels"] == plan["registered_cap_labels"],
            "same verified meter outcomes and caps")
    files = ("README.md","protocol.json","run_backup.py","audit_backup.py")
    method = {"study":plan["study"], "source_sha256":paths,"files_sha256":{n:file_hash(HERE/n) for n in files}}
    return plan, refs, earlier, local, load(before), method


def modes(model, quantities, i, count, exact, backup):
    clip,high,split,_ = quantities[i]
    yield "common", Band(model.minimum[i],clip if count else high), exact[count], None
    if not count:
        return
    if high > split:
        yield "decoded", Band(split,high,True), exact[count], exact[count-1]
    stop = min(high,split)
    if backup is not None and stop > clip:
        yield "backup", Band(clip,stop,True), backup[count], backup[count-1]


def step(model, quantities, i, kmax, exact, backup=None):
    clip = quantities[i][0]
    r = model.store.retention
    current = Band(Q(0),model.upper[i])
    line = []
    for k in range(kmax+1):
        viable = []
        for _,cmd,normal,limited in modes(model,quantities,i,k,exact,backup):
            for after in normal:
                n = preimage(after,cmd,r)
                if limited is None:
                    viable.append(intersection(current,n))
                else:
                    for child in limited:
                        viable.append(intersection(current,n,preimage(child,Band(clip,clip),r)))
        line.append(combine(viable))
    return line


def adaptive(model, quantities, base, kmax, maximum):
    tables = [base]
    while not contains(tables[-1][0][kmax],model.opening) and len(tables)-1 < maximum:
        previous = tables[-1]
        new = [None]*model.n+[previous[-1]]
        for i in reversed(range(model.n)):
            new[i] = step(model,quantities,i,kmax,new[i+1],previous[i+1])
        tables.append(new)
    return tables


def fixed_one(model, quantities, base, budget):
    result = []
    for slot in range(model.n):
        block = step(model,quantities,slot,budget,base[slot+1],base[slot+1])
        for i in reversed(range(slot)):
            block = step(model,quantities,i,budget,block)
        result.append(block[budget])
    return result


def action(model, quantities, tables, i, budget, backups, stock):
    exact = tables[backups][i+1]
    backup = tables[backups-1][i+1] if backups else None
    r = model.store.retention*stock
    clip = quantities[i][0]
    for mode,cmd,normal,limited in modes(model,quantities,i,budget,exact,backup):
        if limited is not None and not contains(limited,r+clip):
            continue
        for after in normal:
            candidates = intersection(cmd,Band(after.lo-r,after.hi-r,after.left_open,after.right_open))
            if candidates is not None:
                u = (candidates.lo+candidates.hi)/2 if candidates.left_open else candidates.lo
                return u,mode
    raise ValueError("a viable recovery needs a certifiable command")


def witness(model, cap, e, k0, j0, quantities, tables, restrictions):
    k,j = k0,j0
    paths = [model.opening]
    trace = []
    s = model.store
    for i,h in enumerate(model.rows):
        command,mode = action(model,quantities,tables,i,k,j,paths[-1])
        clip = quantities[i][0]
        actual = min(command,clip) if i in restrictions else command
        choices = {command,min(command,clip)} if k else {command}

        def electrical(increment):
            heat = h.heat+(increment/s.charge_eff if increment >= 0 else increment*s.discharge_eff)
            return power_of(heat,h,s)

        if mode == "backup":
            reading = sum(electrical(v) for v in choices)/2
        else:
            reading = electrical(actual)+(-1)**i*e
        possible = {u for u in choices if abs(electrical(u)-reading) <= e}
        after = s.retention*paths[-1]+actual
        backup_read = after if len(possible)>1 else None
        require(actual in possible and (backup_read is not None) == (mode == "backup") and
                electrical(actual) <= (min(cap,model.baseline[i]) if i in restrictions else cap), "valid worst-case meter observation")
        trace.append({"command_increment_kWh_th":command,"meter_report_kW":reading,"backup_stock_kWh_th":backup_read,
                      "restrictions_before":k,"backups_before":j})
        k -= int(actual < command)
        j -= int(backup_read is not None)
        require(min(k,j) >= 0 and contains(tables[j][i+1][k],after), "exact reconstructed stock remains viable")
        paths.append(after)
    return {"restricted_hours":sorted(restrictions),"backup_reads_used":j0-j,"trace":trace,
            "path":evaluate_stock(model.rows,s,paths)}


def solve_case(plan, model, cap, inherited, e):
    k = inherited["fresh_maximum_restrictions"]
    base, quantities = parent.solve(model,cap,e,k)
    meter_only = max(count for count,band in enumerate(base[0]) if contains(band,model.opening))
    require(meter_only == inherited["probes"][str(e)]["maximum_restrictions"], "same meter-only baseline")
    layers = adaptive(model,quantities,base,k,min(plan["stock_read_cap"],model.n))
    j = len(layers)-1
    require(contains(layers[-1][0][k],model.opening), "allowing one exact backup each hour includes exact-stock feasibility")
    values = fixed_one(model,quantities,base,k) if j == 1 else None
    if values is None:
        eligible = list(range(model.n)) if j == 0 else []
    else:
        eligible = [i for i,band in enumerate(values) if contains(band,model.opening)]
    examples = [set(range(k)), set(range(model.n-k,model.n))]
    return {"fresh_restriction_hours":k,"meter_only_restriction_hours":meter_only,"minimum_backups":j,
            "adaptive_opening_by_backup_budget_kWh_th":[t[0][k] for t in layers],
            "one_fixed_slot_opening_kWh_th":values,"viable_single_fixed_slots":eligible,
            "sample_policies":[witness(model,cap,e,k,j,quantities,layers,tape) for tape in examples]}


def build(plan, refs, earlier, local, before, marker):
    producer,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    end,stop = [local[k] for k in ("event_end_hour","recovery_end_hour")]
    programs = {(p["scenario_id"],p["arm_id"]):p for p in archive["programs"]}
    rows = {}
    for case in producer["cases"]:
        name = case["scenario_id"]
        store,tape,base,treated = setup(case,{arm:programs[name,arm] for arm in ("baseline","treatment")})
        band = tuple(map(Q,earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(tape[end:stop],[row["electrical_kw"] for row in base[end:stop]],store,
                             round_stock(treated[end-1]["store_kwh"]),band)
        rows[name] = {}
        for label in plan["registered_cap_labels"]:
            inherited = before["scenarios"][name][label]
            cap = Q(inherited["cap_kW"])
            rows[name][label] = {"cap_kW":cap, "cases":{e:solve_case(plan,model,cap,inherited,Q(e)/1000)
                                                      for e in plan["meter_halfwidth_W"]}}
    return marker | {"recovery_hours":stop-end, "scenarios":rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("seal","capture","replay","audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh meter backup study")
        claim(FREEZE,method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned recovery backup method")
    marker = {"study":method["study"],"freeze_sha256":args.freeze_sha256}
    first,study = OUT/"first-attempt.json",OUT/"study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first,marker)
        with study.open("xb") as f:
            f.write(encode(build(*inputs,marker)))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned recovery backup result")
    if args.action == "replay":
        require(encode(build(*inputs,marker)) == study.read_bytes(), "byte-identical recovery backup replay")
        print(args.study_sha256)
    else:
        from audit_backup import audit
        sys.stdout.buffer.write(encode(audit(*inputs,load(study),marker) | {"study_sha256":args.study_sha256}))


if __name__ == "__main__":
    main()
