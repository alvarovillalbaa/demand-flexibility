"""Verify event-plus-recovery parity as a separate post-capture analysis."""

import argparse
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

STUDY = Path(__file__).resolve().parents[1] / "successors/thermal-recovery-parity-v1"
sys.path.insert(0,str(STUDY))

from run_parity import bind, encode, file_hash, inverse, load, require, round_stock, setup
from audit_parity import verify_threshold
from audit_recovery import freeze_stock, literal_hours, replay_full


def compute(study_pin):
    source_path = STUDY / "results/study.json"
    require(file_hash(source_path)==study_pin,"pinned first parity outcome")
    plan,refs,parent,method = bind()
    freeze_path = STUDY / "freeze.json"
    require(load(freeze_path)==method and load(source_path)["freeze_sha256"]==file_hash(freeze_path),
            "same frozen parity method")
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    plain = load(refs["EN-04"])
    stages = ("event_start_hour","event_end_hour","recovery_end_hour")
    begin,end,stop = (source["protocol"][k] for k in stages)
    keys = {(r["scenario_id"],r["arm_id"]):r for r in archive["programs"]}
    original = {c["scenario_id"]:c for c in plain["cases"]}
    counts = Counter()
    results = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        row = parent["scenarios"][tag]
        store,rows,baseline,treated = setup(case,{a:keys[tag,a] for a in ("baseline","treatment")})
        start,target = round_stock(treated[end-1]["store_kwh"]),round_stock(baseline[stop-1]["store_kwh"])
        event = sum(t["electrical_kw"] for t in treated[begin:end])-sum(b["electrical_kw"] for b in baseline[begin:end])
        budget = Q(row["baseline_recovery_kWh"])-event
        threshold = json.loads(encode(inverse(plan,rows[end:stop],store,start,target,budget,row)))

        # Reconstruct the model and event electricity through the literal readers.
        check_store,check_rows = literal_hours(case)
        reference = sum(Q(b["electrical_kw"]) for b in baseline[end:stop])
        logged_event = sum(Q(t["electrical_kw"])-Q(b["electrical_kw"])
                           for t,b in zip(treated[begin:end],baseline[begin:end],strict=True))
        require(event==logged_event and budget==reference-logged_event,"exact event-window budget")
        witness = verify_threshold(plan,check_rows[end:stop],check_store,
                                   freeze_stock(treated[end-1]["store_kwh"]),
                                   freeze_stock(baseline[stop-1]["store_kwh"]),budget,row,threshold,counts)
        base_program,treat_program,_ = original[tag]["programs"]
        replay_full(original[tag],check_rows,treat_program,base_program,witness,end,stop,plain["protocol"]["tolerances"])
        counts["trajectories_verified"] += 1
        results[tag] = {"event_electricity_difference_kWh":event,
                        "event_and_recovery_difference_at_minimum_kWh":[Q(x)+event for x in row["arms"]["1"]["signed_recovery_kWh"]],
                        "threshold":threshold}
    return {"phase":"post_capture_event_plus_recovery","first_study_sha256":study_pin,
            "event_start_hour":begin,"event_end_hour":end,"recovery_end_hour":stop,"scenarios":results,
            "independent_audit":{"status":"PASS",**counts}}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--study-sha256",required=True)
    sys.stdout.buffer.write(encode(compute(cli.parse_args().study_sha256)))
