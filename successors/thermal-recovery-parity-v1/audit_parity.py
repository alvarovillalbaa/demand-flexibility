"""Verify inverse peak bounds against independent thermal replay."""

from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256

from audit_energy import check_cover, witness_cost
from audit_recovery import freeze_stock, literal_hours, replay_full
from run_parity import encode, load, require


def expected_cap(lo,hi,unsigned,target):
    if hi-lo<=target:
        return None
    order = [lo,*sorted(v for v in unsigned if lo<v<hi),hi]
    widths = [b-a for a,b in zip(order,order[1:])]
    j = widths.index(max(widths))
    return order[j]+widths[j]/2


def verify_threshold(plan,rows,store,start,target,budget,parent,record,counts):
    minimum = Q(parent["minimum_peak_kW"])
    ancestor = parent["arms"]["1"]
    require(Q(record["budget_kWh"])==budget,"exact electrical budget")
    cap_low,cap_high = map(Q,record["cap_kW"])
    if record["status"]=="at_physical_minimum":
        witness = record["witness"]
        require(cap_low==cap_high==minimum and record["target_met"] and record["queries"]==[]
                and witness_cost(rows,store,minimum,start,target,witness)<=budget,
                "physical minimum attains the electrical budget")
        counts["physical_minima_verified"] += 1
        return witness
    require(record["status"]=="bracketed","registered inverse status")
    lo,hi = minimum,Q(parent["arms"]["5/4"]["peak_cap_kW"])
    width = Q(plan["target_peak_width_kW"])
    unsigned,endpoints = set(),{}
    for event in record["queries"]:
        cap = Q(event["cap_kW"])
        require(cap==expected_cap(lo,hi,unsigned,width),"deterministic inverse query order")
        status = event["status"]
        if status=="attained":
            hi,endpoints["upper"] = cap,event["proof_sha256"]
        elif status=="excluded":
            lo,endpoints["lower"] = cap,event["proof_sha256"]
        else:
            detail = event["detail"]
            lower,upper = map(Q,detail["energy_kWh"])
            require(status=="unresolved" and lower<=budget<upper and detail["splits_used"]==plan["maximum_on_off_splits"]
                    and sha256(encode(detail)).hexdigest()==event["proof_sha256"],"retained unsigned budget query")
            unsigned.add(cap)
        counts[status+"_queries"] += 1
    n = len(record["queries"])
    require(0<n<=plan["maximum_queries_per_case"]
            and (n==plan["maximum_queries_per_case"] or expected_cap(lo,hi,unsigned,width) is None)
            and (lo,hi)==(cap_low,cap_high) and record["target_met"]==(hi-lo<=width),
            "same final inverse bracket and stopping rule")
    for key,pin in endpoints.items():
        require(sha256(encode(record[key])).hexdigest()==pin,"retained endpoint proof matches its accepted query")
    if "lower" in endpoints:
        lower,leaves,usable = check_cover(plan,record["lower"],rows,store,lo,start,target)
        counts["on_off_leaves_verified"] += leaves
        counts["feasible_relaxation_leaves"] += usable
    else:
        lower = Q(ancestor["minimum_electrical_kWh"][0])
        require(record["lower"]["inherited_factor"]=="1","same inherited minimum-peak exclusion")
    require(Q(record["lower"]["lower_kWh"])==lower>budget,"all trajectories at lower cap exceed the electrical budget")
    upper = record["upper"]
    measured = witness_cost(rows,store,hi,start,target,upper["witness"])
    require(measured==Q(upper["energy_kWh"])<=budget,"exact full trajectory meets upper peak and energy limits")
    counts["inverse_brackets_verified"] += 1
    return upper["witness"]


def audit(plan,refs,parent,record,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    plain = load(refs["EN-04"])
    authored = {c["scenario_id"]:c for c in plain["cases"]}
    programs = {(p["scenario_id"],p["arm_id"]):p["response"]["trace"] for p in archive["programs"]}
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    require(all(record[k]==v for k,v in marker.items()) and record["event_end_hour"]==end
            and record["recovery_end_hour"]==stop and stop-end==24 and set(record["scenarios"])==set(authored),
            "same original treatment and recovery clock")
    counts = Counter()
    power_error,stock_error = 0.0,0.0
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = record["scenarios"][tag]
        old = parent["scenarios"][tag]
        store,rows = literal_hours(case)
        baseline,treatment = (programs[tag,k] for k in ("baseline","treatment"))
        start,target = freeze_stock(treatment[end-1]["store_kwh"]),freeze_stock(baseline[stop-1]["store_kwh"])
        prefix = sum(Q(t["electrical_kw"])-Q(b["electrical_kw"]) for t,b in zip(treatment[:end],baseline[:end],strict=True))
        energy = sum(Q(x["electrical_kw"]) for x in baseline[end:stop])
        delta = [Q(x)-energy for x in old["arms"]["1"]["minimum_electrical_kWh"]]
        require(Q(row["prefix_difference_kWh"])==prefix and Q(row["minimum_peak_kW"])==Q(old["minimum_peak_kW"])
                and list(map(Q,row["recovery_difference_at_minimum_kWh"]))==delta
                and list(map(Q,row["full_difference_at_minimum_kWh"]))==[x+prefix for x in delta]
                and set(row["thresholds"])=={"recovery","full_interval"},
                "literal baselines and fixed-prefix whole-interval difference")
        producer = authored[tag]
        base_program,treatment_program,_ = producer["programs"]
        for label,budget in (("recovery",energy),("full_interval",energy-prefix)):
            path = verify_threshold(plan,rows[end:stop],store,start,target,budget,old,row["thresholds"][label],counts)
            p,e = replay_full(producer,rows,treatment_program,base_program,path,end,stop,plain["protocol"]["tolerances"])
            power_error,stock_error = max(power_error,p),max(stock_error,e)
            counts["trajectories_verified"] += 1
    return {"status":"PASS",**counts,"hourly_plant_replay_steps":48*counts["trajectories_verified"],
            "largest_power_residual_kW":power_error,"largest_deadline_stock_residual_kWh_th":stock_error}
