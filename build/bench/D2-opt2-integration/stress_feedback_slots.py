"""Exercise native JOB_BEGIN/END using real unloaded gripper feedback on one guest."""
from collections import Counter
from datetime import datetime
import errno
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from scheduler_receipts import read_receipts
sys.path.insert(0, "scripts/bench")
from common import SemanticClient, TrajectorySampler

work = Path(__file__).resolve().parent
guest = Path(sys.argv[1])
config = json.loads((guest / "continue-run.json").read_text())
trial = work.parent / config["stage"]
if not trial.name.startswith("D2-diag-accounting-opt12-cycles-"):
    raise ValueError("Expected a dedicated joint accounting diagnostic")
native = json.loads((trial / "exp_a/boot-evidence.json").read_text())
physics = json.loads((trial / "private-runtime.json").read_text())
if "periodic-control-accounting" not in config["mechanisms"] or config["kernel_sha256"] != native["kernel_sha256"]:
    raise ValueError("Expected the measured periodic joint build")
destination = trial / "thread-capacity"
destination.mkdir()


def save(name, item):
    with (destination / name).open("x") as stream:
        json.dump(item, stream, indent=2)


c = SemanticClient("http://127.0.0.1:"+str(config["port"]), "http://127.0.0.1:"+str(config["physics_port"]),
                   "admin", (guest / "admin-password").read_text().strip(), target="starry")
c.login()
ready = json.loads((trial / "exp_a/fault-ready.json").read_text())
c.instance_id = ready["scene_id"]
if c.runtime("GET", "/api/v1/runtime")["active_instance_id"] != c.instance_id:
    raise RuntimeError("Unexpected active scene")
snapshot = c.get_mujoco_snapshot()
state = c.run_ability_debug("robot_state", "GetRobotState", {}, timeout=60)
save("state.json",state)
obs = [o["value"] for o in state["debug"]["observations"] if o["kind"]=="robot.state"]
if state["status"] != "succeeded" or len(obs)!=1:
    raise RuntimeError("Missing live robot state")
tool_refs = sorted(obs[0]["tool_states"])
if len(tool_refs)!=2:
    raise RuntimeError("Expected the two tools from the live robot state")

before = c.get_embodied_status()["counters"]
initial = {kind: read_receipts(guest, kind) for kind in ("scheduler","feedback")}
offset = {kind: len(rows) for kind, rows in initial.items()}
preexisting = {r["tid"] for r in initial["scheduler"] if r.get("scope")=="control_period"}
save("start.json",dict(scene=c.instance_id,generation=snapshot["generation"],guest_pid=native["guest_pid"],
                       kernel=native["kernel_sha256"],mechanisms=config["mechanisms"],initial=before,
                       tool_refs=tool_refs,offsets=dict(offset),preexisting_periodic_threads=sorted(preexisting),
                       start=datetime.now().astimezone().isoformat()))
sampler = TrajectorySampler(c, destination/"trajectory.jsonl", hz=25)
calls = []
seen = set()
errors = Counter()
admitted = {r["tid"] for r in initial["scheduler"] if r.get("scope")=="control_period" and r.get("begun")}
first_rejection = None
ended_count = 0
incomplete = False
sampler.start()
try:
    # Batches bound serial transfer size. Stop after observing 65 distinct native feedback threads.
    for batch in range(24):
        ids = []
        for index in range(4):
            rec = c.run_ability_debug("robot_state","VerifyToolLoad",{"tool_refs":tool_refs},timeout=60)
            save(f"call-{len(calls)+1:03}.json",rec)
            inv = rec["debug"]["invocation_id"]
            if not inv or inv in calls or rec["status"] != "succeeded":
                raise RuntimeError("Missing unique completed real feedback invocation")
            if rec["debug"]["result"].get("condition_satisfied") is not False:
                raise RuntimeError("Unloaded real feedback control changed condition")
            calls.append(inv)
            ids.append(inv)
        streams = {}
        for kind in offset:
            streams[kind] = read_receipts(guest,kind,skip_lines=offset[kind])
            offset[kind] += len(streams[kind])
        save(f"batch-{batch+1:02}.json",dict(invocations=ids,**streams))
        for inv in ids:
            native_rows = [r for r in streams["scheduler"] if r["invocation"]==inv]
            reservation = [r for r in native_rows if r["scope"]=="reservation"]
            jobs = [r for r in native_rows if r["scope"]=="control_period"]
            feedback = [r for r in streams["feedback"] if r["invocation"]==inv]
            if len(feedback)!=1 or len(reservation)!=1 or not jobs:
                raise RuntimeError("Missing sensor feedback, CPU periods, or reservation")
            lease = reservation[0]
            starts = [r["start_ns"] for r in jobs]
            sensor = feedback[0]["samples"]
            if not (lease["registered"] and lease["unregistered"] and
                    lease["tid"]==feedback[0]["tid"] and all(j["tid"]==lease["tid"] for j in jobs) and
                    len(sensor)==len(jobs) and all(a<=b["start_ns"]<=b["finish_ns"]<=j["end_ns"]
                    for a,b,j in zip(starts,sensor,jobs))):
                raise RuntimeError("Feedback and native period boundaries disagree")
            seen.add(lease["tid"])
            for job in jobs:
                if not job["begun"]:
                    errors[job.get("begin_errno")] += 1
                    if first_rejection is None:
                        first_rejection = dict(invocation=inv, tid=job["tid"], errno=job.get("begin_errno"),
                                               previously_admitted=len(admitted), first_ns=job["start_ns"],
                                               new_thread=job["tid"] not in admitted)
                else:
                    admitted.add(job["tid"])
                    ended_count += int(job["ended"])
                    if not job["ended"]:
                        incomplete = True
        if len(seen)>=65:
            break
finally:
    frames=sampler.stop()
after=c.get_embodied_status()["counters"]
poses=[v["base_pos"] for v in frames]
if not frames or {(v["instance_id"],v["generation"]) for v in frames}!={(c.instance_id,snapshot["generation"])}:
    raise RuntimeError("Missing same-scene physical samples")
max_motion=max(math.dist(poses[0],v) for v in poses)
host=trial/"host-command-receipts.jsonl"
motion_rows=[json.loads(s) for s in host.open()] if host.exists() else []
quiescent=(not motion_rows and max_motion<=0.001 and after["registered"]==before["registered"])
completion_delta=after["jobs_completed"]-before["jobs_completed"]
boundary_matched=(not errors or (first_rejection["new_thread"] and first_rejection["previously_admitted"]==64
                                and len(admitted)==64 and set(errors)=={errno.EDQUOT}))
known=(len(seen)>=65 and not incomplete and quiescent and boundary_matched
       and completion_delta==ended_count)
verdict=("capacity_exhaustion_observed" if errors else "all_distinct_threads_accounted") if known else "inconclusive"
save("result.json",dict(verdict=verdict,distinct_feedback_threads=sorted(seen),invocations=calls,
                        begin_errors=dict(errors),first_rejection=first_rejection,distinct_admitted=len(admitted),
                        jobs_completed_delta=completion_delta,matched_period_ends=ended_count,all_begun_jobs_ended=not incomplete,before=before,after=after,
                        preexisting_periodic_threads=sorted(preexisting),samples=len(poses),max_base_mm=max_motion*1000,
                        host_commands=len(motion_rows),scene=c.instance_id,generation=snapshot["generation"],
                        completed=datetime.now().astimezone().isoformat()))
subprocess.run([sys.executable,str(work.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
pid=physics["pid"]
proc=Path("/proc")/str(pid)
if not (b"plugin-mujoco" in (proc/"cmdline").read_bytes() and
        ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")):
    raise RuntimeError("Private physics ownership changed")
os.kill(pid,signal.SIGTERM)
if verdict=="inconclusive":
    raise SystemExit("Capacity review inconclusive, retain native telemetry")
