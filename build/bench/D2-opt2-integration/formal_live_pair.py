"""Run one predeclared matched idle live-AI pair, verifying each trial before advancing."""
from datetime import datetime
from formal_review import failure_reviewed
import fcntl
import json
from pathlib import Path
import random
import subprocess
import sys
import time

w = Path(__file__).resolve().parent

if __name__ == "__main__" and json.loads((w/"formal-matrix.json").read_text()).get("profile")=="matched-cohort-v1":
    print("Retired detailed-prompt series. Use scripts/bench/dispatch_design_s3_idle.py with the registered order.")
    raise SystemExit(0)

bench = w.parent
pair = int(sys.argv[1])
if pair not in range(1,11):
    raise SystemExit("Pair index must be 1..10")
lock = (w/"formal-live.lock").open("a")
fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)

def read(path):
    return json.loads(path.read_text())

def create(path,obj):
    with path.open("x") as stream:
        json.dump(obj,stream,ensure_ascii=False,indent=2)

def replace(path,obj):
    tmp=path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(path)

conditions = {"Opt2":("opt2-feedback","/tmp/eos-opt2-feedback-r1",["--gate","--feedback"]),
              "Opt1+Opt2":("opt12-cycles","/tmp/eos-opt12-cycles-r1",["--gate","--feedback","--combined","--cycles"])}
order=list(conditions)
random.Random(7).shuffle(order)
if pair%2==0:order.reverse()
manifest=w/f"formal-live-idle-pair-{pair:02}.json"
if manifest.exists():
    plan=read(manifest)
    if plan["order"] != order:raise SystemExit("Recorded order differs")
else:
    plan=dict(pair=pair,order=order,seed=7,target="Exp-A/S3 idle",created=datetime.now().astimezone().isoformat())
    create(manifest,plan)

control=bench/"D2-opt12-cycles-r1"
while not (control/"mechanism-combination.json").exists():
    pid=int((w/"cycles-r1-controller.pid").read_text())
    if (control/"frame-gate-workflow.json").exists():
        time.sleep(2)
        if not (control/"mechanism-combination.json").exists():raise SystemExit("Await review of joint verdict")
        break
    proc=Path("/proc",str(pid))
    if not proc.exists() or b"run_camera_clock.py" not in (proc/"cmdline").read_bytes():
        raise SystemExit("Joint check ended without complete evidence")
    time.sleep(5)
if not read(control/"mechanism-combination.json")["passed"]:raise SystemExit("Joint positive control failed")

def register(group,trial):
    out=bench/trial
    start=read(out/"formal-start.json")
    scene=read(out/"formal-end-scene.json")
    run=read(out/"transport/round-01/result.json")["s3_live_ai"]
    if not run.get("workflow_id") and run.get("prompt_submitted"):
        sys.path.insert(0,str(Path("scripts/bench").resolve()))
        from submitted_model_failure import model_failure
        failure=model_failure(out)
        if not failure or failure["group"]!=group:
            raise ValueError("Unverified model failure")
        evidence=out/"model-failure-evidence.json"
        if not evidence.exists():
            create(evidence,failure)
        if read(evidence)!=failure:
            raise ValueError("Archived model failure differs from current evidence")
        record=dict(directory=trial,pair=pair,box_in_chain=1,order_in_pair=order.index(group)+1,
                    workflow=None,executions=[],status=run["status"],started=failure["started"],
                    ended=failure["ended"],scene=start["scene"],generation=scene["generation"],
                    seed=start["seed"],initial_mode=start["start_mode"],physical=False,mechanism_verified=None,
                    measured_s=run["elapsed_s"],final_xy_mm=None,model=run["model"],
                    model_run=failure["model_run"],metering_calls=None,kernel=start["kernel"],
                    resources=start["resources"],end_target_distance_mm=None,released=None)
    else:
        src=out/"mechanism-combination.json"
        if not src.exists():
            subprocess.run([sys.executable,"scripts/bench/verify_mechanism_trial.py",str(out),"--out",str(src)],check=False)
        measured=read(src)
        assert measured["group"]==group and run["workflow_id"]==measured["workflow"]
        with (out/"transport/round-01/s3-trajectory.jsonl").open() as file:
            frames={(row["instance_id"],row["generation"]) for row in map(json.loads,file)}
        assert scene.get("instance_id")==start["scene"] and scene["seed"]==start["seed"]==7
        assert scene["generation"]>start["generation"] and frames=={(start["scene"],scene["generation"])}
        record=dict(directory=trial,pair=pair,box_in_chain=1,order_in_pair=order.index(group)+1,
                    workflow=run["workflow_id"],executions=measured["executions"],status=run["status"],
                    started=measured["started"],ended=measured["ended"],scene=start["scene"],generation=scene["generation"],
                    seed=scene["seed"],initial_mode=start["start_mode"],physical=measured["physical"],mechanism_verified=measured["passed"],
                    measured_s=measured["elapsed_s"],final_xy_mm=measured["final_xy_mm"],model=run["model"],
                    metering_calls=(run.get("metering") or {}).get("calls"),kernel=start["kernel"],resources=start["resources"])
        physical_result=run.get("physical") or {}
        record["end_target_distance_mm"]=measured["final_xy_mm"]
        record["released"]=physical_result.get("end_grippers_released")
        if record["released"] is not True:
            record["final_xy_mm"]=None
    matrix=w/"formal-matrix.json"
    data=read(matrix)
    cell=next(c for c in data["formal_cells"] if c["group"]==group and c["experiment"]=="A" and c["load"]=="idle" and c["scenario"]=="S3")
    if not any(r["directory"]==trial for r in cell["trials"]):
        cell["trials"].append(record)
        cell["attempted"]=len(cell["trials"])
        cell["passed"]=sum(bool(r["mechanism_verified"]) for r in cell["trials"])
        cell["failed"]=cell["attempted"]-cell["passed"]
        cell["missing"]=max(0,cell["target"]-cell["attempted"])
        data["updated"]=datetime.now().astimezone().isoformat()
        replace(matrix,data)
    return record

for group in order:
    variant,donor,args=conditions[group]
    base=f"D2-formal-live-idle-{variant}-r{pair}"
    attempt=1
    trial=base
    while (bench/trial/"pre-submit-failure.json").exists():
        attempt+=1
        trial=f"{base}-a{attempt}"
    out=bench/trial
    active=dict(pair=pair,group=group,group_round=pair,attempt=attempt,box_in_chain=1,
                order_in_pair=order.index(group)+1,scenario="S3",load="idle",
                directory=trial,manifest=manifest.name)
    def checkpoint(phase, **more):
        replace(w/"formal-live-active.json",dict(active,phase=phase,
                observed_at=datetime.now().astimezone().isoformat(),**more))
    checkpoint("starting" if not out.exists() else "reading_existing_trial")
    if not out.exists():
        with (w/(trial+".log")).open("x") as log:
            cmd=[sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(pair),*args,"--formal-live","--reuse="+donor,f"--attempt={attempt}"]
            process=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
            (w/(trial+".pid")).write_text(str(process.pid))
            checkpoint("runner_started",pid=process.pid)
            rc=process.wait()
        print(trial,"runner exit",rc,flush=True)
    if not (out/"formal-start.json").is_file() or not (out/"formal-end-scene.json").is_file():
        raise SystemExit("Trial incomplete: inspect its controller and preserve its directory")
    record=register(group,trial)
    print(group,record["status"],record["measured_s"],record["final_xy_mm"],flush=True)
    checkpoint("verified" if record["mechanism_verified"] else "needs_review",
               workflow=record["workflow"],executions=record["executions"],scene=record["scene"],
               generation=record["generation"],started=record["started"],ended=record["ended"])
    if not failure_reviewed(bench,record):raise SystemExit("Formal trial needs failure diagnosis")
