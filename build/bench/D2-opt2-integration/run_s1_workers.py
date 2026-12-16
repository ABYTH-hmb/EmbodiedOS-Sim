"""Continue preregistered blocks of five candidate and travel-posture calls for each group."""
import argparse
from datetime import datetime
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
def read(path):return json.loads(path.read_text())
def mark(phase,**detail):
    p=w/"s1-workers-state.json"
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(phase=phase,observed=datetime.now().astimezone().isoformat(),**detail),indent=2)+"\n");tmp.replace(p)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--first",type=int,default=1)
parser.add_argument("--last",type=int,default=6)
args=parser.parse_args()
assert 1<=args.first<=args.last<=6
with (w/"s1-workers.lock").open("a") as owner:
    fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
    mark("waiting_for_first_chain_terminal",first=args.first,last=args.last)
    first_chain=w.parent/"D2-formal-chain-idle-opt2-feedback-r1"
    while not (first_chain/"chain-result.json").is_file() or not (first_chain/"exp_a/scene-release.json").is_file():
        time.sleep(5)
    assert read(first_chain/"exp_a/scene-release.json")["guest_released"]
    control=read(w/"matched-storage-state.json")
    assert control["phase"]=="verified"
    pair=read(w.parent/control["trial"]/"paired-geometry-storage.json")
    assert pair["matched"]
    spec={}
    try:
        for spec in read(w/"s1-workers-order.json")["blocks"]:
            if not args.first<=spec["block"]<=args.last: continue
            supplements=w/"s1-workers-continuations.json"
            if supplements.is_file():
                extension=read(supplements)
                assert extension["order_sha256"]==hashlib.sha256((w/"s1-workers-order.json").read_bytes()).hexdigest()
                choices=[x for x in extension["runs"] if x["original"]==spec["directory"]]
                successor=max(choices,key=lambda x:x["attempt"]) if choices else None
                if successor and successor.get("previous"):
                    review=read(w.parent/successor["previous"]/"setup-expiry-reviewed.json")
                    assert review["verified"] and review["guest_released"] and review["formal_submissions"]==0
                    assert review["matched_host_commands"]==0 and review["safety_age_ms"]>review["safety_limit_ms"]
                if successor and successor.get("launch_failure"):
                    review=read(w/successor["launch_failure"])
                    assert review["verified"] and not review["submitted"] and review["failed_directory"]==spec["directory"]
                    assert hashlib.sha256((w/review["log"]).read_bytes()).hexdigest()==review["sha256"]
                    spec=successor
                elif successor:
                    prior=w.parent/spec["directory"]
                    review=read(prior/"setup-expiry-reviewed.json")
                    assert review["verified"] and not read(prior/"worker-block.json")["verified"]
                    assert read(prior/"exp_a/scene-release.json")["guest_released"] and successor["measurements_by_round"]==review["missing_formal"]
                    spec=successor
            trial=w.parent/spec["directory"]
            mark("waiting_for_scene",**spec)
            with (w/"formal-live-series.lock").open("a") as outer,(w/"formal-live.lock").open("a") as inner:
                fcntl.flock(outer,fcntl.LOCK_EX);fcntl.flock(inner,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if not trial.exists():
                    joint=spec["group"]=="Opt1+Opt2"
                    donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
                    cmd=[sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(spec["block"]),"--formal-s1-workers","--gate","--feedback","--reuse="+str(donor)]
                    if spec["attempt"]>1:cmd.append("--attempt="+str(spec["attempt"]))
                    if joint:cmd+=["--combined","--cycles"]
                    with (w/(trial.name+".log")).open("x") as log:
                        proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
                        mark("running",pid=proc.pid,**spec)
                        rc=proc.wait()
                else:
                    rc=None
                if rc not in (None,0) or not (trial/"worker-block.json").is_file() or not read(trial/"worker-block.json")["verified"]:
                    raise RuntimeError(f"Block requires examination: {trial.name}, exit {rc}")
                subprocess.run([sys.executable,"scripts/bench/summarize_s1_workers.py",str(w),"--save"],check=True)
        mark("selected_blocks_verified",first=args.first,last=args.last)
    except Exception as err:
        mark("needs_review",failure_reason=type(err).__name__+": "+str(err)[:200],**spec)
        raise
