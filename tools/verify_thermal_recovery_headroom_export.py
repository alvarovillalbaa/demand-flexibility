"""Reproduce the headroom-withdrawal study using exact cross-owner inputs."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_rescue_clock_export import OWNER, WRAPPER, bind_study, need, sha

ROOT = OWNER.parent
STUDY = OWNER/"successors/thermal-recovery-headroom-v1"
RECEIPT = OWNER/"docs/results/2026/12-02/thermal-recovery-parity-verification.json"


def verify(freeze_pin,study_pin,runtimes):
    method = json.loads((STUDY/"freeze.json").read_bytes())
    pin = method["parity_receipt_sha256"]
    need(sha(RECEIPT)==pin,"pinned parity receipt")
    files = {ROOT/p:h for p,h in json.loads(RECEIPT.read_bytes())["files_sha256_relative_to_workspace"].items()}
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
    with TemporaryDirectory(prefix="en05-thermal-headroom-",dir="/private/tmp") as tmp:
        stage = Path(tmp)
        for src,expected in files.items():
            path = stage/src.relative_to(ROOT)
            path.parent.mkdir(parents=True,exist_ok=True)
            os.link(src,path)
            need(sha(path)==expected,"pinned staged payload")
        need({p.name for p in stage.iterdir()}==owners and not any(stage.rglob(".git")),"both Gitless source owners")
        entry = str((STUDY/"run_headroom.py").relative_to(ROOT))

        def verify_action(action,runtime):
            cmd = [runtime,"-I","-S","-B","-c",WRAPPER,str(ROOT),entry,action,
                   "--freeze-sha256",freeze_pin,"--study-sha256",study_pin]
            got = subprocess.run(cmd,cwd=stage,text=True,capture_output=True,timeout=600)
            need(got.returncode==0,got.stderr)
            if action=="audit":
                independent=json.loads(got.stdout)
                need(independent["status"]=="PASS" and independent["study_sha256"]==study_pin,
                     "same independent proof")
                index,kind = -1,"study"
            else:
                need(got.stdout.strip()==study_pin,"byte-identical headroom replay")
                independent = None
                index,kind = -3,"freeze"
            cmd[index] = "0"*64
            bad = subprocess.run(cmd,cwd=stage,text=True,capture_output=True,timeout=30)
            need(bad.returncode!=0 and "pinned" in bad.stderr,"incorrect pin refused")
            return action,independent,f"wrong {kind} pin rejected"

        audit,controls = None,{}
        with ThreadPoolExecutor(max_workers=2) as pool:
            tasks = [pool.submit(verify_action,action,runtime) for action,runtime in runtimes.items()]
            for task in as_completed(tasks):
                action,independent,refusal = task.result()
                if independent is not None:
                    audit = independent
                controls[action] = refusal
                print(f"Gitless recovery headroom {action} passed",file=sys.stderr,flush=True)
    need(audit is not None and not stage.exists() and all(sha(src)==h for src,h in files.items()),
         "removed stage and retained inputs")
    return {"status":"PASS","freeze_sha256":freeze_pin,"study_sha256":study_pin,
            "byte_identical_replay":True,"independent_audit":audit,"wrong_pin_controls":controls,
            "source_files":len(files),"logical_source_bytes":size,"payload_bytes_copied":0,"gitless":True,
            "temporary_export_removed":True,"staged_owners":sorted(owners),"denial_probes_per_process":5,
            "files_sha256_relative_to_workspace":{str(p.relative_to(ROOT)):h for p,h in files.items()},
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
