"""Test four chronological charging rules against the earlier hindsight bound."""

import argparse
from collections import Counter
from datetime import date
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from policy import Offer, replay

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / 'metered-ev-shift-v1'
sys.path.insert(0, str(PARENT))
from scheduling import minimum_cap, summarize_load, windows
from source import dataset, digest, encoded, inspect_source, load, read, require
sys.path.pop(0)


def parent_inputs(protocol):
    for name, expected in protocol['parent_files_sha256'].items():
        require(digest(PARENT / name) == expected, f'unchanged parent {name}')
    owner_receipt = HERE.parents[1] / 'docs/results/2026/11-25/metered-ev-shift-verification.json'
    require(digest(owner_receipt) == protocol['parent_owner_receipt_sha256'], 'accepted owner receipt')
    ancestor = load(PARENT / 'protocol.json')
    result, audit = [load(PARENT / 'results' / f'{name}.json') for name in ('study', 'audit')]
    frozen = digest(PARENT / 'freeze.json')
    require(result['status'] == audit['status'] == 'PASS' and result['counts'] == audit['counts'] and
            result['freeze_sha256'] == audit['freeze_sha256'] == frozen and
            protocol['extension_hours'] in ancestor['extensions_hours'], 'accepted matched experiment')
    return ancestor, result, inspect_source(ancestor, load(PARENT / 'source-binding.json'))


def compare_days(rows, names):
    mixed = [row for row in rows if row['status'] == 'analyzed']
    stats = {}
    for name in names:
        counts = Counter()
        event_totals = Counter()
        for row in mixed:
            base, best, actual = row['baseline'], row['oracle'], row['arms'][name]['metrics']
            improvement = base['event_peak_kW'] - actual['event_peak_kW']
            best_improvement = base['event_peak_kW'] - best['event_peak_kW']
            counts['lower_event_peak'] += improvement > 0
            counts['higher_event_peak'] += improvement < 0
            counts['matched_oracle_event'] += actual['event_peak_kW'] == best['event_peak_kW']
            counts['matched_oracle_on_opportunity'] += best_improvement > 0 and improvement == best_improvement
            counts['improved_on_opportunity'] += best_improvement > 0 and improvement > 0
            counts['lower_day_peak'] += actual['day_peak_kW'] < base['day_peak_kW']
            counts['higher_day_peak'] += actual['day_peak_kW'] > base['day_peak_kW']
            counts['higher_post_peak'] += actual['post_peak_kW'] > base['post_peak_kW']
            counts['lower_event_without_higher_post_peak'] += improvement > 0 and actual['post_peak_kW'] <= base['post_peak_kW']
            event_totals['event_reduction_sum_kW'] += improvement
            event_totals['event_oracle_gap_sum_kW'] += best_improvement - improvement
        stats[name] = {**counts, **event_totals}
    return stats


def analyze(p, pin, ancestor, prior, data):
    calendar, quality, tape = data
    require(prior['hour_tape_sha256'] == tape and prior['counts']['hour_dispositions'] == quality,
            'same 2016 measured archive')
    event = frozenset(ancestor['event_hours_utc'])
    key = str(p['extension_hours'])
    last_day, previous_profile = None, None
    result = []
    counts = Counter()
    for (day, flags, increments), source_day in zip(calendar, prior['days'], strict=True):
        require((day, flags) == (source_day['day'], source_day['quality']), 'same dated support')
        role = {'day': day, 'quality': flags, 'status': source_day['status']}
        counts[role['status']] += 1
        result.append(role)
        require((increments is None) == (role['status'] == 'unavailable'), 'same incomplete days')
        if increments is None:
            continue
        ev = [v[-1] for v in increments]
        background = [i - e + pv - x for i, e, pv, x in increments]
        if role['status'] == 'analyzed':
            baseline = summarize_load([b + q for b, q in zip(background, ev, strict=True)], event)
            optimum = {k: Q(v) for k, v in source_day['extensions'][key]['evening']['metrics'].items()}
            require(baseline == {k: Q(v) for k, v in source_day['baseline'].items()} and
                    sum(ev) == Q(source_day['recorded_ev_kWh']), 'same measured baseline and service')
            jobs = [Offer(first, end, energy, rate) for first, _, end, energy, rate in windows(ev, int(key))]
            counts['sessions'] += len(jobs)
            counts['oracle_event_opportunity_days'] += optimum['event_peak_kW'] < baseline['event_peak_kW']
            age = (date.fromisoformat(day) - date.fromisoformat(last_day)).days if last_day else None
            counts['days_with_prior_complete_profile'] += age is not None
            arms = {}
            for name in p['arms']:
                charge, plans = replay(name, background, jobs, event, previous_profile, minimum_cap)
                metrics = summarize_load([b + q for b, q in zip(background, charge, strict=True)], event)
                metrics['shifted_ev_kWh'] = sum(max(Q(0), x-y) for x, y in zip(ev, charge, strict=True))
                require((metrics['event_peak_kW'], metrics['day_peak_kW']) >=
                        (optimum['event_peak_kW'], optimum['day_peak_kW']), 'causal schedule respects oracle bound')
                require(sum(ev) == sum(charge), 'daily electricity service conserved')
                arms[name] = {'schedule_kWh': charge, 'planned_caps_kW': plans, 'metrics': metrics,
                              'event_oracle_gap_kW': metrics['event_peak_kW'] - optimum['event_peak_kW'],
                              'post_event_delta_kWh': metrics['post_energy_kWh'] - baseline['post_energy_kWh']}
                counts['policy_day_roles'] += 1
                counts['checked_plan_hours'] += len(plans)
            role.update({'profile_age_days': age, 'recorded_ev_kWh': sum(ev),
                         'baseline': baseline, 'oracle': optimum, 'arms': arms})
        last_day, previous_profile = day, background
    require(all(counts[k] == prior['counts'][k] for k in ('analyzed', 'unavailable', 'boundary_censored',
                                                         'no_charge', 'sessions')), 'complete calendar and offer cohort')
    return {'status': 'PASS', 'version': p['version'], 'freeze_sha256': pin, 'hour_tape_sha256': tape,
            'counts': {'scheduled_days': len(result), **counts}, 'days': result, 'summary': compare_days(result, p['arms'])}


def main():
    from independent import audit

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode', choices=('capture', 'replay', 'preflight'))
    cli.add_argument('--freeze-sha256')
    args = cli.parse_args()
    p = load(HERE / 'protocol.json')
    ancestor, prior, raw = parent_inputs(p)
    if args.mode == 'preflight':
        print(json.dumps({'status': 'PASS', 'metered_source': 'same as parent', 'days': prior['counts']['scheduled_days']}))
        return
    pin, path = args.freeze_sha256, HERE / 'freeze.json'
    require(digest(path) == pin, 'externally pinned protocol')
    freeze = load(path)
    require(freeze['version'] == p['version'] and freeze['before_first_calculation'], 'same frozen version')
    for name, expected in freeze['files_sha256'].items():
        require(digest(HERE / name) == expected, f'unchanged frozen file {name}')
    capture, out = args.mode == 'capture', HERE / 'results'

    def retain(name, item):
        path = out / f'{name}.json'
        if capture:
            with path.open('xb') as stream:
                stream.write(encoded(item))
        else:
            require(path.read_bytes() == encoded(item), f'exact replay {name}')

    if capture:
        out.mkdir()
        retain('first-attempt', {'exclusive': True, 'freeze_sha256': pin})
    result = analyze(p, pin, ancestor, prior, dataset(ancestor, read(ancestor, raw)))
    retain('study', result)
    retain('audit', audit(p, ancestor, prior, raw, result))
    print(json.dumps({'status': 'PASS', 'counts': result['counts'],
                      'scientific_sha256': {k: digest(out / f'{k}.json') for k in ('study', 'audit')}}))


if __name__ == '__main__':
    main()
