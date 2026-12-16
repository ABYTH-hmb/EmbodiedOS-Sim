"""Wait for the first joint stale trial to release its scene, then run the reviewed recovery chain."""
import fcntl
import json
from datetime import datetime
from pathlib import Path
import subprocess
import sys

work=Path(__file__).resolve().parent
state=work/"scope-recovery-queue.json"
trial=work.parent/"D2-diag-stale-opt12-cycles-r1"
lock=(work/"scope-recovery-queue.lock").open("a")
fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)

def mark(phase, **fields):
    temp=state.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(phase=phase,updated=datetime.now().astimezone().isoformat(),**fields),indent=2))
    temp.replace(state)

if not (trial/"approved-scope-resource-wait.json").exists():
    raise ValueError("No live failed assignment evidence")
mark("waiting_for_original_result",original=trial.name,workflow=json.loads((trial/"approved-scope-resource-wait.json").read_text())["workflow"])
with (work/"after-idle-joint-stale.lock").open("a") as incumbent:
    fcntl.flock(incumbent,fcntl.LOCK_EX)
    prior=json.loads((work/"after-idle-joint-stale.json").read_text())
if prior["phase"]=="verified":
    mark("original_chain_advanced")
    sys.exit(0)
if prior["phase"]!="needs_review" or prior["trial"]!=trial.name:
    mark("requires_review",prior=prior["phase"])
    sys.exit(1)
for stage,args in [("after_idle_joint_stale",["--scope-retest"]),("after_joint_stale_slots",[]),("after_capacity_candidate",[])]:
    logfile=work/(stage+"-scope-recovery-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".log")
    with logfile.open("x") as log:
        child=subprocess.Popen([sys.executable,"-Bu",str(work/(stage+".py")),*args],stdout=log,stderr=subprocess.STDOUT)
        mark("running",stage=stage,pid=child.pid,log=logfile.name)
        rc=child.wait()
        if rc:
            mark("requires_review",stage=stage,returncode=rc,log=logfile.name)
            raise SystemExit(rc)
mark("finished")
