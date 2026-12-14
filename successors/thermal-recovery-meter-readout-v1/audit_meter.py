"""Check exact open bands by eliminating a command and replay the plant."""

from collections import Counter
from fractions import Fraction as Q
from itertools import product

from audit_two import delta, freeze_stock, inventory_upper, literal_hours, replay_full, tail_commands
from run_meter import load, require


def project(planes):
    positive = [row for row in planes if row[1] > 0]
    negative = [row for row in planes if row[1] < 0]
    reduced = [(a,d,e) for a,b,d,e in planes if not b]
    for (a,b,c,strict), (x,y,z,open_) in product(positive,negative):
        reduced.append((b*x-y*a,b*z-y*c,strict or open_))
    low,high = [],[]
    for coef,rhs,strict in reduced:
        if coef < 0:
            low.append((rhs/coef,strict))
        elif coef > 0:
            high.append((rhs/coef,not strict))
        elif rhs < 0 or rhs == 0 and strict:
            return None
    lo,ol = max(low)
    hi,ch = min(high)
    return (lo,hi,ol,not ch) if lo < hi or lo == hi and not ol and ch else None


def union(components):
    result = []
    for lo,hi,ol,oh in sorted((p for p in components if p is not None),key=lambda p:(p[0],p[2],p[1],p[3])):
        if result:
            a,b,l,h = result[-1]
            if lo < b or lo == b and not (h and ol):
                point, closed = max((b,not h),(hi,not oh))
                result[-1] = a,point,l,not closed
                continue
        result.append((lo,hi,ol,oh))
    return result


def limits(rows, baseline, store, cap, e):
    by_hour = []
    for h,origin in zip(rows,baseline,strict=True):
        f = h.power_floor
        lo = max(Q(0),min(h.power_ceiling,h.cop*(min(origin,cap)-store.active)))
        hi = max(Q(0),min(h.power_ceiling,h.cop*(cap-store.active)))
        meter_origin = store.idle if lo == 0 else store.active+lo/h.cop
        cut = max(lo,h.cop*(meter_origin+2*e-store.active))
        by_hour.append(tuple(delta(x,h.heat,store.charge_eff,store.discharge_eff) for x in (f,lo,hi,cut)))
    return by_hour


def viable(rows, baseline, store, terminal, top, cap, e, kmax):
    normal = [[(*terminal,False,False)] for _ in range(kmax+1)]
    table = [normal]
    r = store.retention
    for i,(floor,clip,high,cut) in reversed(list(enumerate(limits(rows,baseline,store,cap,e)))):
        out = []
        for k,tail in enumerate(normal):
            bands = []
            box = [(-1,0,Q(0),False),(1,0,top[i],False),(0,-1,-floor,False)]
            for a,b,l,h in tail:
                common = [(r,1,b,h),(-r,-1,-a,l)]
                bands.append(project(box+common+[(0,1,clip if k else high,False)]))
                if k and cut < high:
                    for x,y,m,n in normal[k-1]:
                        clipped = [(r,0,y-clip,n),(-r,0,clip-x,m)]
                        bands.append(project(box+common+clipped+[(0,-1,-cut,True),(0,1,high,False)]))
            out.append(union(bands))
        normal = out
        table.append(out)
    return table[::-1]


def encloses(intervals,x):
    return any(lo <= x <= hi and not (x == lo and ol or x == hi and oh) for lo,hi,ol,oh in intervals)


def verify_witness(w, path_rows, base, store, cap, error, budget, table, x):
    restricted = set(w["restricted_hours"])
    increments = limits(path_rows,base,store,cap,error)
    stock = list(map(Q,w["path"]["store_path_kWh_th"]))
    powers = list(map(Q,w["path"]["electrical_path_kW"]))
    require(len(stock) == len(path_rows)+1 and stock[0] == x, "same reconstructed starting stock")
    for i,(h,record,choice) in enumerate(zip(path_rows,w["records"],increments,strict=True)):
        floor,clip,high,cut = choice
        u = Q(record["request_increment_kWh_th"])
        require(record["remaining_restrictions"] == budget and floor <= u <= high and
                (not budget or u <= clip or u > cut), "ambiguous effective clipping excluded")
        actual = min(u,clip) if i in restricted else u
        heat = h.heat + (actual/store.charge_eff if actual >= 0 else actual*store.discharge_eff)
        power = store.idle if not heat else store.active+heat/h.cop
        meter = Q(record["reading_kW"])
        require(power == powers[i] and meter-power == (-1)**(i+w["meter_polarity"])*error,
                "literal metered power at an error endpoint")
        if budget and u > clip:
            other = u if actual == clip else clip
            alternative = h.heat + (other/store.charge_eff if other >= 0 else other*store.discharge_eff)
            counter = store.idle if alternative == 0 else store.active+alternative/h.cop
            require(abs(counter-meter)>error,"unique interpretation of the observed power")
        budget -= actual < u
        require(stock[i+1] == store.retention*stock[i]+actual and encloses(table[i+1][budget],stock[i+1]),
                "exact decoded stock continues within audited viability bands")


def audit(plan, refs, earlier, local, two, saved, marker):
    producer,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    plain = load(refs["EN-04"])
    original = {case["scenario_id"]:case for case in plain["cases"]}
    end,stop = (local[k] for k in ("event_end_hour","recovery_end_hour"))
    programs = {(p["scenario_id"],p["arm_id"]):p["response"]["trace"] for p in archive["programs"]}
    require(all(saved[k] == v for k,v in marker.items()) and saved["scenarios"].keys() == original.keys() and
            saved["recovery_hours"] == stop-end, "same complete scenario and duration")
    stats = Counter()
    discrepancies = [0.0,0.0]
    for case in producer["cases"]:
        name = case["scenario_id"]
        store,full = literal_hours(case)
        rows = full[end:stop]
        base,treated = (programs[name,arm] for arm in ("baseline","treatment"))
        baseline = [Q(row["electrical_kw"]) for row in base[end:stop]]
        x = freeze_stock(treated[end-1]["store_kwh"])
        terminal = tuple(map(Q,earlier["scenarios"][name]["accepted_terminal_band_kWh_th"]))
        top = inventory_upper(rows,store,terminal[1])
        current = saved["scenarios"][name]
        require(set(current) == set(plan["cap_labels"]), "same registered recovery caps")
        base_program,treatment,_ = original[name]["programs"]
        for label,record in current.items():
            inherited = two["scenarios"][name][label]
            cap = Q(record["cap_kW"])
            require(cap == Q(inherited["cap_kW"]) and record["previous_two_loss_maximum_restrictions"] ==
                    inherited["arms"]["any_two"]["maximum_locked_hours"], "same previous-loss comparison")
            k = record["fresh_maximum_restrictions"]
            exact = viable(rows,baseline,store,terminal,top,cap,Q(0),min(k+1,len(rows)))
            require(max(b for b,intervals in enumerate(exact[0]) if encloses(intervals,x)) == k, "zero-noise guarantee")
            lo,hi = map(Q,record["full_guarantee_meter_bracket_kW"])
            require((hi-lo)*plan["meter_ticks_per_kW"] == 1, "adjacent meter grid points")
            probes = {Q(name):val for name,val in record["probes"].items()}
            require(set(probes) == {*(Q(e)/1000 for e in plan["meter_halfwidth_W"]),lo,hi}, "complete meter probes")
            for e,probe in probes.items():
                table = viable(rows,baseline,store,terminal,top,cap,e,k)
                expected = [[(Q(a),Q(b),l,r) for a,b,l,r in band] for band in probe["opening_bands_kWh_th"]]
                possible = max((i for i,b in enumerate(table[0]) if encloses(b,x)),default=None)
                require(expected == table[0] and possible == probe["maximum_restrictions"], "exact audited opening bands")
                stats["opening_bands_checked"] += len(expected)
                stats["meter_probes_checked"] += 1
                if e == lo:
                    require(possible == k and len(record["witnesses"]) == 2, "full guarantee at lower bracket point")
                    for index,w in enumerate(record["witnesses"]):
                        hours = list(range(k)) if index == 0 else list(range(len(rows)-k,len(rows)))
                        require(w["restricted_hours"] == hours and w["meter_polarity"] == index, "registered witness boundary tapes")
                        verify_witness(w,rows,baseline,store,cap,e,k,table,x)
                        closing = Q(w["path"]["store_path_kWh_th"][-1])
                        tail,final = tail_commands(case,full,store,base_program["actions"],stop,closing)
                        require(final == Q(case["scenario"]["terminal_store_kwh"]), "late continuation restores original closing")
                        continued = base_program | {"actions":base_program["actions"][:stop]+tail}
                        p,s = replay_full(original[name],full,treatment,continued,w["path"],end,stop,plain["protocol"]["tolerances"])
                        discrepancies = [max(p,discrepancies[0]),max(s,discrepancies[1])]
                        stats["full_plant_trajectories"] += 1
                if e == hi:
                    require(possible != k, "full guarantee excluded at next meter tick for this controller class")
            stats["cap_tolerance_brackets"] += 1
    return {"status":"PASS","counts":dict(stats),"maximum_power_error_kW":discrepancies[0],
            "maximum_stock_error_kWh_th":discrepancies[1]}
