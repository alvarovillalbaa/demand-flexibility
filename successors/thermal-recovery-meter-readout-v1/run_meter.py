"""Certify stock reconstruction from noisy achieved power throughout recovery."""

import argparse
from fractions import Fraction as Q
from math import ceil
from pathlib import Path
import sys
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-two-readings-v1")
RECEIPT = OWNER/"docs/results/2026/12-03/thermal-recovery-two-readings-verification.json"
FREEZE = HERE/"freeze.json"
OUT = HERE/"results"

sys.path.insert(0,str(PARENT))
import run_two as parent
from run_two import BandRecovery, claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup
from recovery import heat_ceiling, power_of, stock_increment


class Band(NamedTuple):
    lo: Q
    hi: Q
    left_open: bool = False
    right_open: bool = False

    def contains(self, x):
        return (self.lo < x or self.lo == x and not self.left_open) and (
            x < self.hi or x == self.hi and not self.right_open)


def bind():
    plan = load(HERE/"protocol.json")
    receipt = load(RECEIPT)
    pin = plan["two_loss_receipt_sha256"]
    require(pin == file_hash(RECEIPT) and receipt["byte_identical_replay"] and receipt["gitless"] and
            receipt["independent_audit"]["status"] == receipt["status"] == "PASS", "verified two-loss evidence")
    sources = receipt["files_sha256_relative_to_workspace"] | {str(RECEIPT.relative_to(ROOT)):pin}
    for path,expected in sources.items():
        src = ROOT/path
        require(src.resolve() == src and path.split("/",1)[0] in {OWNER.name,"thermal-efficiency"}
                and file_hash(src) == expected, "confined pinned producer and recovery inputs")
    _,refs,earlier,local,_,parent_method = parent.bind()
    result = PARENT/"results/study.json"
    require(load(PARENT/"freeze.json") == parent_method and file_hash(parent.FREEZE) == receipt["freeze_sha256"] and
            file_hash(result) == receipt["study_sha256"], "same audited two-loss outcomes")
    files = ("README.md","protocol.json","run_meter.py","audit_meter.py")
    method = {"study":plan["study"],"source_sha256":sources,"files_sha256":{n:file_hash(HERE/n) for n in files}}
    return plan,refs,earlier,local,load(result),method


def intersection(*bands):
    lo = max((b.lo,b.left_open) for b in bands)
    hi = min((b.hi,not b.right_open) for b in bands)
    return Band(lo[0],hi[0],lo[1],not hi[1]) if lo[0] < hi[0] or lo[0] == hi[0] and not lo[1] and hi[1] else None


def combine(bands):
    union = []
    for b in sorted(x for x in bands if x is not None):
        if union and (union[-1].hi > b.lo or (union[-1].hi == b.lo and not (union[-1].right_open and b.left_open))):
            a = union[-1]
            lo, left_open = min((a.lo,a.left_open),(b.lo,b.left_open))
            hi, closed = max((a.hi,not a.right_open),(b.hi,not b.right_open))
            union[-1] = Band(lo,hi,left_open,not closed)
        else:
            union.append(b)
    return union


def preimage(target, command, r):
    return Band((target.lo-command.hi)/r,(target.hi-command.lo)/r,
                target.left_open or command.right_open,target.right_open or command.left_open)


def command_limits(model, cap, error):
    s = model.store
    choices = []
    for h,base in zip(model.rows,model.baseline,strict=True):
        clip = heat_ceiling(h,min(cap,base),s)
        upper = heat_ceiling(h,cap,s)
        low = stock_increment(clip-h.heat,s)
        high = stock_increment(upper-h.heat,s)
        split_heat = max(clip,heat_ceiling(h,power_of(clip,h,s)+2*error,s))
        split = stock_increment(split_heat-h.heat,s)
        choices.append((low,high,split,power_of(upper,h,s)-power_of(clip,h,s)))
    return choices


def solve(model, cap, error, budget):
    terminal = Band(model.target,model.upper[-1])
    table = [None]*model.n + [[[terminal] for _ in range(budget+1)]]
    r = model.store.retention
    quantities = command_limits(model,cap,error)
    for i in reversed(range(model.n)):
        lower = model.minimum[i]
        clip,high,split,_ = quantities[i]
        require(lower <= clip <= high, "valid modeled command floor and clip")
        current = Band(Q(0),model.upper[i])
        later = table[i+1]
        by_count = []
        for k in range(budget+1):
            common = Band(lower,clip if k else high)
            keep = [intersection(current,preimage(b,common,r)) for b in later[k]]
            if k and high > split:
                separate = Band(split,high,True)
                clipped = [preimage(b,Band(clip,clip),r) for b in later[k-1]]
                keep.extend(intersection(current,preimage(b,separate,r),d) for b in later[k] for d in clipped)
            by_count.append(combine(keep))
        table[i] = by_count
    return table,quantities


def choose(model, table, i, budget, stock):
    bands,quantities = table
    later = bands[i+1]
    x = model.store.retention*stock
    clip,high,split,_ = quantities[i]
    lower = model.minimum[i]
    ranges = [Band(lower,clip if budget else high)]
    if budget and high > split and any(b.contains(x+clip) for b in later[budget-1]):
        ranges.append(Band(split,high,True))
    for span in ranges:
        for after in later[budget]:
            a = intersection(span,Band(after.lo-x,after.hi-x,after.left_open,after.right_open))
            if a is not None:
                return (a.lo+a.hi)/2 if a.left_open else a.lo
    raise ValueError("a viable opening state must have a decodable request")


def witness(model, table, cap, error, budget, restricted, polarity):
    restricted = set(restricted)
    stock,records = [model.opening],[]
    r = model.store.retention
    for i,h in enumerate(model.rows):
        request = choose(model,table,i,budget,stock[-1])
        clip = table[1][i][0]
        possible = {request} | ({min(request,clip)} if budget else set())
        actual = min(request,clip) if i in restricted else request
        def watts(increment):
            s = model.store
            heat = h.heat+(increment/s.charge_eff if increment >= 0 else increment*s.discharge_eff)
            return power_of(heat,h,s)
        reading = watts(actual)+((-1)**(i+polarity))*error
        inferred = [u for u in possible if abs(watts(u)-reading) <= error]
        limit = min(cap,model.baseline[i]) if i in restricted else cap
        require(inferred == [actual] and watts(actual) <= limit, "exact reconstruction from metered delivered power")
        records.append({"request_increment_kWh_th":request,"reading_kW":reading,"remaining_restrictions":budget})
        budget -= actual < request
        stock.append(r*stock[-1]+inferred[0])
        require(any(b.contains(stock[-1]) for b in table[0][i+1][budget]), "decoded continuation remains viable")
    return {"meter_polarity":polarity,"restricted_hours":sorted(restricted),"records":records,
            "path":evaluate_stock(model.rows,model.store,stock)}


def contains(bands, x):
    return any(b.contains(x) for b in bands)


def sweep(plan, model, cap, two_loss):
    fresh,_ = solve(model,cap,Q(0),model.n)
    max_fresh = max(k for k,bands in enumerate(fresh[0]) if contains(bands,model.opening))
    require(max_fresh > 0 and model.viability(cap,max_fresh)[1] is None
            and (max_fresh == model.n or model.viability(cap,max_fresh+1)[1] is not None), "same fresh-stock maximum")
    factor = plan["meter_ticks_per_kW"]
    hi = ceil(max(p[3] for p in command_limits(model,cap,Q(0)))*factor/2)
    lo = 0
    require(not contains(solve(model,cap,Q(hi,factor),max_fresh)[0][0][max_fresh],model.opening),
            "fully overlapping readings exclude full fresh guarantee in this class")
    while hi-lo > 1:
        middle = (hi+lo)//2
        trial,_ = solve(model,cap,Q(middle,factor),max_fresh)
        if contains(trial[0][max_fresh],model.opening):
            lo = middle
        else:
            hi = middle
    probes = {}
    retained = []
    radii = sorted({*(Q(v)/1000 for v in plan["meter_halfwidth_W"]),Q(lo,factor),Q(hi,factor)})
    for e in radii:
        table = solve(model,cap,e,max_fresh)
        viable = [k for k,bands in enumerate(table[0][0]) if contains(bands,model.opening)]
        probes[str(e)] = {"maximum_restrictions":max(viable,default=None),"opening_bands_kWh_th":table[0][0]}
        if e == Q(lo,factor):
            tapes = (range(max_fresh),range(model.n-max_fresh,model.n))
            retained = [witness(model,table,cap,e,max_fresh,tape,i) for i,tape in enumerate(tapes)]
    return {"cap_kW":cap,"fresh_maximum_restrictions":max_fresh,"previous_two_loss_maximum_restrictions":two_loss,
            "full_guarantee_meter_bracket_kW":[Q(lo,factor),Q(hi,factor)],"probes":probes,"witnesses":retained}


def build(plan, refs, earlier, local, two, marker):
    producer,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    end,stop = (local[k] for k in ("event_end_hour","recovery_end_hour"))
    programs = {(p["scenario_id"],p["arm_id"]):p for p in archive["programs"]}
    records = {}
    require(stop-end == plan["expected_recovery_hours"], "same modeled recovery deadline")
    for case in producer["cases"]:
        tag = case["scenario_id"]
        store,rows,baseline,treated = setup(case,{arm:programs[tag,arm] for arm in ("baseline","treatment")})
        terminal = tuple(map(Q,earlier["scenarios"][tag]["accepted_terminal_band_kWh_th"]))
        model = BandRecovery(rows[end:stop],[row["electrical_kw"] for row in baseline[end:stop]],store,
                             round_stock(treated[end-1]["store_kwh"]),terminal)
        registered = two["scenarios"][tag]
        records[tag] = {label:sweep(plan,model,Q(registered[label]["cap_kW"]),
                                  registered[label]["arms"]["any_two"]["maximum_locked_hours"]) for label in plan["cap_labels"]}
        print(f"Checked {tag}",file=sys.stderr,flush=True)
    require(len(records) == plan["expected_plant_cases"], "same fixed producer cases")
    return marker | {"recovery_hours":stop-end,"scenarios":records}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("seal","capture","replay","audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    *inputs, method = bind()
    if args.action == "seal":
        require(not OUT.exists(), "fresh power-meter study")
        claim(FREEZE,method)
        print(file_hash(FREEZE))
        return
    require(load(FREEZE) == method and file_hash(FREEZE) == args.freeze_sha256, "pinned recovery meter method")
    marker = {"study":method["study"],"freeze_sha256":args.freeze_sha256}
    first,study = OUT/"first-attempt.json",OUT/"study.json"
    if args.action == "capture":
        OUT.mkdir()
        claim(first,marker)
        with study.open("xb") as file:
            file.write(encode(build(*inputs,marker)))
        print(file_hash(study))
        return
    require(load(first) == marker and file_hash(study) == args.study_sha256, "pinned recovery meter outcome")
    if args.action == "replay":
        require(encode(build(*inputs,marker)) == study.read_bytes(), "byte-identical recovery meter replay")
        print(args.study_sha256)
    else:
        from audit_meter import audit
        sys.stdout.buffer.write(encode(audit(*inputs,load(study),marker) | {"study_sha256":args.study_sha256}))


if __name__ == "__main__":
    main()
