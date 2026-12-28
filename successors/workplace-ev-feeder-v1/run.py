"""Run the coupled workplace EV charging study with pinned public inputs."""

import argparse
from collections import Counter
from datetime import datetime
from fractions import Fraction as Q
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

from feeder import Day, tradeoff


HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
PARENT = HERE.parent / "workplace-ev-notice-v1"
RECEIPT = OWNER / "docs/results/2026/11-25/workplace-ev-notice-verification.json"
FROZEN = ("README.md", "protocol.json", "feeder.py", "run.py", "tests/test_feeder.py")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def encode(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), default=str) + "\n").encode()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def upstream(plan):
    require(digest(RECEIPT) == plan["parent_receipt_sha256"], "accepted notice receipt")
    receipt = load(RECEIPT)
    require(receipt["status"] == "PASS", "accepted notice study")
    for f, pin in receipt["artifacts_sha256"].items():
        require(digest(OWNER / f) == pin, f"unchanged parent evidence {f}")
    for f, pin in load(PARENT / "freeze.json")["files_sha256"].items():
        require(digest(PARENT / f) == pin, f"unchanged parent method {f}")
    prior = load(PARENT / "protocol.json")
    require(plan["rates_W"] == prior["rates_W"] and plan["event_seconds"] == prior["event_seconds"],
            "identical rate and event comparison cards")
    spec = importlib.util.spec_from_file_location("frozen_notice", PARENT / "run.py")
    parent = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(PARENT))
    try:
        spec.loader.exec_module(parent)
        from capacity import Network
    finally:
        sys.path.pop(0)
    return parent, Network, load(PARENT / "source.json"), load(PARENT / "results/study.json")


def windows(plan, parent, source, accepted, csv_path, tsv_path):
    csv = parent.read_original(csv_path, source["original_csv"])
    tsv = parent.read_archival(tsv_path, source["archival_tsv"])
    def normalize(rows):
        return [(key, datetime.fromisoformat(a), datetime.fromisoformat(b), Q(kwh), site)
                for key, a, b, kwh, site in rows]

    require(len(csv) == len(tsv) == accepted["source_rows"] == source["source_rows"]
            and normalize(csv) == normalize(tsv), "two admitted publisher representations")
    rates, event = plan["rates_W"], plan["event_seconds"]
    previous, counts = parent.cohort(csv, min(rates), event)
    all_days, expanded = parent.cohort(csv, min(rates), (0, 86400))
    require(len(previous) == accepted["common_site_days"] and counts == accepted["cohort_counts"]
            and expanded["common_cap_event_overlap"] == counts["common_cap_event_overlap"]
            + counts["common_cap_no_event_overlap"], "same release and screened event roster")
    selected = [all_days[k] for k in previous]
    require(all([j for j in all_days[k] if max(j.start, event[0]) < min(j.end, event[1])] == rows
                for k, rows in previous.items()), "unchanged overlapping sessions")
    return selected, counts


def describe(values, quantile):
    return {"rows": len(values), "zero": values.count(0), "p50_W": quantile(values, 1, 2),
            "p90_W": quantile(values, 9, 10), "maximum_W": max(values)}


def evaluate(plan, selected, rate, network, parent, prior):
    audit = Counter()
    records = []
    for jobs in selected:
        day = Day(jobs, plan["event_seconds"], rate, network, plan["audit_max_jobs"])
        records.append(tradeoff(day, Q(plan["outside_headroom"])))
        audit.update(day.counts)
        audit["programs"] += 1
    quantile = parent.quantile
    keys = ("reference_W", "free_outside_event_W", "reference_outside_event_W", "headroom_outside_event_W")
    curves = {k: describe([v[k] for v in records], quantile) for k in keys}
    earlier = prior["summaries"][str(rate)]["greatest_precharge"]
    a = curves["free_outside_event_W"]
    require((a["zero"], a["p50_W"], a["p90_W"], a["maximum_W"]) ==
            tuple(earlier[k] for k in ("zero_peak_site_days", "p50_peak_ceiling_W", "p90_peak_ceiling_W",
                                       "max_peak_ceiling_W")), "uncoupled peak distribution reconciles to parent")
    gaps = {k: describe([v[k] - v["free_outside_event_W"] for v in records], quantile) for k in keys[2:]}
    zero_days = [v for v in records if v["required_outside_for_zero_W"] is not None]
    needed = [v["required_outside_for_zero_W"] for v in zero_days]
    added = [max(0, v["required_outside_for_zero_W"] - v["reference_W"]) for v in zero_days]
    return {"minimum_caps": curves, "event_penalty_from_shared_outside_cap": gaps,
            "zero_event": {"impossible_even_without_outside_competition": len(records) - len(zero_days),
                           "outside_cap_needed": describe(needed, quantile),
                           "additional_outside_headroom_needed": describe(added, quantile)},
            "certificates": dict(audit)}


def study(plan, pin, parents, csv, tsv):
    parent, network, source, accepted = parents
    selected, counts = windows(plan, parent, source, accepted, csv, tsv)
    rate_results = {str(rate): evaluate(plan, selected, rate, network, parent, accepted)
                    for rate in plan["rates_W"]}
    cohort = {"source_rows": source["source_rows"], "days": len(selected),
              "all_admitted_sessions_on_these_days": sum(map(len, selected)),
              "overlapping_sessions": counts["common_cap_event_overlap"],
              "nonoverlapping_sessions_on_these_days": sum(map(len, selected)) - counts["common_cap_event_overlap"],
              "source_dispositions": counts}
    return {"status": "PASS", "version": plan["version"], "freeze_sha256": pin,
            "cohort": cohort, "by_rate": rate_results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--tsv", type=Path)
    args = cli.parse_args()
    plan = load(HERE / "protocol.json")
    parents = upstream(plan)
    freeze = HERE / "freeze.json"
    payload = {"version": plan["version"], "before_first_shared_cap_calculation": True,
               "files_sha256": {name: digest(HERE / name) for name in FROZEN}}
    if args.action == "freeze":
        with freeze.open("xb") as stream:
            stream.write(encode(payload))
        print(digest(freeze))
        return
    pin = args.freeze_sha256
    require(digest(freeze) == pin and load(freeze) == payload, "external pin and unchanged study")
    require(args.csv is not None and args.tsv is not None, "provide original and archival data")
    out = HERE / "results"
    if args.action == "capture":
        out.mkdir()

    def retain(name, value):
        path = out / name
        body = encode(value)
        if args.action == "capture":
            with path.open("xb") as stream:
                stream.write(body)
        else:
            require(path.read_bytes() == body, f"byte-identical replay {name}")

    retain("first-attempt.json", {"freeze_sha256": pin, "exclusive": True})
    value = study(plan, pin, parents, args.csv, args.tsv)
    retain("study.json", value)
    print(json.dumps({"status": "PASS", "cohort": value["cohort"], "study_sha256": digest(out / "study.json")}))


if __name__ == "__main__":
    main()
