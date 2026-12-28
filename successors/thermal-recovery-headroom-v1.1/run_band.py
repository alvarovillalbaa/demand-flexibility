"""Recompute robust headroom under the archived recovery stock tolerance."""

import argparse
from fractions import Fraction as Q
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OWNER = HERE.parents[1]
ROOT = OWNER.parent
PARENT = HERE.with_name("thermal-recovery-headroom-v1")
RECEIPT = OWNER/"docs/results/2026/12-02/thermal-recovery-headroom-exact-verification.json"
FREEZE = HERE/"freeze.json"
OUT = HERE/"results"
FILES = ("protocol.json","README.md","run_band.py","audit_band.py")

sys.path.insert(0,str(PARENT))
import run_headroom as previous
from run_headroom import claim, encode, evaluate_stock, file_hash, load, require, round_stock, setup


def bind():
    plan = load(HERE/"protocol.json")
    pin = plan["exact_target_receipt_sha256"]
    require(file_hash(RECEIPT)==pin,"pinned exact-target study receipt")
    proof = load(RECEIPT)
    require(proof["status"]==proof["independent_audit"]["status"]=="PASS" and proof["byte_identical_replay"]
            and all(file_hash(ROOT/p)==h for p,h in proof["files_sha256_relative_to_workspace"].items()),
            "same verified plant and first outcome")
    prior,refs,_,method = previous.bind()
    path = PARENT/"results/study.json"
    require(file_hash(path)==proof["study_sha256"] and file_hash(PARENT/"freeze.json")==proof["freeze_sha256"]
            and load(PARENT/"freeze.json")==method,"pinned first headroom method and outcome")
    freeze = {"study":plan["study"],"exact_target_receipt_sha256":pin,
              "files_sha256":{p:file_hash(HERE/p) for p in FILES}}
    return prior|plan,refs,load(path),freeze


class BandRecovery(previous.Recovery):
    def __init__(self,rows,baseline,store,opening,terminal):
        super().__init__(rows,baseline,store,opening,terminal[1])
        self.target = terminal[0]

    def dispatch(self,table,locks,count):
        lower,amounts = table
        left = count
        states = [self.opening]
        for i in range(self.n):
            loss = i in locks
            left -= loss
            start = states[-1]*self.store.retention
            end = max(start+self.minimum[i],lower[i+1][left])
            require(left>=0 and end<=min(start+amounts[loss][i],self.upper[i+1]),"causal transition into viability band")
            states.append(end)
        require(self.target<=states[-1]<=self.upper[-1],"terminal tolerance attained")
        return evaluate_stock(self.rows,self.store,states)


def compute(plan,refs,old,marker):
    source,archive = (load(refs[k],exact=True) for k in ("EN-04","EN-05"))
    end,stop = (source["protocol"][k] for k in ("event_end_hour","recovery_end_hour"))
    epsilon = Q(source["protocol"]["tolerances"][plan["terminal_tolerance_field"]])
    require(epsilon==Q("0.000001"),"registered terminal stock tolerance")
    programs = {(p["scenario_id"],p["arm_id"]):p for p in archive["programs"]}
    results = {}
    for case in source["cases"]:
        tag = case["scenario_id"]
        store,rows,base,treat = setup(case,{a:programs[tag,a] for a in ("baseline","treatment")})
        baseline = [x["electrical_kw"] for x in base[end:stop]]
        raw = base[stop-1]["store_kwh"]
        terminal = max(Q(0),raw-epsilon),min(store.capacity,raw+epsilon)
        start = round_stock(treat[end-1]["store_kwh"])
        model = BandRecovery(rows[end:stop],baseline,store,start,terminal)
        old_cases = old["scenarios"][tag]["cases"]
        old_model = previous.Recovery(rows[end:stop],baseline,store,start,round_stock(raw))
        vanilla = Q(old_cases[0]["minimum_peak_kW"])
        cases = []
        for count,prior in zip(plan["loss_budgets_hours"],old_cases,strict=True):
            cap,cert,table = model.inverse(count,plan["maximum_affine_cuts_per_inverse"])
            witnesses = []
            if cap is not None and count in plan["plant_witness_budgets_hours"]:
                tapes = sorted({tuple(range(count)),tuple(range(model.n-count,model.n)),
                                tuple(cert.get("locked_hours",[]))})
                for tape in tapes:
                    witnesses.append({"lock_hours":tape,"path":model.dispatch(table,set(tape),count)})
            require(prior["minimum_peak_kW"] is None or (cap is not None and cap<=Q(prior["minimum_peak_kW"])),
                    "the tolerance includes the earlier exact target")
            cases.append({"allowed_locked_hours":count,"minimum_peak_kW":cap,
                          "certificate":cert,"plant_witnesses":witnesses})
        exact_cut = old_cases[2]["certificate"]
        deficit = None if old_cases[2]["minimum_peak_kW"] is not None else -old_model.slack(old_model.ceiling,exact_cut)
        results[tag] = {"cases":cases,"plant_peak_kW":model.ceiling,
                        "accepted_terminal_band_kWh_th":terminal,
                        "first_capture_two_lock_shortfall_kWh_th":deficit,
                        "guaranteed_hours_by_extra_W":{
                            str(x):max(c["allowed_locked_hours"] for c in cases if c["minimum_peak_kW"] is not None
                                       and c["minimum_peak_kW"]<=vanilla+Q(x,1000)) for x in plan["extra_cap_W"]}}
        print(f"Finished {tag}",file=sys.stderr,flush=True)
    return marker | {"event_end_hour":end,"recovery_end_hour":stop,"scenarios":results,
                     "terminal_tolerance_kWh_th":epsilon,"common_guaranteed_hours_by_extra_W":{
                         str(x):min(v["guaranteed_hours_by_extra_W"][str(x)] for v in results.values())
                         for x in plan["extra_cap_W"]}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("seal","capture","replay","audit"))
    cli.add_argument("--freeze-sha256")
    cli.add_argument("--study-sha256")
    args = cli.parse_args()
    plan,refs,old,freeze = bind()
    if args.action=="seal":
        require(not OUT.exists(),"fresh tolerance-band study")
        claim(FREEZE,freeze)
        print(file_hash(FREEZE))
        return
    require(file_hash(FREEZE)==args.freeze_sha256 and load(FREEZE)==freeze,"pinned tolerance-band method")
    marker = {"study":plan["study"],"freeze_sha256":args.freeze_sha256}
    first,study = OUT/"first-attempt.json",OUT/"study.json"
    if args.action=="capture":
        OUT.mkdir()
        claim(first,marker)
    else:
        require(load(first)==marker and file_hash(study)==args.study_sha256,"pinned first tolerance-band result")
    if args.action=="audit":
        from audit_band import audit
        checked = audit(plan,refs,old,load(study),marker)
        sys.stdout.buffer.write(encode(checked | {"study_sha256":args.study_sha256}))
        return
    result = compute(plan,refs,old,marker)
    if args.action=="capture":
        claim(study,result)
    else:
        require(study.read_bytes()==encode(result),"byte-identical tolerance-band replay")
    print(file_hash(study))


if __name__=="__main__":
    main()
