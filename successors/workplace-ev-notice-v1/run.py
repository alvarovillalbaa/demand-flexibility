"""Analyze exact aggregate event-power requirements without retaining source rows."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from fractions import Fraction as Q
from hashlib import md5, sha256
from io import StringIO
import json
from pathlib import Path

from capacity import Obligation, peak, require, split

HERE = Path(__file__).resolve().parent
FROZEN = ("README.md", "protocol.json", "source.json", "run.py", "capacity.py", "tests/test_notice.py")
COLS = ("sessionId", "created", "ended", "kwhTotal", "locationId")
WS_PER_KWH = 3_600_000


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, default=str, sort_keys=True, separators=(",", ":")) + "\n").encode()


def read_original(path, descriptor):
    data = path.read_bytes()
    require(len(data) == descriptor["bytes"] and sha256(data).hexdigest() == descriptor["sha256"]
            and md5(data, usedforsecurity=False).hexdigest() == descriptor["md5"], "pinned original CSV")
    with StringIO(data.decode("utf-8-sig"), newline="") as stream:
        parser = csv.DictReader(stream, strict=True)
        require(set(COLS) <= set(parser.fieldnames), "declared session columns")
        return [tuple(row[k] for k in COLS) for row in parser]


def read_archival(path, descriptor):
    data = path.read_bytes()
    require(len(data) == descriptor["bytes"] and sha256(data).hexdigest() == descriptor["sha256"]
            and md5(data, usedforsecurity=False).hexdigest() == descriptor["etag_md5"], "pinned archival TSV")
    with StringIO(data.decode("utf-8-sig"), newline="") as stream:
        rows = csv.reader(stream, delimiter="\t", strict=True)
        header = next(rows)
        indexes = [header.index(name) for name in COLS]
        return [tuple(row[i] for i in indexes) for row in rows]


def seconds(dt):
    require(dt.tzinfo is None and not dt.microsecond, "whole-second printed clock labels")
    return dt.hour * 3600 + dt.minute * 60 + dt.second


def cohort(records, minimum_rate, event):
    counts = Counter()
    identifiers = Counter(row[0] for row in records)
    days = defaultdict(list)
    for key, origin, end, kwh, site in records:
        if not key or identifiers[key] > 1:
            counts["missing_or_duplicate_session_identity"] += 1
            continue
        try:
            start, stop = (datetime.fromisoformat(t) for t in (origin, end))
            exact = Q(kwh) * WS_PER_KWH
            require(site and exact >= 0 and exact.denominator == 1, "whole positive unit and site")
            start_s, end_s = seconds(start), seconds(stop)
        except (ValueError, ZeroDivisionError):
            counts["invalid_field"] += 1
            continue
        if start >= stop:
            counts["nonpositive_duration"] += 1
        elif start.date() != stop.date():
            counts["cross_date"] += 1
        elif exact == 0:
            counts["zero_energy"] += 1
        elif exact > minimum_rate * (end_s - start_s):
            counts["needs_more_than_common_cap"] += 1
        elif start_s >= event[1] or end_s <= event[0]:
            counts["common_cap_no_event_overlap"] += 1
        else:
            counts["common_cap_event_overlap"] += 1
            days[site, start.date()].append(Obligation(start_s, end_s, int(exact)))
    require(sum(counts.values()) == len(records), "complete mutually exclusive source dispositions")
    return days, dict(counts)


def quantile(values, numerator, denominator):
    return sorted(values)[(len(values) * numerator + denominator - 1) // denominator - 1]


def describe(cases, duration):
    ceilings = [cap for _, cap in cases]
    return {"zero_peak_site_days": ceilings.count(0), "positive_peak_site_days": len(cases) - ceilings.count(0),
            "p50_peak_ceiling_W": quantile(ceilings, 1, 2), "p90_peak_ceiling_W": quantile(ceilings, 9, 10),
            "max_peak_ceiling_W": max(ceilings),
            "sum_minimum_event_kWh": Q(sum(energy for energy, _ in cases), WS_PER_KWH),
            "peak_strictly_exceeds_event_mean_site_days": sum(cap and (cap - 1) * duration >= energy
                                                              for energy, cap in cases if cap)}


def evaluate(days, event, rate):
    precharged, adverse = [], []
    for rows in days.values():
        left, right = zip(*(split(row, event, rate) for row in rows), strict=True)
        best = peak(left, event, rate)
        robust = peak(right, event, rate)
        require(best[0] <= robust[0] and best[1] <= robust[1], "monotone in remaining work")
        precharged.append(best)
        adverse.append(robust)
    diffs = [b[1] - a[1] for a, b in zip(precharged, adverse, strict=True)]
    duration = event[1] - event[0]
    return {"greatest_precharge": describe(precharged, duration),
            "all_admissible_start_states": describe(adverse, duration),
            "paired": {"positive_robust_minus_precharge_ceiling_count": sum(x > 0 for x in diffs),
                       "p50_difference_in_ceilings_W": quantile(diffs, 1, 2),
                       "p90_difference_in_ceilings_W": quantile(diffs, 9, 10),
                       "max_difference_in_ceilings_W": max(diffs)}}


def study(plan, source, pin, csv_path, tsv_path):
    original = read_original(csv_path, source["original_csv"])
    archival = read_archival(tsv_path, source["archival_tsv"])
    require(len(original) == len(archival) == source["source_rows"], "registered whole release roster")
    # CSV serialization can quote type-equivalent decimal quantities differently.
    normalize = lambda r: (r[0], datetime.fromisoformat(r[1]), datetime.fromisoformat(r[2]), Q(r[3]), r[4])
    require([normalize(r) for r in original] == [normalize(r) for r in archival],
            "agreement on analysis fields across the two official representations")
    rate_cards, event = plan["rates_W"], plan["event_seconds"]
    days, counts = cohort(original, min(rate_cards), event)
    require(days, "nonempty common event support")
    by_rate = {str(r): evaluate(days, event, r) for r in rate_cards}
    checked = sum(row[state]["positive_peak_site_days"] for row in by_rate.values()
                  for state in ("greatest_precharge", "all_admissible_start_states"))
    return {"status": "PASS", "version": plan["version"], "freeze_sha256": pin,
            "common_site_days": len(days), "source_rows": len(original), "cohort_counts": counts,
            "summaries": by_rate, "positive_watt_brackets": checked,
            "zero_peak_certificates": len(rate_cards) * 2 * len(days) - checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "capture", "replay"))
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--tsv", type=Path)
    args = parser.parse_args()
    plan = load(HERE / "protocol.json")
    source = load(HERE / "source.json")
    freeze = HERE / "freeze.json"
    payload = {"version": plan["version"], "before_first_capacity_calculation": True,
               "files_sha256": {name: digest(HERE / name) for name in FROZEN}}
    if args.action == "freeze":
        with freeze.open("xb") as out:
            out.write(encoded(payload))
        print(digest(freeze))
        return
    pin = args.freeze_sha256
    require(digest(freeze) == pin and load(freeze) == payload, "externally pinned capacity experiment")
    require(args.csv is not None and args.tsv is not None, "provide the pinned CSV and TSV inputs")
    out = HERE / "results"
    capture = args.action == "capture"
    if capture:
        out.mkdir()

    def retain(name, data):
        target, body = out / f"{name}.json", encoded(data)
        if capture:
            with target.open("xb") as writer:
                writer.write(body)
        else:
            require(target.read_bytes() == body, f"exact replay {name}")

    retain("first-attempt", {"freeze_sha256": pin, "exclusive": True})
    result = study(plan, source, pin, args.csv, args.tsv)
    retain("study", result)
    print(json.dumps({"status": "PASS", "site_days": result["common_site_days"],
                      "study_sha256": digest(out / "study.json")}))


if __name__ == "__main__":
    main()
