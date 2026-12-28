"""Verify robustness by all stock intervals and by literal plant replay."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise

from audit_recovery import delta, freeze_stock, literal_hours, replay_full
from run_parity import load, require


def inventory_upper(rows,store,target):
    a = [target]
    for row in reversed(rows):
        u = delta(row.power_floor,row.heat,store.charge_eff,store.discharge_eff)
        a.append(min(store.capacity,(a[-1]-u)/store.retention))
    return a[::-1]


def available(row,store,power):
    require(power>=store.idle,"available controls")
    heat = max(Q(0),min(row.power_ceiling,(power-store.active)*row.cop))
    require(heat>=row.power_floor,"available minimum useful heat")
    return delta(heat,row.heat,store.charge_eff,store.discharge_eff)


def weighted_requirements(rows,base,store,cap,k,target,left):
    """Every suffix floor from one hour, with the largest adverse losses."""
    r = store.retention
    weighted = Q(0)
    losses = []
    stock = Q(0)
    for j in range(left,len(rows)):
        upper = available(rows[j],store,cap)
        constrained = available(rows[j],store,min(cap,base[j]))
        factor = r**(-1-j+left)
        weighted += factor*upper
        losses.append(factor*(upper-constrained))
        floor = target/(r**(j-left+1)) if j+1==len(rows) else Q(0)
        stock = max(stock,floor-weighted+sum(sorted(losses,reverse=True)[:k]))
    return stock


def cut_slack(rows,base,store,cap,opening,upper,target,cert,k):
    i,j = cert["start"],cert["stop"]
    locked = cert["locked_hours"]
    require(0<=i<j<=len(rows) and locked==sorted(set(locked))
            and len(locked)<=k and all(i<=l<j for l in locked),"literal admissible restricted tape")
    factors = [store.retention**(j-1-t) for t in range(i,j)]
    amount = (opening if i==0 else upper[i])*store.retention**(j-i)
    amount += sum(f*available(rows[t],store,min(cap,base[t]) if t in locked else cap)
                  for t,f in zip(range(i,j),factors,strict=True))
    return amount-(target if j==len(rows) else 0)


def verify_witness(path,tape,rows,baseline,store,cap,k,opening,target,upper):
    stock,heat,power = (list(map(Q,path[n])) for n in ("store_path_kWh_th","produced_heat_kW","electrical_path_kW"))
    require(stock[0]==opening and stock[-1]==target,"matched opening and target")
    remaining = k
    for i,((a,b),q,p,row) in enumerate(zip(pairwise(stock),heat,power,rows,strict=True)):
        lock = i in tape
        remaining -= lock
        require(remaining>=0 and 0<=b<=upper[i+1] and row.power_floor<=q<=row.power_ceiling,
                "admissible causal stock and heat")
        require(p==(store.active+q/row.cop if q else store.idle)
                and p<=(min(cap,baseline[i]) if lock else cap)
                and b==store.retention*a+delta(q,row.heat,store.charge_eff,store.discharge_eff),
                "literal power under the current restriction")
        floor = weighted_requirements(rows,baseline,store,cap,remaining,target,i+1) if i+1<len(rows) else target
        lower = store.retention*a+delta(row.power_floor,row.heat,store.charge_eff,store.discharge_eff)
        require(b==max(floor,lower),"same causal successor state using only current restriction and residual budget")


def audit(plan,refs,saved,result,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    plain = load(refs["EN-04"])
    producer = {x["scenario_id"]:x for x in plain["cases"]}
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    programs = {(p["scenario_id"],p["arm_id"]):p["response"]["trace"] for p in archive["programs"]}
    require(all(result[k]==v for k,v in marker.items()) and result["event_end_hour"]==end
            and result["recovery_end_hour"]==stop and set(result["scenarios"])==set(saved["scenarios"]),
            "same exact study and physical recovery period")
    counts = Counter()
    common = {str(x):stop-end for x in plan["extra_cap_W"]}
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = result["scenarios"][tag]
        store,full_rows = literal_hours(case)
        rows = full_rows[end:stop]
        baseline,treatment = (programs[tag,k] for k in ("baseline","treatment"))
        start,target = freeze_stock(treatment[end-1]["store_kwh"]),freeze_stock(baseline[stop-1]["store_kwh"])
        powers = [Q(x["electrical_kw"]) for x in baseline[end:stop]]
        upper = inventory_upper(rows,store,target)
        needed = [store.active+h.power_floor/h.cop if h.power_floor else store.idle for h in rows]
        require(all(a<=b for a,b in zip(needed,powers,strict=True)) and min(upper)>=0 and start<=upper[0],
                "baseline cap and terminal stock upper intervals")
        top = max(store.active+h.power_ceiling/h.cop for h in rows)
        require(Q(row["plant_peak_kW"])==top,"literal planted heat span")
        nominal = Q(saved["scenarios"][tag]["minimum_peak_kW"])
        sufficient = []
        prior = Q(0)
        for k,r in zip(plan["loss_budgets_hours"],row["cases"],strict=True):
            require(r["allowed_locked_hours"]==k,"complete withdrawal count")
            cert = r["certificate"]
            if r["minimum_peak_kW"] is None:
                require(cert["kind"]=="stock_interval" and cut_slack(rows,powers,store,top,start,upper,target,cert,k)<0,
                        "one adverse tape refutes the full plant rating")
                prior = top+1
                counts["full_plant_exclusions"] += 1
                require(not r["plant_witnesses"],"no asserted path on an excluded arm")
                continue
            cap = Q(r["minimum_peak_kW"])
            require(max(prior,*needed)<=cap<=top,"monotone minimum and admitted electrical band")
            prior = cap
            sufficient.append((k,cap))
            for i,room in enumerate(upper[:-1]):
                critical = weighted_requirements(rows,powers,store,cap,k,target,i)
                require(critical<=(start if i==0 else room),"all interval and placement requirements pass")
                counts["robust_interval_cuts_checked"] += len(rows)-i
            if cert["kind"]=="local_power":
                require(needed[cert["hour"]]==cap,"exact local power floor")
            else:
                require(cert["kind"]=="stock_interval","recognized necessary cut")
                earlier = Q(cert["lower_probe_kW"])
                require(max(needed)<=earlier<cap
                        and cut_slack(rows,powers,store,earlier,start,upper,target,cert,k)<0
                        and cut_slack(rows,powers,store,cap,start,upper,target,cert,k)==0,
                        "exact binding necessary cut and lower refusal")
                for j in range(cert["start"],cert["stop"]):
                    h = rows[j]
                    knees = {store.active,store.active+h.heat/h.cop,store.active+h.power_ceiling/h.cop}
                    if j in cert["locked_hours"]:
                        knees = {powers[j],*(x for x in knees if x<=powers[j])}
                    require(not any(earlier<x<cap for x in knees),"affine necessary cut between endpoints")
            planned = sorted({tuple(range(k)),tuple(range(len(rows)-k,len(rows))),tuple(cert.get("locked_hours",[]))})
            witnessed = r["plant_witnesses"]
            if k not in plan["plant_witness_budgets_hours"]:
                planned = []
            require([tuple(w["lock_hours"]) for w in witnessed]==planned,"same registered plant replay tapes")
            for w in witnessed:
                verify_witness(w["path"],set(w["lock_hours"]),rows,powers,store,cap,k,start,target,upper)
                original = producer[tag]
                b,t,_ = original["programs"]
                replay_full(original,full_rows,t,b,w["path"],end,stop,plain["protocol"]["tolerances"])
                counts["full_plant_trajectories_checked"] += 1
            counts["minimum_peaks_verified"] += 1
        require(sufficient[0]==(0,nominal),"exact no-withdrawal predecessor control")
        classified = {str(x):max(k for k,c in sufficient if c<=nominal+Q(x,1000)) for x in plan["extra_cap_W"]}
        require(row["guaranteed_hours_by_extra_W"]==classified,"exact headroom sensitivity per case")
        common = {k:min(v,classified[k]) for k,v in common.items()}
    require(result["common_guaranteed_hours_by_extra_W"]==common,"same common headroom certificate")
    return {"status":"PASS",**counts}
