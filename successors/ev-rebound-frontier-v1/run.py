"""Capture or replay the exact whole-day-capped EV peak region."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.with_name('metered-ev-shift-v1')
LOCAL_FILES = ('README.md', 'protocol.json', 'frontier.py', 'run.py', 'tests/test_frontier.py')
sys.path.insert(0, str(PARENT))

from source import dataset, digest, encoded, inspect_source, load, read, require
from scheduling import summarize_load, windows
from frontier import solve


def validate_parent(protocol):
    pin = PARENT / 'freeze.json'
    study = PARENT / 'results/study.json'
    require(digest(pin) == protocol['parent_freeze_sha256'], 'pinned parent freeze')
    require(digest(study) == protocol['parent_study_sha256'], 'pinned parent study')
    frozen = load(pin)
    require(frozen['version'] == protocol['parent'] and frozen['before_first_calculation'],
            'accepted parent design')
    for name, sha in frozen['files_sha256'].items():
        require(digest(PARENT / name) == sha, f'unchanged parent file {name}')


def consequences(baseline, old, records):
    first = records['event_first']['metrics']
    guarded = records['post_guarded']['metrics']
    require(first['event_peak_kW'] == Q(old['event_peak_kW'])
            and first['post_peak_kW'] <= Q(old['post_peak_kW'])
            and Q(old['day_peak_kW']) <= baseline['day_peak_kW'],
            'reconcile minimum event and retained parent post-event witness')
    rebounds = Q(old['post_peak_kW']) > baseline['post_peak_kW']
    needed = first['post_peak_kW'] > baseline['post_peak_kW']
    require(needed == (guarded['event_peak_kW'] > first['event_peak_kW']),
            'strict trade-off exactly when a later rebound is necessary')
    return {
        'original_higher_post_peak': rebounds,
        'original_rebound_avoided_at_same_event_minimum': rebounds and not needed,
        'post_rebound_required_at_event_minimum': needed,
        'post_guarded_lower_event_peak': guarded['event_peak_kW'] < baseline['event_peak_kW'],
        'event_first_lower_event_peak': first['event_peak_kW'] < baseline['event_peak_kW'],
    }


def summarize(days, extensions):
    result = {}
    for extra in map(str, extensions):
        counts = Counter()
        sums = Counter()
        for day in days:
            if day['status'] != 'analyzed':
                continue
            baseline, role = day['baseline'], day['extensions'][extra]
            counts.update({name: int(value) for name, value in role['comparisons'].items()})
            counts['cells_tested'] += role['cells_tested']
            counts['feasible_cells'] += len(role['feasible_cells_kW'])
            for name in ('event_first', 'post_guarded'):
                metrics = role[name]['metrics']
                counts[name + '_lower_day_peak'] += metrics['day_peak_kW'] < baseline['day_peak_kW']
                counts[name + '_higher_post_energy'] += metrics['post_energy_kWh'] > baseline['post_energy_kWh']
                sums[name + '_evening_reduction_kW_sum'] += baseline['event_peak_kW'] - metrics['event_peak_kW']
                sums[name + '_post_energy_change_kWh'] += metrics['post_energy_kWh'] - baseline['post_energy_kWh']
        result[extra] = dict(counts) | dict(sums)
    return result


def study(protocol, pin):
    parent_protocol = load(PARENT / 'protocol.json')
    accepted = load(PARENT / 'results/study.json')
    binding = load(PARENT / 'source-binding.json')
    raw = inspect_source(parent_protocol, binding)
    calendar, hours, tape = dataset(parent_protocol, read(parent_protocol, raw))
    require(tape == accepted['hour_tape_sha256'] and hours == accepted['counts']['hour_dispositions'],
            'unchanged reconstructed hourly tape and dispositions')
    event = tuple(parent_protocol['event_hours_utc'])
    extensions = parent_protocol['extensions_hours']
    counts = Counter()
    days = []
    total_ev = Q(0)
    for (day, quality, observations), original in zip(calendar, accepted['days'], strict=True):
        require(day == original['day'] and quality == original['quality'], 'unchanged day admission')
        item = {'day': day, 'status': original['status'], 'quality': quality}
        if observations is not None:
            ev = [row[-1] for row in observations]
            gross = [i - e + pv for i, e, pv, _ in observations]
            baseline = summarize_load(gross, event)
            require(encoded(baseline) == encoded(original['baseline'])
                    and sum(ev) == Q(original['recorded_ev_kWh']), 'same metered baseline and service')
            if ev[0] > 0 or ev[-1] > 0:
                status = 'boundary_censored'
            else:
                status = 'analyzed' if any(ev) else 'no_charge'
        else:
            status = 'unavailable'
        require(status == original['status'], 'unchanged calendar status')
        counts[status] += 1
        if status == 'analyzed':
            background = [total - u for total, u in zip(gross, ev, strict=True)]
            item['baseline'] = baseline
            item['recorded_ev_kWh'] = sum(ev)
            item['extensions'] = {}
            total_ev += sum(ev)
            counts['sessions'] += len(windows(ev, 0))
            for extra in extensions:
                role = solve(background, ev, windows(ev, extra), event, baseline)
                prior = original['extensions'][str(extra)]['evening']['metrics']
                role['comparisons'] = consequences(baseline, prior, role)
                item['extensions'][str(extra)] = role
                counts['exact_regions'] += 1
                counts['witnesses'] += 2
        days.append(item)
    return {
        'status': 'PASS', 'version': protocol['version'], 'freeze_sha256': pin,
        'source_hour_tape_sha256': tape, 'parent_study_sha256': protocol['parent_study_sha256'],
        'counts': {'calendar_days': len(days), 'analyzed_ev_kWh': total_ev, **dict(counts)},
        'summary': summarize(days, extensions), 'days': days,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('freeze', 'capture', 'replay'))
    parser.add_argument('--freeze-sha256')
    args = parser.parse_args()
    protocol = load(HERE / 'protocol.json')
    frozen = HERE / 'freeze.json'
    validate_parent(protocol)
    if args.mode == 'freeze':
        require(not (HERE / 'results').exists(), 'freeze before retaining any result')
        with frozen.open('xb') as stream:
            stream.write(encoded({
                'version': protocol['version'],
                'frozen_utc_day': datetime.now(timezone.utc).date().isoformat(),
                'before_first_calculation': True,
                'files_sha256': {name: digest(HERE / name) for name in LOCAL_FILES},
            }))
        print(digest(frozen))
        return
    pin = args.freeze_sha256
    require(pin == digest(frozen), 'externally pinned successor design')
    design = load(frozen)
    require(design['version'] == protocol['version'] and design['before_first_calculation']
            and set(design['files_sha256']) == set(LOCAL_FILES), 'complete frozen design')
    for name, sha in design['files_sha256'].items():
        require(digest(HERE / name) == sha, f'unchanged successor file {name}')
    out = HERE / 'results'
    capture = args.mode == 'capture'
    if capture:
        out.mkdir()

    def retain(name, payload):
        target = out / (name + '.json')
        expected = encoded(payload)
        if capture:
            with target.open('xb') as stream:
                stream.write(expected)
        else:
            require(target.read_bytes() == expected, f'exact replay {name}')

    retain('first-attempt', {'freeze_sha256': pin, 'exclusive': True})
    result = study(protocol, pin)
    retain('study', result)
    print(json.dumps({
        'status': 'PASS', 'counts': result['counts'], 'summary': result['summary'],
        'study_sha256': digest(out / 'study.json'),
    }, sort_keys=True, default=str))


if __name__ == '__main__':
    main()
