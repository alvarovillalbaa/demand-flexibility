"""Compute exact recovery peaks under arbitrary hourly withdrawals of headroom."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-parity-v1")
RECEIPT = OWNER/"docs/results/2026/12-02/thermal-recovery-parity-verification.json"
FREEZE = HERE/"freeze.json"
OUT = HERE/"results"
FILES = ("protocol.json","README.md","run_headroom.py","audit_headroom.py","tests/test_headroom.py")

sys.path.insert(0,str(PARENT))
import run_parity as parity
from run_parity import claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup
from recovery import heat_ceiling, power_of, stock_increment


def bind():
    plan = load(HERE/"protocol.json")
    pin = plan["parity_receipt_sha256"]
    require(file_hash(RECEIPT)==pin,"pinned recovery parity receipt")
    proof = load(RECEIPT)
    require(proof["status"]==proof["independent_audit"]["status"]=="PASS" and proof["byte_identical_replay"]
            and all(file_hash(ROOT/p)==h for p,h in proof["files_sha256_relative_to_workspace"].items()),
            "same verified plant and archived trajectories")
    _,refs,_,method = parity.bind()
    path = PARENT/"results/study.json"
    saved = load(path)
    require(file_hash(path)==proof["study_sha256"] and file_hash(PARENT/"freeze.json")==proof["freeze_sha256"]
            and load(PARENT/"freeze.json")==method
            and saved["recovery_end_hour"]-saved["event_end_hour"]==plan["hours_after_event"],
            "pinned matched recovery boundary and study")
    freeze = {"study":plan["study"],"parity_receipt_sha256":pin,
              "files_sha256":{p:file_hash(HERE/p) for p in FILES}}
    return plan,refs,saved,freeze


class Recovery:
    def __init__(self,rows,baseline,store,opening,target):
        self.rows,self.baseline,self.store = rows,baseline,store
        self.opening,self.target = opening,target
        self.n = len(rows)
        floor = [power_of(r.power_floor,r,store) for r in rows]
        self.floor = max(floor)
        self.binding_hour = floor.index(self.floor)
        self.ceiling = max(power_of(r.power_ceiling,r,store) for r in rows)
        require(all(p<=b for p,b in zip(floor,baseline,strict=True)), "baseline supplies the minimum heat command")
        self.minimum = [stock_increment(h.power_floor-h.heat,store) for h in rows]
        room = [target]
        for u in reversed(self.minimum):
            room.append(min(store.capacity,(room[-1]-u)/store.retention))
        self.upper = room[::-1]
        require(0<=opening<=self.upper[0] and all(x>=0 for x in self.upper),"ample stock disposal capacity")
        breaks = [store.active,*baseline]
        for h in rows:
            breaks.extend((store.active+h.heat/h.cop,store.active+h.power_ceiling/h.cop))
        self.knots = sorted({self.floor,self.ceiling,*(x for x in breaks if self.floor<x<self.ceiling)})

    def bounds(self,cap):
        return [
            tuple(stock_increment(heat_ceiling(h,p,self.store)-h.heat,self.store) for h,p in zip(self.rows,caps,strict=True))
            for caps in ([cap]*self.n,[min(cap,b) for b in self.baseline])
        ]

    def viability(self,cap,count):
        amounts = self.bounds(cap)
        low = [[self.target]*(count+1)]
        choices = []
        r = self.store.retention
        for i in reversed(range(self.n)):
            tail = low[-1]
            row,why = [],[]
            for rest in range(count+1):
                normal = (tail[rest]-amounts[0][i])/r
                constrained = (tail[rest-1]-amounts[1][i])/r if rest else normal
                val = max(Q(0),normal,constrained)
                why.append(None if val==0 else int(constrained>normal))
                row.append(val)
            low.append(row)
            choices.append(why)
        lower = low[::-1]
        reason = choices[::-1]
        fail = [i for i in range(self.n) if lower[i][-1]>(self.opening if i==0 else self.upper[i])]
        if not fail:
            return (lower,amounts),None
        i = fail[0]
        j,rest,locks = i,count,[]
        while j<self.n and (locked := reason[j][rest]) is not None:
            if locked:
                rest -= 1
                locks.append(j)
            j += 1
        require(j>i,"positive interval obstruction")
        return None, {"kind":"stock_interval","start":i,"stop":j,"locked_hours":locks}

    def slack(self,cap,cert):
        a,b = cert["start"],cert["stop"]
        value = self.opening if a==0 else self.upper[a]
        locked = set(cert["locked_hours"])
        amounts = self.bounds(cap)
        for i in range(a,b):
            value = self.store.retention*value+amounts[int(i in locked)][i]
        return value-(self.target if b==self.n else 0)

    def inverse(self,count,iterations):
        low,cut = self.viability(self.floor,count)
        if cut is None:
            return self.floor,{"kind":"local_power","hour":self.binding_hour},low
        _,failure = self.viability(self.ceiling,count)
        if failure is not None:
            return None,failure,None
        a,b = 0,len(self.knots)-1
        while b-a>1:
            c = (a+b)//2
            if self.viability(self.knots[c],count)[1] is None:
                b = c
            else:
                a = c
        cap,stop = self.knots[a], self.knots[b]
        proof = None
        for _ in range(iterations+1):
            valid,fail = self.viability(cap,count)
            if fail is None:
                return cap,proof,valid
            lo,hi = self.slack(cap,fail),self.slack(stop,fail)
            require(lo<0<=hi and cap<stop,"necessary affine stock cut has a root")
            proof = fail | {"lower_probe_kW":cap}
            cap += (stop-cap)*(-lo)/(hi-lo)
        raise ValueError("registered affine-cut search exhausted")

    def dispatch(self,table,locks,count):
        lo,amounts = table
        left = count
        states = [self.opening]
        for i in range(self.n):
            loss = i in locks
            left -= loss
            start = states[-1]*self.store.retention
            end = max(start+self.minimum[i],lo[i+1][left])
            require(left>=0 and end<=min(start+amounts[loss][i],self.upper[i+1]),"causal feasible next state")
            states.append(end)
        require(states[-1]==self.target,"causal exact terminal stock")
        return evaluate_stock(self.rows,self.store,states)


def evaluate(plan,refs,saved,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    programs = {(p["scenario_id"],p["arm_id"]):p for p in archive["programs"]}
    results = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        store,rows,base,treat = setup(case,{a:programs[tag,a] for a in ("baseline","treatment")})
        baseline = [x["electrical_kw"] for x in base[end:stop]]
        model = Recovery(rows[end:stop],baseline,store,round_stock(treat[end-1]["store_kwh"]),
                         round_stock(base[stop-1]["store_kwh"]))
        vanilla = Q(saved["scenarios"][tag]["minimum_peak_kW"])
        cases = []
        for count in plan["loss_budgets_hours"]:
            cap,cert,table = model.inverse(count,plan["maximum_affine_cuts_per_inverse"])
            witnesses = []
            if cap is not None and count in plan["plant_witness_budgets_hours"]:
                tapes = sorted({tuple(range(count)),tuple(range(model.n-count,model.n)),
                                tuple(cert.get("locked_hours",[]))})
                for tape in tapes:
                    witnesses.append({"lock_hours":tape,"path":model.dispatch(table,set(tape),count)})
            cases.append({"allowed_locked_hours":count,"minimum_peak_kW":cap,
                          "certificate":cert,"plant_witnesses":witnesses})
        require(cases[0]["minimum_peak_kW"]==vanilla,"unchanged no-withdrawal recovery peak")
        results[tag] = {"cases":cases,"plant_peak_kW":model.ceiling,
                        "guaranteed_hours_by_extra_W":{
                            str(x):max(c["allowed_locked_hours"] for c in cases if c["minimum_peak_kW"] is not None
                                       and c["minimum_peak_kW"]<=vanilla+Q(x,1000)) for x in plan["extra_cap_W"]}}
        print(f"Finished {tag}",file=sys.stderr,flush=True)
    return marker | {"event_end_hour":end,"recovery_end_hour":stop,"scenarios":results,
                     "common_guaranteed_hours_by_extra_W":{
                         str(x):min(v["guaranteed_hours_by_extra_W"][str(x)] for v in results.values())
                         for x in plan["extra_cap_W"]}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("seal","capture","replay","audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan,refs,saved,freeze = bind()
    if args.action=="seal":
        require(not OUT.exists(),"fresh recovery headroom study")
        claim(FREEZE,freeze)
        print(file_hash(FREEZE))
        return
    require(file_hash(FREEZE)==args.freeze_sha256 and load(FREEZE)==freeze,"pinned headroom method")
    marker = {"study":plan["study"],"freeze_sha256":args.freeze_sha256}
    first,study = OUT/"first-attempt.json",OUT/"study.json"
    if args.action=="capture":
        OUT.mkdir()
        claim(first,marker)
    else:
        require(load(first)==marker and file_hash(study)==args.study_sha256,"pinned first headroom result")
    if args.action=="audit":
        from audit_headroom import audit
        checked = audit(plan,refs,saved,load(study),marker)
        sys.stdout.buffer.write(encode(checked | {"study_sha256":args.study_sha256}))
        return
    result = evaluate(plan,refs,saved,marker)
    if args.action=="capture":
        claim(study,result)
    else:
        require(study.read_bytes()==encode(result),"byte-identical recovery headroom replay")
    print(file_hash(study))


if __name__=="__main__":
    main()
