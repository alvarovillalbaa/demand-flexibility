"""Independently reconstruct the meter ledger and certify each chronological action."""

from collections import Counter
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'metered-ev-shift-v1'))
from source import HOUR, encoded, limit_dates, require
from verify_ev import headroom, jobs, load_metrics, observed, original, tight, verify_schedule
sys.path.pop(0)


def certify_step(h, slots, remaining, rate, event, base, charge, past, profile, caps):
    last_observed = base[h-1] if h else Q(0)
    labeled = past[:h] + (profile[h:] if profile is not None else [last_observed] * (len(base)-h))
    evening, whole = caps
    event_floor = max(labeled[k] for k in event)
    event_slots = [k for k in slots if k in event]
    required = remaining - rate*(len(slots)-len(event_slots))
    event_limits = [headroom(labeled,k,rate,evening) for k in event_slots]
    require(evening >= event_floor and sum(event_limits) >= required and
            (evening == event_floor or tight(labeled,event_slots,[rate]*len(event_slots),evening,required)),
            'minimum predicted event peak under prior information')
    power = [headroom(labeled,k,rate,evening) if k in event else rate for k in slots]
    bounds = [headroom(labeled,k,r,whole) for k,r in zip(slots,power,strict=True)]
    floor = max(labeled)
    require(whole >= floor and sum(bounds) >= remaining and
            (whole == floor or tight(labeled,slots,power,whole,remaining)), 'minimum predicted full-day peak')
    require(charge == min(remaining,bounds[0]), 'earliest permitted committed charge')


def certify_arm(name, record, sessions, b, ev, event, history, reference, base_metrics):
    dispatch = record['schedule_kWh']
    require(len(dispatch) == 24, 'full day dispatch')
    spent = load_metrics(b,dispatch,event)
    spent['shifted_ev_kWh'] = sum(abs(a-q) for a,q in zip(ev,dispatch,strict=True))/2
    require(spent == record['metrics'] and sum(dispatch) == sum(ev), 'same measured load accounting')
    event_gap = spent['event_peak_kW'] - reference['event_peak_kW']
    require(event_gap >= 0 and (event_gap or spent['day_peak_kW'] >= reference['day_peak_kW']) and
            event_gap == record['event_oracle_gap_kW'], 'same lower oracle bound')
    require(spent['post_energy_kWh'] - base_metrics['post_energy_kWh'] == record['post_event_delta_kWh'],
            'same signed rebound energy')
    entries = list(record['planned_caps_kW'])
    plans = {h: (event_cap,day_cap) for h,event_cap,day_cap in entries}
    require([h for h,*_ in entries] == sorted(plans), 'one plan per hour in commit order')
    live = set()
    gross = [x+q for x,q in zip(b,dispatch,strict=True)]
    matched = 0
    for slots, energy, rate in sessions:
        require(not live.intersection(slots) and sum(dispatch[k] for k in slots) == energy, 'exact distinct sessions')
        live.update(slots)
        outside = [k for k in slots if k not in event]
        inside = [k for k in slots if k in event]
        external = min(energy, rate*len(outside))
        remaining = energy
        for k in slots:
            q = dispatch[k]
            require(0 <= q <= min(remaining,rate) and remaining-q <= rate*(slots[-1]-k), 'viable service after action')
            if name == 'flat':
                require(q*len(slots) == energy, 'flat charge across whole window')
            elif name == 'clock':
                require(q*len(inside) == energy-external if k in event else q*len(outside) == external,
                        'clock rule fills outside event first with uniform rates')
            elif remaining:
                profile = history if name == 'previous_complete_day' else None
                certify_step(k,[h for h in slots if h>=k],remaining,rate,event,b,q,gross,profile,plans[k])
                matched += 1
            remaining -= q
    require(all(q == 0 for k,q in enumerate(dispatch) if k not in live) and matched == len(plans),
            'no charging outside declared windows and every plan checked')
    return matched


def independent_summary(observations, names):
    output = {}
    for name in names:
        seen = [(base,oracle,arms[name]['metrics']) for base,oracle,arms in observations]
        gain = [(a['event_peak_kW']-c['event_peak_kW'],a['event_peak_kW']-b['event_peak_kW']) for a,b,c in seen]
        rebound = [c['post_peak_kW'] > a['post_peak_kW'] for a,_,c in seen]
        change = [c['day_peak_kW']-a['day_peak_kW'] for a,_,c in seen]
        output[name] = {
            'lower_event_peak': sum(a>0 for a,_ in gain), 'higher_event_peak': sum(a<0 for a,_ in gain),
            'matched_oracle_event': sum(a==b for a,b in gain),
            'matched_oracle_on_opportunity': sum(a==b and b>0 for a,b in gain),
            'improved_on_opportunity': sum(a>0 and b>0 for a,b in gain),
            'lower_day_peak': sum(value<0 for value in change), 'higher_day_peak': sum(value>0 for value in change),
            'higher_post_peak': sum(rebound),
            'lower_event_without_higher_post_peak': sum(a>0 and not r for (a,_),r in zip(gain,rebound,strict=True)),
            'event_reduction_sum_kW': sum(a for a,_ in gain), 'event_oracle_gap_sum_kW': sum(b-a for a,b in gain),
        }
    return output


def audit(p, ancestor, original_study, raw, report):
    stored = original(ancestor,raw)
    start,end = limit_dates(ancestor)
    event = set(ancestor['event_hours_utc'])
    extension = p['extension_hours']
    prior, previous_day = None, None
    counts = Counter({'scheduled_days': (end-start).days})
    observations = []
    tape = sha256()
    for day, saved, oracle in zip(range(counts['scheduled_days']),report['days'],original_study['days'],strict=True):
        dt = start+timedelta(days=day)
        rows = []
        quality = Counter()
        for h in range(24):
            label = dt+h*HOUR
            reason, sample = observed(stored,label)
            quality[reason] += 1
            rows.append(sample)
            tape.update(encoded([label.isoformat(),reason,sample]))
        require(saved['day'] == dt.date().isoformat() and saved['quality'] == quality, 'same calendar and meter outcomes')
        if None in rows:
            require(saved['status'] == 'unavailable' and 'arms' not in saved, 'same unavailable day')
            counts['unavailable'] += 1
            continue
        background = [gi+pv-ge-energy for gi,ge,pv,energy in rows]
        ev = [fields[-1] for fields in rows]
        status = 'boundary_censored' if ev[0] or ev[-1] else 'analyzed' if any(ev) else 'no_charge'
        require(saved['status'] == status, 'same charge strata')
        counts[status] += 1
        if status == 'analyzed':
            windows = jobs(ev,extension)
            age = None if previous_day is None else day-previous_day
            base = load_metrics(background,ev,event)
            optimum = saved['oracle']
            inherited = oracle['extensions'][str(extension)]['evening']
            exact = {'schedule_kWh': list(map(Q,inherited['schedule_kWh'])),
                     'metrics': {metric:Q(x) for metric,x in inherited['metrics'].items()}}
            require(exact['metrics'] == optimum and saved['baseline'] == base and saved['recorded_ev_kWh'] == sum(ev),
                    'exact matched benchmarks')
            verify_schedule(background,ev,event,windows,exact,True)
            require(saved['profile_age_days'] == age and set(saved['arms']) == set(p['arms']),
                    'same prior-only history and registered arms')
            for name, arm in saved['arms'].items():
                counts['checked_plan_hours'] += certify_arm(name,arm,windows,background,ev,event,prior,optimum,base)
                counts['policy_day_roles'] += 1
            counts['sessions'] += len(windows)
            counts['days_with_prior_complete_profile'] += age is not None
            counts['oracle_event_opportunity_days'] += base['event_peak_kW'] > optimum['event_peak_kW']
            observations.append((base,optimum,saved['arms']))
        else:
            require('arms' not in saved, 'unsupported schedule stays absent')
        prior, previous_day = background,day
    require(counts == report['counts'] and tape.hexdigest() == report['hour_tape_sha256'] and
            independent_summary(observations,p['arms']) == report['summary'], 'matched summary and full exact audit')
    return {'status': 'PASS', 'freeze_sha256': report['freeze_sha256'], 'counts': dict(counts),
            'schedule_intervals_checked': counts['policy_day_roles']*24,
            'predicted_peak_certificates': 2*counts['checked_plan_hours']}
