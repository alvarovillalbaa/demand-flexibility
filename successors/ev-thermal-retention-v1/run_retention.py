"""Audit the frozen schedules and repair only their original blend directions."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from functools import cache
import json
from pathlib import Path
import sys

from continuum import closing, diff, peak, separation, value

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.with_name("ev-thermal-guard-v1")
RECEIPT = OWNER / "docs/results/2026/11-26/ev-thermal-guard-verification.json"
FILES = ("README.md","protocol.json","continuum.py","run_retention.py","audit_retention.py","tests/test_retention.py")
SAFE = {"certified","identical","inherited_nonpositive"}
POLICIES = ("whole_schedules","partial_schedules","repaired_partial")
BOUNDARIES = ("gross","grid_net")
sys.path.insert(0,str(PARENT))
import run_guard as parent
from run_guard import encode, load, need, sha
sys.path.pop(0)
from envelopes import upper


def bind(plan):
    need(sha(RECEIPT) == plan["guard_receipt_sha256"], "pinned prior anchor guard receipt")
    receipt=load(RECEIPT)
    need(receipt["status"]=="PASS","accepted seven-anchor study")
    for name,pin in receipt["files_sha256"].items():
        need(sha(OWNER/name)==pin,f"unchanged guard artifact {name}")
    inherited=load(PARENT/"protocol.json")
    parent.check_freeze(inherited,receipt["files_sha256"][f"successors/{PARENT.name}/freeze.json"])
    source=parent.bind(inherited)
    earlier=load(PARENT/"results/study.json")
    need(earlier["freeze_sha256"]==receipt["files_sha256"][f"successors/{PARENT.name}/freeze.json"] and
         plan["retention_interval"]==["0","1"], "same parent tape and full retention interval")
    return inherited,source,earlier


def day_test(base, previous, recorded, direction, steps, grid, domain, depth, prior_ends, full=True):
    n=len(base["gross"])-24
    trial={}
    proofs={}
    shifted=any(direction) and steps>0
    fraction=Q(steps,grid)
    for b in BOUNDARIES:
        heat=[(a+fraction*d)**2 for a,d in zip(recorded[b],direction,strict=True)]
        alternative=previous[b]+heat
        trial[b]=alternative
        if not shifted and prior_ends[b]["status"] in SAFE:
            proof={"status":"inherited_nonpositive"}
            proofs[b]={"closing":proof,"peak":proof}
            continue
        if not shifted and prior_ends[b]["status"]=="refuted" and (a:=prior_ends[b]["retention"])>0:
            last={"status":"refuted","retention":a,"delta_kW2":(1-a)*value(diff(alternative,base[b]),a)}
            _,top=separation(base[b],alternative,n,domain[b],a,upper)
            need(last["delta_kW2"]>0 and top is not None,"positive prior tail persists when charging is unchanged")
        else:
            last=closing(base[b],alternative,depth)
            top=peak(base[b],alternative,n,domain[b],depth,upper) if full or last["status"] in SAFE else {"status":"not_evaluated"}
        proofs[b]={"closing":last,"peak":top}
    return trial,proofs


def certified(proofs):
    return all(v["status"] in SAFE for row in proofs.values() for v in row.values())


def refuted(proofs):
    return any(v["status"]=="refuted" for row in proofs.values() for v in row.values())


def repair_test(function, cap):
    lo,hi=0,cap
    while lo<hi:
        mid=(lo+hi+1)//2
        if certified(function(mid)[1]):
            lo=mid
        else:
            hi=mid-1
    next_proof=function(lo+1)[1] if lo<cap else None
    return lo,next_proof


def summary(days):
    eligible = [d for d in days if d["status"]=="analyzed"]
    expected=sum(d["reference_reduction_kW"] for d in eligible)
    result={"charging_days":len(eligible),"reference_mean_reduction_kW":expected/len(eligible),"policies":{}}
    for tag in POLICIES:
        mean=sum(d["policies"][tag]["reduction_kW"] for d in eligible)
        issues={key:Counter() for key in ("closing","peak")}
        first={}
        for d in days:
            if "policies" not in d:
                continue
            proof=d["policies"][tag]["proofs"]
            for key, counter in issues.items():
                statuses={row[key]["status"] for row in proof.values()}
                if "refuted" in statuses:
                    counter["refuted"]+=1
                    first.setdefault(key,d["day"])
                elif statuses<=SAFE:
                    counter["certified"]+=1
                else:
                    counter["unresolved"]+=1
        result["policies"][tag]={"mean_reduction_kW":mean/len(eligible),"fraction_reference_benefit":mean/expected,
                                "positive_days":sum(d["policies"][tag]["reduction_kW"]>0 for d in eligible),
                                "thermal_dispositions":issues,"first_refuted_day":first}
    return result


def study(plan,pin,bound):
    inherited,source,earlier=bound
    data,event,hash_key=parent.build_inputs(inherited,source)
    need(hash_key==earlier["source_hour_tape_sha256"],"same source hour tape")
    starts={r["first_day"]:r["opening_upper_kW2"] for r in earlier["runs"]}
    grid= inherited["blend_grid"]
    depth=plan["maximum_bisection_depth"]
    baseline=None
    rows=[]
    for line, old in zip(data,earlier["days"],strict=True):
        day,status,recorded,candidates,_=line
        need(day==old["day"] and status==old["status"],"frozen calendar and data gaps")
        row={"day":day,"status":status}
        if recorded is None:
            baseline=None
            rows.append(row)
            continue
        if baseline is None:
            domain={b:Q(starts[day][b]) for b in BOUNDARIES}
            baseline={b:[] for b in BOUNDARIES}
            paths={k:{b:[] for b in BOUNDARIES} for k in POLICIES}
            ends={k:{b:{"status":"identical"} for b in BOUNDARIES} for k in POLICIES}
        baseline = {b:baseline[b]+[x*x for x in recorded[b]] for b in BOUNDARIES}
        cards={}
        native_peak=max(recorded["gross"][h] for h in event)
        for k in POLICIES:
            repairing=k=="repaired_partial"
            origin=old["arms"]["partial_schedules" if repairing else k]
            selected,cap=origin["selected"],origin["fraction_steps"]
            delta=candidates[selected] if cap else [Q(0)]*24

            @cache
            def try_count(steps):
                return day_test(baseline,paths[k],recorded,delta,steps,grid,domain,depth,ends[k],full=not repairing)

            if repairing:
                steps,next_proof=repair_test(try_count,cap)
            else:
                steps,next_proof=cap,None
            paths[k],proofs=try_count(steps)
            ends[k]={b:proofs[b]["closing"] for b in BOUNDARIES}
            need(not repairing or certified(proofs),"repair only carries a proven guard")
            reduction=native_peak-parent.event_peak(recorded["gross"],delta,event,Q(steps,grid))
            if not repairing:
                need(reduction==Q(origin["peak_reduction_kW"]),"preserved inherited event reduction")
            card={"selected_direction":selected,"fraction_steps":steps,"reduction_kW":reduction,
                  "reassigned_kWh":Q(steps,grid)*sum(map(abs,delta))/2,"proofs":proofs}
            if repairing and cap:
                card.update(ceiling_steps=cap,next_step_proofs=next_proof,
                            exact_along_direction_maximum=steps==cap or refuted(next_proof))
            cards[k]=card
        row["policies"]=cards
        if status=="analyzed":
            row["reference_reduction_kW"]=Q(old["post_guarded_reduction_kW"])
        rows.append(row)
    return {"study":plan["study"],"freeze_sha256":pin,"source_hour_tape_sha256":hash_key,"runs":earlier["runs"],
            "days":rows,"summary":summary(rows)}


def manifest(plan):
    return {"study":plan["study"],"before_first_continuous_replay":True,
            "files_sha256":{f:sha(HERE/f) for f in FILES}}


def frozen(plan,pin):
    path=HERE/"freeze.json"
    need(sha(path)==pin and load(path)==manifest(plan),"external pin and unchanged continuum method")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("freeze","capture","replay"))
    parser.add_argument("--freeze-sha256")
    args=parser.parse_args()
    plan=load(HERE/"protocol.json")
    source=bind(plan)

    def save(path,obj):
        blob=encode(obj)
        if args.action=="replay":
            need(path.read_bytes()==blob,f"byte-identical {path.name}")
        else:
            with path.open("xb") as writer:
                writer.write(blob)

    if args.action=="freeze":
        path=HERE/"freeze.json"
        save(path,manifest(plan))
        print(sha(path))
        return
    pin=args.freeze_sha256
    frozen(plan,pin)
    out=HERE/"results"
    if args.action=="capture":
        out.mkdir()
    save(out/"first-attempt.json",{"freeze_sha256":pin,"exclusive":True})
    result=out/"study.json"
    save(result,study(plan,pin,source))
    print(json.dumps({"status":"PASS","study_sha256":sha(result)}))


if __name__=="__main__":
    main()
