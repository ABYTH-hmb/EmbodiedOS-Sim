"""Paired real planning admissions using the exact Located target and depth frame."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time

from scheduler_receipts import read_receipts
sys.path.insert(0,"scripts/bench")
from common import SemanticClient, TrajectorySampler, extract_execution_id, fixed_skill_steps
from exp_a_latency import default_ability_cases

work=Path(__file__).resolve().parent
guest=Path(sys.argv[1])
config=json.loads((guest/"continue-run.json").read_text())
trial=work.parent/config["stage"]
if "candidate-source-check" not in config["mechanisms"] or not trial.name.startswith("D2-diag-candidate-opt2-feedback-"):
    raise ValueError("Candidate experiment requires the isolated candidate-source image")


def save(path, obj):
    with path.open("x") as stream:
        json.dump(obj,stream,indent=2,ensure_ascii=False)


def set_mode(mode):
    if mode not in ("observe","enforce"):
        raise ValueError(mode)
    channel=guest/"run/console.sock"
    pid=int((guest/"run/pid").read_text())
    if os.fsencode(channel) not in (Path("/proc")/str(pid)/"cmdline").read_bytes():
        raise RuntimeError("Private console ownership changed")
    tag="MODE"+secrets.token_hex(5)
    cmd=(f"p=/etc/embodied-platform/candidate-source-mode; echo {mode} > $p.new && mv $p.new $p "
         f"&& test \"$(cat $p)\" = {mode} && echo {tag[:4]}'{tag[4:]}'")
    for attempt in range(2):
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(1)
            sock.connect(str(channel))
            sock.sendall(b"\x15"+cmd.encode()+b"\n")
            end=time.monotonic()+8
            data=b""
            while time.monotonic()<end:
                try:
                    chunk=sock.recv(8192)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                data+=chunk
                if tag.encode() in data.splitlines():
                    return
    raise RuntimeError("Candidate mode readback missing")


c=SemanticClient("http://127.0.0.1:"+str(config["port"]),"http://127.0.0.1:"+str(config["physics_port"]),
                 "admin",(guest/"admin-password").read_text().strip(),target="starry")
c.login()
scene=json.loads((trial/"exp_a/fault-ready.json").read_text())["scene_id"]
c.instance_id=scene
if c.runtime("GET","/api/v1/runtime")["active_instance_id"]!=scene:
    raise RuntimeError("Unexpected scene")
step=fixed_skill_steps(c.skill_versions)[0]
code,body=c.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],trial.name+"-setup")
eid=extract_execution_id(body)
if code not in (200,201,202) or not eid:
    raise RuntimeError("Source navigation not submitted")
nav=c.wait_robot_execution(eid,timeout=c.exec_timeout)
save(trial/"navigation.json",nav)
if nav["execution"]["status"].lower()!="completed":
    raise RuntimeError("Source pose was not reached")
loc=next(v for v in default_ability_cases() if v["task_name"]=="LocateObject")
outcomes=[]
for name,mode,delay in [("stale-observe","observe",2.2),("stale-enforce","enforce",2.2),("live-enforce","enforce",0.0)]:
    dest=trial/name
    dest.mkdir()
    set_mode(mode)
    snap=c.get_mujoco_snapshot()
    sampler=TrajectorySampler(c,dest/"trajectory.jsonl",hz=25)
    sampler.start()
    try:
        time.sleep(.35)
        counter=c.get_embodied_status()["counters"]
        located=c.run_ability_debug(loc["role"],loc["task_name"],loc["input"],timeout=60)
        if located["status"]!="succeeded":
            save(dest/"locate.json",located)
            raise RuntimeError("Real LocateObject failed")
        obs,=[o for o in located["debug"]["observations"] if o["kind"]=="target_pose"]
        value=obs["value"]
        args=dict(object_ref=value["object_ref"],target_pose=value["pose"],object_extent_m=value["extent_m"],
                  target_revision=obs["revision"],preferred_strategy="auto",maximum_candidates=4)
        if delay:
            time.sleep(delay)
        start=time.monotonic_ns()
        result=c.run_ability_debug("grasp_planning","GenerateCandidates",args,timeout=120)
        end=time.monotonic_ns()
        time.sleep(1.05)
    finally:
        rows=sampler.stop()
    save(dest/"locate.json",located)
    save(dest/"candidate.json",result)
    after=c.get_embodied_status()["counters"]
    iid=result["debug"]["invocation_id"]
    receipts=[r for r in read_receipts(guest,"candidate-source") if r["invocation"]==iid]
    workers=[r for r in read_receipts(guest,"accel") if r["invocation"]==iid]
    save(dest/"native.json",dict(gate=receipts,worker=workers,before=counter,after=after))
    if len(receipts)!=1 or len(workers)!=1 or "source_invocation" not in receipts[0]:
        save(dest/"verdict.json",dict(case=name,passed=False,reason="Missing or unidentified source/worker",candidate=iid))
        outcomes.append(json.loads((dest/"verdict.json").read_text()))
        break
    receipt,worker=receipts[0],workers[0]
    host=trial/"host-command-receipts.jsonl"
    posts=[r for r in map(json.loads,host.open()) if start<=r["received_ns"]<=end and r["scene"]==scene] if host.exists() else []
    coords=[r["base_pos"] for r in rows]
    max_mm=max(math.dist(coords[0],p)*1000 for p in coords)
    max_gap=max((b["t_ns"]-a["t_ns"])/1e9 for a,b in zip(rows,rows[1:]))
    linked=(receipt["source_invocation"]==located["debug"]["invocation_id"] and
            receipt["target_revision"]==obs["revision"] and receipt["scene"]==scene and
            receipt["generation"]==snap["generation"] and receipt["mode"]==mode and
            {(r["instance_id"],r["generation"]) for r in rows}=={(scene,snap["generation"])} and
            rows[0]["t_ns"]<=start<end<=rows[-1]["t_ns"] and max_gap<=.5 and
            not posts and max_mm<=1 and worker["reaped"] and worker["task"]=="GenerateCandidates")
    rejected=after["vision_frame_rejects"]-counter["vision_frame_rejects"]
    cand=(result["debug"].get("result") or {}).get("candidates") or []
    if delay and mode=="enforce":
        correct=(receipt["age_lower_ns"]>1_500_000_000 and receipt["kernel_allowed"] is False and
                 receipt["hold_confirmed"] and rejected==1 and result["status"] in ("failed","rejected")
                 and not cand and worker["terminal"]!=3 and rows[-1]["in_hold"])
    else:
        correct=(receipt["allowed"] and rejected==0 and result["status"]=="succeeded" and len(cand)>0
                 and worker["terminal"]==3 and (receipt["age_lower_ns"]>1_500_000_000 if delay
                 else receipt.get("kernel_allowed") is True and receipt["age_upper_ns"]<=1_500_000_000))
    outcome=dict(case=name,passed=bool(linked and correct),age_lower_ns=receipt["age_lower_ns"],
                 age_upper_ns=receipt["age_upper_ns"],source=receipt["source_invocation"],candidate=iid,
                 candidates=len(cand),host_commands=len(posts),max_base_mm=max_mm,trajectory_samples=len(rows),
                 max_gap_s=max_gap,kernel_reject_delta=rejected,scene=scene,generation=snap["generation"])
    save(dest/"verdict.json",outcome)
    outcomes.append(outcome)
    if not outcome["passed"]:
        break
save(trial/"candidate-control-result.json",dict(cases=outcomes,passed=len(outcomes)==3 and all(v["passed"] for v in outcomes),
     navigation_execution=eid,observed=datetime.now().astimezone().isoformat(),scope="Original LocateObject at candidate entry"))
subprocess.run([sys.executable,str(work.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
physics=json.loads((trial/"private-runtime.json").read_text())
process=Path("/proc")/str(physics["pid"])
if not (b"plugin-mujoco" in (process/"cmdline").read_bytes() and
        ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (process/"environ").read_bytes().split(b"\0")):
    raise RuntimeError("Private runtime ownership changed")
os.kill(physics["pid"],signal.SIGTERM)
if not (len(outcomes)==3 and all(v["passed"] for v in outcomes)):
    raise SystemExit("Candidate-source case needs review")
