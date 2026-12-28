"""Enclose minimum recovery peaks with explicit electrical energy budgets."""

import argparse
from fractions import Fraction as Q
from hashlib import sha256
from heapq import heappop, heappush
from itertools import pairwise
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-energy-v1")
RECEIPT = OWNER / "docs/results/2026/12-02/thermal-recovery-energy-verification.json"
FREEZE = HERE / "freeze.json"
OUT = HERE / "results"
FILES = ("protocol.json","README.md","run_parity.py","audit_parity.py","tests/test_parity.py")

sys.path.insert(0,str(PARENT))
import run_energy as energy_parent
from run_energy import claim, encode, file_hash, load, require, round_stock, setup
from energy import relaxation
from recovery import heat_ceiling, power_of, stock_increment

PATH_FIELDS = ("store_path_kWh_th","produced_heat_kW","electrical_path_kW")


def bind():
    plan = load(HERE / "protocol.json")
    receipt_pin = plan["energy_receipt_sha256"]
    require(file_hash(RECEIPT)==receipt_pin,"pinned recovery-energy receipt")
    receipt = load(RECEIPT)
    require(receipt["status"]==receipt["independent_audit"]["status"]=="PASS" and receipt["byte_identical_replay"]
            and all(file_hash(ROOT / p)==h for p,h in receipt["files_sha256_relative_to_workspace"].items()),
            "verified producer and consumer evidence")
    old_plan,refs,_,method = energy_parent.bind()
    result = PARENT/"results/study.json"
    require(file_hash(result)==receipt["study_sha256"] and file_hash(PARENT/"freeze.json")==receipt["freeze_sha256"]
            and load(PARENT/"freeze.json")==method and old_plan["hours_after_event"]==24,"pinned recovery energy study")
    freeze = {"study":plan["study"],"energy_receipt_sha256":receipt_pin,
              "previous_study_sha256":receipt["study_sha256"],"files_sha256":{p:file_hash(HERE/p) for p in FILES}}
    return plan,refs,load(result),freeze


def exact_path(raw):
    return {key:list(map(Q,raw[key])) for key in PATH_FIELDS}


def evaluate_stock(rows,store,stock):
    heat,power = [],[]
    for (before,after),row in zip(pairwise(stock),rows,strict=True):
        change = after-store.retention*before
        h = row.heat+(change/store.charge_eff if change>=0 else change*store.discharge_eff)
        require(row.power_floor<=h<=row.power_ceiling,"feasible heat in the stock path")
        heat.append(h)
        power.append(power_of(h,row,store))
    return dict(zip(PATH_FIELDS,(stock,heat,power),strict=True))


def blend(rows,store,cap,first,second):
    a,b = (path["store_path_kWh_th"] for path in (first,second))
    weight = Q(1)
    for (old,new),(p,q),row in zip(pairwise(a),pairwise(b),rows,strict=True):
        start = new-store.retention*old
        change = q-store.retention*p-start
        if change>0:
            maximum = stock_increment(heat_ceiling(row,cap,store)-row.heat,store)
            weight = min(weight,(maximum-start)/change)
    require(0<=weight<=1,"feasible starting path at the new cap")
    path = evaluate_stock(rows,store,[x+weight*(y-x) for x,y in zip(a,b,strict=True)])
    require(max(path["electrical_path_kW"])<=cap,"literal auxiliary power obeys the cap")
    return path


def probe(plan,rows,store,cap,start,target,budget,known):
    base = known[0]
    witness = min((blend(rows,store,cap,base,other) for other in known),
                  key=lambda p:sum(p["electrical_path_kW"]))
    upper = sum(witness["electrical_path_kW"])
    if upper<=budget:
        return "attained", {"energy_kWh":upper,"witness":witness}

    branches,leaves,queue = {},{},[]

    def visit(path,fixed):
        nonlocal upper,witness
        candidate = relaxation(rows,store,cap,start,target,fixed)
        if candidate is None:
            leaves[path] = None
            return
        lower,(gap,hour),trajectory = candidate
        actual = sum(trajectory["electrical_path_kW"])
        if actual<upper:
            upper,witness = actual,trajectory
        leaves[path] = lower
        heappush(queue,(lower,path,fixed,gap,hour))

    visit("",{})
    for _ in range(plan["maximum_on_off_splits"]):
        if upper<=budget or queue[0][0]>budget:
            break
        _,path,fixed,gap,hour = heappop(queue)
        require(gap>0 and hour is not None,"sub-budget lower bound needs an undecided on/off gap")
        del leaves[path]
        branches[path] = hour
        for mode in "01":
            visit(path+mode,fixed | {hour:mode})
    lower = queue[0][0]
    require(lower<=upper,"consistency of exact energy enclosures")
    if upper<=budget:
        return "attained", {"energy_kWh":upper,"witness":witness}
    if lower>budget:
        return "excluded", {"lower_kWh":lower,"splits":branches,"leaves":leaves}
    return "unresolved", {"energy_kWh":(lower,upper),"splits_used":len(branches)}


def next_cap(low,high,unresolved,width):
    if high-low<=width:
        return None
    points = [low,*sorted(p for p in unresolved if low<p<high),high]
    a,b = max(pairwise(points),key=lambda ab:(ab[1]-ab[0],-ab[0]))
    return (a+b)/2


def inverse(plan,rows,store,start,target,budget,parent):
    first = parent["arms"]["1"]
    lower_energy,upper_energy = map(Q,first["minimum_electrical_kWh"])
    low = Q(parent["minimum_peak_kW"])
    if upper_energy<=budget:
        return {"budget_kWh":budget,"cap_kW":[low,low],"target_met":True,
                "status":"at_physical_minimum","witness":exact_path(first["witness"]),"queries":[]}
    require(lower_energy>budget,"inherited physical-minimum energy sign resolved")
    seed = parent["arms"]["5/4"]
    high = Q(seed["peak_cap_kW"])
    high_path = exact_path(seed["witness"])
    high_proof = {"energy_kWh":sum(high_path["electrical_path_kW"]),"witness":high_path}
    require(high_proof["energy_kWh"]<=budget,"inherited upper peak is within the energy budget")
    known = [exact_path(parent["arms"][factor]["witness"]) for factor in ("1","5/4","3/2")]
    low_proof = {"inherited_factor":"1","lower_kWh":lower_energy}
    unknown,history = set(),[]
    width = Q(plan["target_peak_width_kW"])
    for _ in range(plan["maximum_queries_per_case"]):
        cap = next_cap(low,high,unknown,width)
        if cap is None:
            break
        status,proof = probe(plan,rows,store,cap,start,target,budget,known)
        item = {"cap_kW":cap,"status":status,"proof_sha256":sha256(encode(proof)).hexdigest()}
        if status=="attained":
            high,high_proof = cap,proof
            known.append(proof["witness"])
        elif status=="excluded":
            low,low_proof = cap,proof
        else:
            unknown.add(cap)
            item["detail"] = proof
        history.append(item)
    return {"budget_kWh":budget,"cap_kW":[low,high],"target_met":high-low<=width,
            "status":"bracketed","lower":low_proof,"upper":high_proof,"queries":history}


def evaluate(plan,refs,parent,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    programs = {(p["scenario_id"],p["arm_id"]):p for p in archive["programs"]}
    results = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = parent["scenarios"][tag]
        store,rows,baseline,treated = setup(case,{a:programs[tag,a] for a in ("baseline","treatment")})
        start,target = round_stock(treated[end-1]["store_kwh"]),round_stock(baseline[stop-1]["store_kwh"])
        prefix = sum(x["electrical_kw"] for x in treated[:end])-sum(x["electrical_kw"] for x in baseline[:end])
        budget = sum(x["electrical_kw"] for x in baseline[end:stop])
        require(budget==Q(row["baseline_recovery_kWh"]),"same paired recovery energy")
        recovery_delta = list(map(Q,row["arms"]["1"]["signed_recovery_kWh"]))
        thresholds = {}
        for label,limit in (("recovery",budget),("full_interval",budget-prefix)):
            thresholds[label] = inverse(plan,rows[end:stop],store,start,target,limit,row)
            print(f"{tag} {label}: {thresholds[label]['status']}",file=sys.stderr,flush=True)
        results[tag] = {"prefix_difference_kWh":prefix,"minimum_peak_kW":Q(row["minimum_peak_kW"]),
                        "recovery_difference_at_minimum_kWh":recovery_delta,
                        "full_difference_at_minimum_kWh":[v+prefix for v in recovery_delta],"thresholds":thresholds}
    return marker | {"event_end_hour":end,"recovery_end_hour":stop,"scenarios":results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("seal","capture","replay","audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan,refs,parent,method = bind()
    if args.action=="seal":
        require(not OUT.exists(),"fresh recovery parity study")
        claim(FREEZE,method)
        print(file_hash(FREEZE))
        return
    require(file_hash(FREEZE)==args.freeze_sha256 and load(FREEZE)==method,"pinned parity method")
    marker = {"study":plan["study"],"freeze_sha256":args.freeze_sha256,"previous_study_sha256":method["previous_study_sha256"]}
    first,result = OUT/"first-attempt.json",OUT/"study.json"
    if args.action=="capture":
        OUT.mkdir()
        claim(first,marker)
        claim(result,evaluate(plan,refs,parent,marker))
        print(file_hash(result))
        return
    require(load(first)==marker and file_hash(result)==args.study_sha256,"pinned first parity outcome")
    if args.action=="replay":
        require(result.read_bytes()==encode(evaluate(plan,refs,parent,marker)),"byte-identical recovery parity replay")
        print(args.study_sha256)
    else:
        from audit_parity import audit
        checked = audit(plan,refs,parent,load(result),marker)
        sys.stdout.buffer.write(encode(checked | {"study_sha256":args.study_sha256}))


if __name__=="__main__":
    main()
