"""Evaluate observed EV input against exact service-preserving counterfactuals."""

import argparse
from collections import Counter
from fractions import Fraction as Q
import json

from scheduling import solve, summarize_load, windows
from source import HERE, dataset, digest, encoded, inspect_source, load, read, require


def tally(days, extensions):
    result = {str(extra): {'day':Counter(), 'evening':Counter()} for extra in extensions}
    for item in days:
        for key, arm in item.get('extensions',{}).items():
            base = item['baseline']
            for name,record in arm.items():
                out = record['metrics']
                stat = result[key][name]
                stat['days'] += 1
                stat['lower_event_peak'] += out['event_peak_kW']<base['event_peak_kW']
                stat['lower_day_peak'] += out['day_peak_kW']<base['day_peak_kW']
                stat['higher_day_peak'] += out['day_peak_kW']>base['day_peak_kW']
                stat['higher_post_peak'] += out['post_peak_kW']>base['post_peak_kW']
                stat['added_post_event_energy'] += out['post_energy_kWh']>base['post_energy_kWh']
    return result


def study(p,pin,data):
    calendar,hours,tape = data
    out = []
    counts = Counter()
    event = tuple(p['event_hours_utc'])
    for label,quality,measurements in calendar:
        item = {'day':label,'quality':quality}
        if measurements is None:
            status = 'unavailable'
        else:
            ev = [v[-1] for v in measurements]
            gross = [i-e+pv for i,e,pv,_ in measurements]
            item['baseline'] = summarize_load(gross,event)
            item['recorded_ev_kWh'] = sum(ev)
            if ev[0]>0 or ev[-1]>0:
                status = 'boundary_censored'
            elif not any(ev):
                status = 'no_charge'
            else:
                status = 'analyzed'
                background = [total-job for total,job in zip(gross,ev,strict=True)]
                records = {}
                for extra in p['extensions_hours']:
                    jobs = windows(ev,extra)
                    values = {name:solve(background,ev,jobs,event,name=='evening')
                              for name in ('day','evening')}
                    records[str(extra)] = values
                    counts['exact_optimization_roles'] += len(values)
                counts['sessions'] += len(windows(ev,0))
                counts['charging_in_event_days'] += any(ev[i]>0 for i in event)
                item['extensions'] = records
        counts[status] += 1
        item['status'] = status
        out.append(item)
    return {'status':'PASS','version':p['version'],'freeze_sha256':pin,'hour_tape_sha256':tape,
            'counts':{'scheduled_days':len(out),'hour_dispositions':hours,**dict(counts)},
            'summary':tally(out,p['extensions_hours']),'days':out}


def main():
    from verify_ev import audit

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('capture','replay','preflight'))
    parser.add_argument('--freeze-sha256')
    args = parser.parse_args()
    p,binding = [load(HERE/name) for name in ('protocol.json','source-binding.json')]
    raw = inspect_source(p,binding)
    if args.mode=='preflight':
        print(json.dumps({'status':'PASS','pinned_producer':binding['producer_version'],'source_review':'metadata only'}))
        return
    pin,frozen = args.freeze_sha256,HERE/'freeze.json'
    require(digest(frozen)==pin,'externally pinned design')
    freeze = load(frozen)
    require(freeze['version']==p['version'] and freeze['before_first_calculation'],'registered study')
    for name,sha in freeze['files_sha256'].items():
        require(digest(HERE/name)==sha,f'unchanged freeze {name}')
    capture,out = args.mode=='capture',HERE/'results'

    def retain(name,value):
        path,blob = out/f'{name}.json',encoded(value)
        if capture:
            with path.open('xb') as stream:
                stream.write(blob)
        else:
            require(path.read_bytes()==blob,f'exact replay {name}')

    if capture:
        out.mkdir()
        retain('first-attempt',{'freeze_sha256':pin,'exclusive':True})
    result = study(p,pin,dataset(p,read(p,raw)))
    retain('study',result)
    retain('audit',audit(p,raw,result))
    print(json.dumps({'status':'PASS','counts':result['counts'],
                      'scientific_sha256':{key:digest(out/f'{key}.json') for key in ('study','audit')}}))


if __name__=='__main__':
    main()
