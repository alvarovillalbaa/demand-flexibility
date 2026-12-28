"""Independent meter parsing, service checks and peak lower certificates."""

from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction as Q
from hashlib import sha256
import re

from source import HOUR, encoded, fields, limit_dates, require


def original(p,path):
    start,end = limit_dates(p)
    values = {}
    last = None
    with path.open(newline='',encoding='utf-8-sig') as stream:
        reader = csv.reader(stream)
        head = next(reader)
        stamp,markers = [head.index(x) for x in ('utc_timestamp','interpolated')]
        indices = [head.index(name) for name in fields(p)]
        for line in reader:
            t = datetime.strptime(line[stamp],'%Y-%m-%dT%H:00:00Z').replace(tzinfo=timezone.utc)
            require(last is None or t>last,'independent UTC order')
            last = t
            if start-HOUR<=t<end:
                tags = set(re.split(r'[^A-Za-z0-9_]+',line[markers].lower()))
                available = [Q(Decimal(line[i])) if line[i].strip() else None for i in indices]
                values[t] = (available,[head[i].lower() in tags for i in indices])
    return values


def observed(rows,t):
    if t-HOUR not in rows or t not in rows:
        return 'absent_hour',None
    (before, flag_before),(after, flag_after) = rows[t-HOUR],rows[t]
    if any(x is None for x in before+after):
        return 'missing_counter',None
    if any(flag_before+flag_after):
        return 'marked_interpolation',None
    delta = tuple(y-x for x,y in zip(before,after,strict=True))
    if min(delta)<0:
        return 'decreasing_counter',None
    if delta[0]+delta[2]<delta[1]+delta[3]:
        return 'negative_background',None
    return 'available',delta


def jobs(ev,extra):
    starts = [i for i in range(1,len(ev)) if ev[i]>0 and ev[i-1]==0]
    answer = []
    for start,next_start in zip(starts,starts[1:]+[len(ev)],strict=True):
        stop = next(i for i in range(start+1,next_start) if ev[i]==0)
        original = ev[start:stop]
        answer.append((list(range(start,min(stop+extra,next_start))),sum(original),max(original)))
    return answer


def load_metrics(background,ev,event):
    combined = [x+y for x,y in zip(background,ev,strict=True)]
    later = [value for i,value in enumerate(combined) if i>max(event)]
    return {'event_peak_kW':max(combined[i] for i in event),'day_peak_kW':max(combined),
            'post_peak_kW':max(later),'post_energy_kWh':sum(later)}


def headroom(background, slot, rate, cap):
    return max(Q(0),min(rate,cap-background[slot]))


def tight(background, slots, rates, cap, demand):
    return demand>0 and sum(headroom(background,i,r,cap) for i,r in zip(slots,rates,strict=True))==demand and any(
        r>0 and background[i]<cap<=background[i]+r for i,r in zip(slots,rates,strict=True))


def verify_schedule(b,ev,event,sessions,record,evening):
    result = record['schedule_kWh']
    summary = load_metrics(b,result,event)
    summary['shifted_ev_kWh'] = sum(abs(q-x) for q,x in zip(ev,result,strict=True))/2
    require(record['metrics']==summary and sum(result)==sum(ev),'exact peaks and whole-day energy')
    best_day,best_event = summary['day_peak_kW'],summary['event_peak_kW']
    certify_day = best_day==max(b)
    certify_event = best_event==max(b[i] for i in event)
    occupied = set()
    for slots,energy,power in sessions:
        require(not occupied.intersection(slots),'nonoverlapping retained windows')
        occupied.update(slots)
        require(sum(result[i] for i in slots)==energy and all(0<=result[i]<=power for i in slots),
                'equal session energy and maximum observed hourly input')
        event_slots = [i for i in slots if i in event]
        if evening:
            event_demand = energy-power*(len(slots)-len(event_slots))
            certify_event |= tight(b,event_slots,[power]*len(event_slots),best_event,event_demand)
        powers = [headroom(b,i,power,best_event) if evening and i in event else power for i in slots]
        certify_day |= tight(b,slots,powers,best_day,energy)
        upper = [headroom(b,i,r,best_day) for i,r in zip(slots,powers,strict=True)]
        retained = [min(ev[i],limit) for i,limit in zip(slots,upper,strict=True)]
        require([min(ev[i],result[i]) for i in slots]==retained,'minimum rescheduled energy')
        for j,i in enumerate(slots):
            if result[i]>retained[j]:
                require(all(result[k]==limit for k,limit in zip(slots[:j],upper[:j],strict=True)),
                        'earliest available residual placement')
    require(all(value==0 for i,value in enumerate(result) if i not in occupied),'no out-of-window EV load')
    require(certify_day and (not evening or certify_event),'tight certified optimal peak bounds')
    return summary


def audit(p,path,study):
    source = original(p,path)
    start,end = limit_dates(p)
    hashes = sha256()
    count,slots = Counter(),Counter()
    event = set(p['event_hours_utc'])
    ext = {str(k):k for k in p['extensions_hours']}
    stats = {key:{kind:Counter() for kind in ('day','evening')} for key in ext}
    for d,row in zip(range((end-start).days),study['days'],strict=True):
        origin = start+timedelta(days=d)
        require(origin.date().isoformat()==row['day'],'exact day order')
        quality,hours = Counter(),[]
        for h in range(24):
            t = origin+HOUR*h
            why,values = observed(source,t)
            quality[why] += 1
            hours.append(values)
            hashes.update(encoded([t.isoformat(),why,values]))
        require(row['quality']==quality,'same meter refusals')
        slots.update(quality)
        if None in hours:
            require(row['status']=='unavailable' and 'extensions' not in row,'missing day retained')
            count['unavailable'] += 1
            continue
        ev = [u for _,_,_,u in hours]
        b = [first+solar-last-u for first,last,solar,u in hours]
        base = load_metrics(b,ev,event)
        require(row['baseline']==base and row['recorded_ev_kWh']==sum(ev),'same source baseline')
        status = 'boundary_censored' if ev[0] or ev[-1] else 'analyzed' if any(ev) else 'no_charge'
        require(row['status']==status,'same contiguous EV admission')
        count[status] += 1
        if status!='analyzed':
            require('extensions' not in row,'no shifted schedule based on an unsupported session')
            continue
        count['sessions'] += len(jobs(ev,0))
        count['charging_in_event_days'] += any(ev[i]>0 for i in event)
        require(row['extensions'].keys()==ext.keys(),'exact timing scenarios')
        for key,extension in ext.items():
            sessions = jobs(ev,extension)
            records = row['extensions'][key]
            require(records.keys()=={'day','evening'},'both optimization roles')
            for kind,card in records.items():
                outcome = verify_schedule(b,ev,event,sessions,card,kind=='evening')
                count['exact_optimization_roles'] += 1
                stat = stats[key][kind]
                stat['days'] += 1
                stat['lower_event_peak'] += base['event_peak_kW']>outcome['event_peak_kW']
                stat['lower_day_peak'] += base['day_peak_kW']>outcome['day_peak_kW']
                stat['higher_day_peak'] += base['day_peak_kW']<outcome['day_peak_kW']
                stat['higher_post_peak'] += base['post_peak_kW']<outcome['post_peak_kW']
                stat['added_post_event_energy'] += base['post_energy_kWh']<outcome['post_energy_kWh']
    counts = {'scheduled_days':(end-start).days,'hour_dispositions':dict(slots),**dict(count)}
    require(counts==study['counts'] and hashes.hexdigest()==study['hour_tape_sha256'] and
            stats==study['summary'],'audited source accounting and score matrix')
    return {'status':'PASS','freeze_sha256':study['freeze_sha256'],'counts':counts,
            'independent_peak_optima':count['exact_optimization_roles']*3//2,
            'independent_schedule_slots':count['exact_optimization_roles']*24}
