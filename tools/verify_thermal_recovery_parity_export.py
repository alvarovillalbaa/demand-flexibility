"""Verify the recovery parity study from both pinned repository owners."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, WRAPPER, bind_study, need, sha

ROOT = OWNER.parent
STUDY = OWNER / "successors/thermal-recovery-parity-v1"
RECEIPT = OWNER / "docs/results/2026/12-02/thermal-recovery-energy-verification.json"


def check(stage, freeze_pin, study_pin, action, runtime):
    entry = str((STUDY / "run_parity.py").relative_to(ROOT))
    cmd = [runtime,"-I","-S","-B","-c",WRAPPER,str(ROOT),entry,action,
           "--freeze-sha256",freeze_pin,"--study-sha256",study_pin]
    outcome = subprocess.run(cmd,cwd=stage,text=True,capture_output=True,timeout=600)
    need(outcome.returncode==0,outcome.stderr)
    if action=="audit":
        audit = json.loads(outcome.stdout)
        need(audit["status"]=="PASS" and audit["study_sha256"]==study_pin,"same independent audit")
        kind,index = "study",-1
    else:
        need(outcome.stdout.strip()==study_pin,"byte-identical recovery parity replay")
        audit = None
        kind,index = "freeze",-3
    cmd[index] = "0"*64
    bad = subprocess.run(cmd,cwd=stage,text=True,capture_output=True,timeout=30)
    need(bad.returncode!=0 and "pinned" in bad.stderr,"incorrect pin refused")
    print(f"Gitless recovery parity {action} passed",file=sys.stderr,flush=True)
    return audit,f"wrong {kind} pin rejected"


def verify(freeze_pin, study_pin, runtimes):
    method = json.loads((STUDY / "freeze.json").read_bytes())
    pin = method["energy_receipt_sha256"]
    need(sha(RECEIPT)==pin,"pinned energy study receipt")
    files = {ROOT / p:h for p,h in json.loads(RECEIPT.read_bytes())["files_sha256_relative_to_workspace"].items()}
    files[RECEIPT] = pin
    tool = Path(__file__).resolve()
    files[tool] = sha(tool)
    bind_study(files,STUDY,freeze_pin,study_pin)
    owners = {"demand-flexibility","thermal-efficiency"}
    for path,expected in files.items():
        need(path.resolve()==path and path.is_relative_to(ROOT) and path.relative_to(ROOT).parts[0] in owners
             and ".git" not in path.relative_to(ROOT).parts and sha(path)==expected,"confined checked input")
    size = sum(path.stat().st_size for path in files)
    need(size<=6*1024**2,"bounded hardlinked input stage")

    with TemporaryDirectory(prefix="en05-thermal-recovery-parity-",dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src,expected in files.items():
            path = stage/src.relative_to(ROOT)
            path.parent.mkdir(parents=True,exist_ok=True)
            os.link(src,path)
            need(sha(path)==expected,"pinned staged payload")
        need({p.name for p in stage.iterdir()}==owners and not any(stage.rglob(".git")),"both Gitless source owners")
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = {action:pool.submit(check,stage,freeze_pin,study_pin,action,runtime)
                     for action,runtime in runtimes.items()}
            results = {action:task.result() for action,task in tasks.items()}
    need(not stage.exists() and all(sha(src)==h for src,h in files.items()),"removed stage and retained inputs")
    return {"status":"PASS","freeze_sha256":freeze_pin,"study_sha256":study_pin,
            "byte_identical_replay":True,"independent_audit":results["audit"][0],
            "wrong_pin_controls":{k:v[1] for k,v in results.items()},
            "source_files":len(files),"logical_source_bytes":size,"payload_bytes_copied":0,
            "gitless":True,"temporary_export_removed":True,"staged_owners":sorted(owners),
            "denial_probes_per_process":5,"files_sha256_relative_to_workspace":{str(p.relative_to(ROOT)):h for p,h in files.items()},
            "runtimes":{k:subprocess.check_output([p,"--version"],text=True).strip() for k,p in runtimes.items()}}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--freeze-sha256",required=True)
    cli.add_argument("--study-sha256",required=True)
    cli.add_argument("--replay-python",required=True)
    cli.add_argument("--audit-python",default=sys.executable)
    args = cli.parse_args()
    print(json.dumps(verify(args.freeze_sha256,args.study_sha256,
                            {"replay":args.replay_python,"audit":args.audit_python}),sort_keys=True,indent=2))
