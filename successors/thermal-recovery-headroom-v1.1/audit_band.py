"""Verify the tolerance-band inverse using weighted cuts and plant trajectories."""

from collections import Counter
from fractions import Fraction as Q
from itertools import pairwise

from audit_headroom import (cut_slack, delta, freeze_stock, inventory_upper,
                            literal_hours, replay_full, weighted_requirements)
from run_headroom import load, require


def audit(plan,refs,old,result,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    plain = load(refs["EN-04"])
    producer = {x["scenario_id"]:x for x in plain["cases"]}
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    epsilon = Q(source["protocol"]["tolerances"][plan["terminal_tolerance_field"]])
    require(epsilon==Q(result["terminal_tolerance_kWh_th"])==Q("0.000001")
            and all(result[k]==v for k,v in marker.items())
            and result["event_end_hour"]==end and result["recovery_end_hour"]==stop
            and set(result["scenarios"])==set(old["scenarios"]),"same original tolerance and recovery interval")
    programs = {(p["scenario_id"],p["arm_id"]):p["response"]["trace"] for p in archive["programs"]}
    common = {str(x):stop-end for x in plan["extra_cap_W"]}
    counts = Counter()
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = result["scenarios"][tag]
        store,full_rows = literal_hours(case)
        rows = full_rows[end:stop]
        base_trace,treat_trace = (programs[tag,k] for k in ("baseline","treatment"))
        start,raw = freeze_stock(treat_trace[end-1]["store_kwh"]),Q(base_trace[stop-1]["store_kwh"])
        low,high = max(Q(0),raw-epsilon),min(store.capacity,raw+epsilon)
        upper = inventory_upper(rows,store,high)
        baseline = [Q(x["electrical_kw"]) for x in base_trace[end:stop]]
        local = [store.active+h.power_floor/h.cop if h.power_floor else store.idle for h in rows]
        top = max(store.active+h.power_ceiling/h.cop for h in rows)
        require(list(map(Q,row["accepted_terminal_band_kWh_th"]))==[low,high] and Q(row["plant_peak_kW"])==top
                and all(a<=p for a,p in zip(local,baseline,strict=True)) and min(upper)>=0 and start<=upper[0],
                "literal terminal band and local power constraints")
        previous = old["scenarios"][tag]["cases"]
        nominal = Q(previous[0]["minimum_peak_kW"])
        old_two = previous[2]
        prior_shortfall = row["first_capture_two_lock_shortfall_kWh_th"]
        if old_two["minimum_peak_kW"] is None:
            target = freeze_stock(raw)
            saved = old_two["certificate"]
            missing = -cut_slack(rows,baseline,store,top,start,inventory_upper(rows,store,target),target,saved,2)
            require(Q(prior_shortfall)==missing and 0<missing<epsilon and saved["locked_hours"]==[22,23],
                    "first-capture two-hour exclusion is below the terminal tolerance")
        else:
            require(prior_shortfall is None,"exact-target predecessor admitted two losses")
        classified = []
        prior = Q(0)
        for k,r,old_case in zip(plan["loss_budgets_hours"],row["cases"],previous,strict=True):
            require(k==r["allowed_locked_hours"]==old_case["allowed_locked_hours"],"same complete loss roster")
            cert = r["certificate"]
            value = r["minimum_peak_kW"]
            if value is None:
                require(old_case["minimum_peak_kW"] is None and not r["plant_witnesses"]
                        and cert["kind"]=="stock_interval"
                        and cut_slack(rows,baseline,store,top,start,upper,low,cert,k)<0,
                        "one adverse tape defeats full equipment power within the band")
                prior = top+1
                counts["full_plant_exclusions"] += 1
                continue
            cap = Q(value)
            require(max(prior,*local)<=cap<=top and (old_case["minimum_peak_kW"] is None
                    or cap<=Q(old_case["minimum_peak_kW"])),"nested band and loss-count optima")
            prior = cap
            classified.append((k,cap))
            for i,room in enumerate(upper[:-1]):
                bound = weighted_requirements(rows,baseline,store,cap,k,low,i)
                require(bound<=(start if i==0 else room),"all interval and placement requirements pass in band")
                counts["robust_interval_cuts_checked"] += len(rows)-i
            if cert["kind"]=="local_power":
                require(local[cert["hour"]]==cap,"exact local lower bound")
            else:
                q = Q(cert["lower_probe_kW"])
                require(cert["kind"]=="stock_interval" and max(local)<=q<cap
                        and cut_slack(rows,baseline,store,q,start,upper,low,cert,k)<0
                        and cut_slack(rows,baseline,store,cap,start,upper,low,cert,k)==0,
                        "exact necessary cut and lower refusal in band")
                for j in range(cert["start"],cert["stop"]):
                    h = rows[j]
                    knees = {store.active,store.active+h.heat/h.cop,store.active+h.power_ceiling/h.cop}
                    if j in cert["locked_hours"]:
                        knees = {baseline[j],*(x for x in knees if x<=baseline[j])}
                    require(not any(q<x<cap for x in knees),"affine necessary cut between endpoints")
            tapes = sorted({tuple(range(k)),tuple(range(len(rows)-k,len(rows))),tuple(cert.get("locked_hours",[]))})
            witnesses = r["plant_witnesses"]
            require([tuple(w["lock_hours"]) for w in witnesses]==(tapes if k in plan["plant_witness_budgets_hours"] else []),
                    "same registered plant replay tapes")
            for w in witnesses:
                path = w["path"]
                stock,heat,power = (list(map(Q,path[n])) for n in ("store_path_kWh_th","produced_heat_kW","electrical_path_kW"))
                require(stock[0]==start and low<=stock[-1]<=high,"terminal stock within the admitted margin")
                left = k
                for i,((a,c),q,power_i,h) in enumerate(zip(pairwise(stock),heat,power,rows,strict=True)):
                    lock = i in w["lock_hours"]
                    left -= lock
                    floor = weighted_requirements(rows,baseline,store,cap,left,low,i+1) if i+1<len(rows) else low
                    minimal = a*store.retention+delta(h.power_floor,h.heat,store.charge_eff,store.discharge_eff)
                    require(left>=0 and 0<=c<=upper[i+1] and h.power_floor<=q<=h.power_ceiling
                            and power_i==(store.active+q/h.cop if q else store.idle)
                            and power_i<=(min(cap,baseline[i]) if lock else cap)
                            and c==a*store.retention+delta(q,h.heat,store.charge_eff,store.discharge_eff)
                            ==max(floor,minimal),"literal causal transition under authorized power")
                original = producer[tag]
                base_program,treat_program,_ = original["programs"]
                replay_full(original,full_rows,treat_program,base_program,path,end,stop,plain["protocol"]["tolerances"])
                counts["full_plant_trajectories_checked"] += 1
            counts["minimum_peaks_verified"] += 1
        expected = {str(x):max(k for k,c in classified if c<=nominal+Q(x,1000)) for x in plan["extra_cap_W"]}
        require(row["guaranteed_hours_by_extra_W"]==expected,"same exact headroom guarantees for this case")
        common = {k:min(v,expected[k]) for k,v in common.items()}
    require(result["common_guaranteed_hours_by_extra_W"]==common,"same headroom guarantee across three cases")
    return {"status":"PASS",**counts}
