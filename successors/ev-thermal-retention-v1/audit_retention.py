"""Rebuild the meter tape and check exact sign and peak witnesses."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise, zip_longest
import json
from math import comb
import sys

from run_retention import HERE, PARENT, bind, encode, frozen, load, need, sha, parent

sys.path.insert(0,str(PARENT))
from audit_guard import certify_electrical, meter_calendar
sys.path.pop(0)

GOOD={"identical","inherited_nonpositive","certified"}
POLICIES=("whole_schedules","partial_schedules","repaired_partial")
BOUNDARY=("gross","grid_net")


def dyadic(card):
    k,n=card
    need(type(k) is int and type(n) is int and n>=0 and 0<=k<2**n,"valid exact dyadic cell")
    return Q(k,2**n),Q(k+1,2**n)


def partition(cells,low,high):
    ordered=sorted(cells)
    need(ordered and ordered[0][0]==low and ordered[-1][1]==high and
         all(b == c for (_,b),(c,_) in pairwise(ordered)),"complete interval coverage without a gap")


def normalized_difference(first,second,z):
    coefficients=[(x-z if x is not None else 0)-(y-z if y is not None else 0)
                  for x,y in zip_longest(reversed(first),reversed(second))]
    while coefficients and not coefficients[-1]:
        coefficients.pop()
    return coefficients


def bernstein_upper(values,a,b):
    if not values:
        return Q(0)
    degree=len(values)-1
    expanded=[sum(v*comb(j,k)*a**(j-k) for j,v in enumerate(values) if j>=k)*(b-a)**k
              for k in range(degree+1)]
    return max(sum(expanded[k]*Q(comb(i,k),comb(degree,k)) for k in range(i+1)) for i in range(degree+1))


def exact_range(coefficients,a,b):
    left=right=Q(0)
    for c in reversed(coefficients):
        corners=(a*left,b*left,a*right,b*right)
        left,right=c+min(corners),c+max(corners)
    return left,right


def states(tape,n,r,initial):
    x=initial
    result=[x] if n==0 else []
    for j,heat in enumerate(tape,1):
        x += (1-r)*(heat-x)
        if j>=n:
            result.append(x)
    return result


def verify_lanes(base,alternative,capacity,old_end,same_day,proofs,depth,stats,allow_skip=False):
    n=len(base)-24
    for key in ("closing","peak"):
        proof=proofs[key]
        kind=proof["status"]
        stats[key+"_"+kind]+=1
        if kind=="inherited_nonpositive":
            need(same_day and old_end in GOOD,"same-day input and inherited nonpositive closure")
        elif kind=="identical":
            need(base==alternative,"identical complete paths")
        elif kind=="refuted":
            a=Q(proof["retention"])
            z=Q(proof.get("opening_kW2",0))
            need(0<=a<1 and 0<=z<=capacity,"rational counterexample inside the model domain")
            x,y=states(base,n,a,z),states(alternative,n,a,z)
            difference=(y[-1]-x[-1]) if key=="closing" else max(y)-max(x)
            need(difference>0 and difference==Q(proof["delta_kW2"]),"exact real counterexample by direct hourly recurrence")
        elif kind=="certified" and key=="closing":
            coeff=normalized_difference(alternative,base,Q(0))
            cover=[dyadic(p) for p in proof["cells"]]
            partition(cover,Q(0),Q(1))
            for a,b in cover:
                need(bernstein_upper(coeff,a,b)<=0,"independent Bernstein sign on the closed interval")
                stats["closing_cells"]+=1
        elif kind=="certified" and key=="peak":
            partition([dyadic(c["cell"]) for c in proof["cover"]],Q(0),Q(1))
            for block in proof["cover"]:
                a,b=dyadic(block["cell"])
                partition([tuple(map(Q,c["opening_kW2"])) for c in block["strips"]],Q(0),capacity)
                for strip in block["strips"]:
                    limits=tuple(map(Q,strip["opening_kW2"]))
                    hours=strip["baseline_hours"]
                    need(len(hours)==25 and all(type(h) is int and 0<=h<=24 for h in hours),"one observed baseline hour per candidate state")
                    for j,h in enumerate(hours):
                        for z in limits:
                            coeff=normalized_difference(base[:n+h],alternative[:n+j],z)
                            need(exact_range(coeff,a,b)[0]>=0,"independent interval dominance on both initial-state faces")
                            stats["hour_and_opening_faces"]+=1
        elif kind=="unresolved":
            cell=proof.get("cell",proof.get("first_unresolved_cell"))
            dyadic(cell)
            need(cell[1]==depth,"indeterminacy only at the registered resolution")
        else:
            need(allow_skip and key=="peak" and kind=="not_evaluated" and proofs["closing"]["status"] not in GOOD,
                 "no skipped successful decision")


def check(plan,pin,bound,saved):
    inherited,source,old=bound
    data,event,tape=parent.build_inputs(inherited,source,meter_calendar)
    carry, (kit, _, _), _ = source
    jobs=kit[0].module("verify_ev",kit[0].EV).jobs
    need(saved["study"]==plan["study"] and saved["freeze_sha256"]==pin and saved["runs"]==old["runs"] and
         saved["source_hour_tape_sha256"]==tape,"same independently decoded measured chronology")
    starts={r["first_day"]:r["opening_upper_kW2"] for r in saved["runs"]}
    state=None
    stats=Counter()
    days_only=[]
    depth=plan["maximum_bisection_depth"]
    reference=Q(0)
    grid=inherited["blend_grid"]
    for (date,status,recorded,options,ev),before,row in zip(data,old["days"],saved["days"],strict=True):
        need((date,status)==(row["day"],row["status"])==(before["day"],before["status"]), "every calendar role")
        if recorded is None:
            state=None
            need(set(row)=={"day","status"},"no state across a data gap")
            continue
        if state is None:
            ceilings={b:Q(starts[date][b]) for b in BOUNDARY}
            state={b:[] for b in BOUNDARY}
            variants={p:{b:[] for b in BOUNDARY} for p in POLICIES}
            tail={p:{b:"identical" for b in BOUNDARY} for p in POLICIES}
        state={b:[*state[b],*(x**2 for x in recorded[b])] for b in BOUNDARY}
        if status=="analyzed":
            reference+=Q(row["reference_reduction_kW"])
            need(Q(row["reference_reduction_kW"])==Q(before["post_guarded_reduction_kW"]),"same reference reduction")
            days_only.append(row)
        need(set(row["policies"])==set(POLICIES),"three complete policy roles")
        stats["complete_days"]+=1
        for p,current in row["policies"].items():
            repair=p=="repaired_partial"
            frozen_arm=before["arms"]["partial_schedules" if repair else p]
            direction=frozen_arm["selected"]
            cap=frozen_arm["fraction_steps"]
            steps=current["fraction_steps"]
            need(current["selected_direction"]==direction and 0<=steps<=cap and (repair or steps==cap),
                 "same selected ray and bounded repair fraction")
            ray=options[direction] if cap else [Q(0)]*24

            def heated(count):
                increment=[Q(count,grid)*x for x in ray]
                return increment,{b:[*variants[p][b],*((w+v)**2 for w,v in zip(recorded[b],increment,strict=True))] for b in BOUNDARY}

            shift, realized=heated(steps)
            peaks=max(recorded["gross"][h] for h in event)-max(recorded["gross"][h]+shift[h] for h in event)
            need(peaks==Q(current["reduction_kW"]) and sum(map(abs,shift))/2==Q(current["reassigned_kWh"]),
                 "original electrical service metric and exact fractional energy")
            if any(shift):
                certify_electrical(jobs,ev,recorded["gross"],shift,event,carry["additional_availability_h"])
                stats["changed_schedule_service_checks"]+=1
            for b in BOUNDARY:
                proof=current["proofs"][b]
                verify_lanes(state[b],realized[b],ceilings[b],tail[p][b],not any(shift),proof,depth,stats)
                if repair:
                    need(all(x["status"] in GOOD for x in proof.values()),"each carried repair is certified")
                for v in proof.values():
                    if v["status"]=="refuted" and not repair:
                        need(Q(v["retention"]) not in map(Q,carry["retention_per_hour"]),"failure lies between archived anchors")
            if repair and cap:
                need(current["ceiling_steps"]==cap,"old direction cap")
                next_proofs=current["next_step_proofs"]
                if steps<cap:
                    increment, attempt=heated(steps+1)
                    for b in BOUNDARY:
                        verify_lanes(state[b],attempt[b],ceilings[b],tail[p][b],not any(increment),next_proofs[b],depth,stats,True)
                    need(any(v["status"] not in GOOD for line in next_proofs.values() for v in line.values()),
                         "next step cannot be marked feasible")
                exact=steps==cap or any(v["status"]=="refuted" for line in next_proofs.values() for v in line.values())
                need(current["exact_along_direction_maximum"]==exact,"proof is not inferred from unresolved trials")
            variants[p]=realized
            tail[p]={b:current["proofs"][b]["closing"]["status"] for b in BOUNDARY}

    result={"charging_days":len(days_only),"reference_mean_reduction_kW":reference/len(days_only),"policies":{}}
    for p in POLICIES:
        affected={k:Counter() for k in ("closing","peak")}
        first={}
        values=[Q(r["policies"][p]["reduction_kW"]) for r in days_only]
        for row in saved["days"]:
            if "policies" not in row:
                continue
            for k in affected:
                statuses={card[k]["status"] for card in row["policies"][p]["proofs"].values()}
                label="refuted" if "refuted" in statuses else ("certified" if statuses<=GOOD else "unresolved")
                if label=="refuted":
                    first.setdefault(k,row["day"])
                affected[k][label]+=1
        result["policies"][p]={"mean_reduction_kW":sum(values)/len(values),"fraction_reference_benefit":sum(values)/reference,
                               "positive_days":sum(v>0 for v in values),"thermal_dispositions":affected,"first_refuted_day":first}
    need(encode(result)==encode(saved["summary"]),"same audited net scientific result")
    return stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-sha256",required=True)
    pin=parser.parse_args().freeze_sha256
    plan=load(HERE/"protocol.json")
    frozen(plan,pin)
    result=HERE/"results/study.json"
    need(load(result.with_name("first-attempt.json"))=={"freeze_sha256":pin,"exclusive":True},"pinned exclusive capture")
    stats=check(plan,pin,bind(plan),load(result))
    print(json.dumps({"status":"PASS","study_sha256":sha(result),**stats}))


if __name__=="__main__":
    main()
