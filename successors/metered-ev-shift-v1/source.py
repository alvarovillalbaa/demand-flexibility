"""Bind the producer archive and unpack the four measured feeder registers."""

from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from fractions import Fraction as Q
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[2]
HOUR = timedelta(hours=1)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def encoded(data):
    return (json.dumps(data,sort_keys=True,separators=(',',':'),default=str)+'\n').encode()


def limit_dates(p):
    return [datetime.fromisoformat(p[k]).replace(tzinfo=timezone.utc)
            for k in ('first_day_utc','last_day_exclusive_utc')]


def fields(p):
    return [p['site']+'_'+name for name in p['source_feeds']]


def inspect_source(p,binding):
    producer = WORKSPACE/binding['producer_stage']
    pin = producer/'freeze.json'
    require(digest(pin) == binding['producer_freeze_sha256'] and
            load(pin)['version'] == binding['producer_version'], 'frozen producer version')
    path = producer/'acquisition.json'
    require(digest(path) == binding['acquisition_sha256'], 'same producer acquisition')
    acquisition = load(path)
    require(acquisition['index'] == binding['release'] and acquisition['license'] == binding['license'],
            'same release and reuse license')
    bodies = {}
    for k in ('hourly','metadata'):
        item = acquisition['bodies'][k]
        path = producer/item['path']
        require(digest(path) == item['sha256'] == binding[f'{k}_sha256'] and
                path.stat().st_size == item['bytes'], f'unchanged producer body {k}')
        bodies[k] = path
    metadata = load(bodies['metadata'])
    require(metadata['version'] == p['dataset_version'] and
            any(x['id'] == binding['license'] for x in metadata['licenses']), 'authoritative package metadata')
    schema = {row['name']:row for row in metadata['schemas']['60min']['fields']}
    require(all(schema[name]['unit'] == 'kWh' for name in fields(p)), 'documented kWh for all four feeds')
    candidates = {
        name.removesuffix('_ev') for name in schema if name.endswith('_ev') and '_residential' in name
        and all(name.removesuffix('_ev')+'_'+k in schema for k in p['source_feeds'])
    }
    require(candidates == {p['site']}, 'complete residential four-feed cohort')
    return bodies['hourly']


def read(p, path):
    start, end = limit_dates(p)
    feeds = fields(p)
    keep = {}
    prior = None
    with path.open(newline='', encoding='utf-8-sig') as stream:
        file = csv.DictReader(stream)
        require({'utc_timestamp','interpolated',*feeds} <= set(file.fieldnames) and
                len(set(file.fieldnames)) == len(file.fieldnames), 'exact header')
        for row in file:
            dt = datetime.fromisoformat(row['utc_timestamp'])
            require(dt.utcoffset() == timedelta(0) and (dt.minute,dt.second,dt.microsecond) == (0,0,0) and
                    (prior is None or dt > prior), 'unique increasing UTC hour labels')
            prior = dt
            if start-HOUR <= dt < end:
                tags = set(re.findall(r'[a-z0-9_]+',row['interpolated'].casefold()))
                keep[dt] = tuple(Q(row[name]) if row[name].strip() else None for name in feeds), tags
    return keep


def reading(rows, when, columns):
    left, right = rows.get(when-HOUR), rows.get(when)
    if left is None or right is None:
        return 'absent_hour', None
    if None in (*left[0],*right[0]):
        return 'missing_counter', None
    if any(name.casefold() in left[1] or name.casefold() in right[1] for name in columns):
        return 'marked_interpolation', None
    measures = tuple(b-a for a,b in zip(left[0],right[0],strict=True))
    if any(x < 0 for x in measures):
        return 'decreasing_counter', None
    imp, out, pv, ev = measures
    if imp-out+pv-ev < 0:
        return 'negative_background', None
    return 'available', measures


def dataset(p, rows):
    start,end = limit_dates(p)
    columns = fields(p)
    days = []
    tape = sha256()
    hours = Counter()
    for day_index in range((end-start).days):
        midnight = start+timedelta(days=day_index)
        daily, reasons = [], Counter()
        for h in range(24):
            when = midnight+h*HOUR
            reason, increments = reading(rows,when,columns)
            reasons[reason] += 1
            daily.append(increments)
            tape.update(encoded([when.isoformat(),reason,increments]))
        hours.update(reasons)
        days.append((midnight.date().isoformat(),dict(reasons),daily if None not in daily else None))
    return days, dict(hours), tape.hexdigest()
