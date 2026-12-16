"""Exercise the production BE planner against real kernel backpressure after a measured workflow."""
from contextlib import ExitStack
import errno
import hashlib
import json
from math import dist
import os
from pathlib import Path
import subprocess
import threading
import time
import traceback

from common import TrajectorySampler
from s4_buffer_host import BatchPlanning, GuestPressure


class QueueHolder(GuestPressure):
    directory_name="queue-holder"
    program="s4_admission_holder_guest.py"

    def qualified(self,data):
        return data.get("phase")=="holding" and data.get("slots")==32 and data.get("admission_errno")==errno.EDQUOT

    def fully_released(self,last):
        rows=last.get("closed",[])
        return len(rows)==32 and all(r.get("reaped") for r in rows)


class ObservedPlanner(BatchPlanning):
    def qualified(self,data):
        for row in data.get("admission_rejections",[]):
            if row.get("admission_errno")==errno.EDQUOT and "job" not in row:
                self.denied_workers.add(row["worker"])
        if len(self.denied_workers)==2:
            self.both_denied.set()
        return super().qualified(data)


def read(path):
    return json.loads(path.read_text())


def save(path,value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2)


def records(path):
    return [json.loads(line) for line in path.open()] if path.exists() else []


def run_registered(work,guest,trial,parent,client,block):
    plan=work/"s4-batch-admission-control-order.json"
    if not plan.is_file():
        return
    rows=[r for r in read(plan)["runs"] if r["after_trial"]==trial.name]
    if not rows:
        return
    entry,=rows
    out=trial.parent/entry["directory"]
    out.mkdir()
    save(out/"registration.json",entry)
    result=dict(formal=False,passed=False,group=entry["group"],scene=block["scene"],generation=block["generation"])
    try:
        assert block["passed"] and block["group"]==entry["group"] and client.instance_id==block["scene"]
        snapshot=client.get_mujoco_snapshot()
        assert snapshot["instance_id"]==block["scene"] and snapshot["generation"]==block["generation"]
        before=client.get_embodied_status()["counters"]
        assert before["accel_used_slots"]==0
        save(out/"kernel-before.json",before)
        planner=ObservedPlanner(guest,out,snapshot,client.instance_id,client.robot_id,parent,24)
        assert hashlib.sha256(planner.probe_bytes()).hexdigest()==entry["production_probe_sha256"]
        planner.activation=threading.Event()
        planner.denied_workers=set()
        planner.both_denied=threading.Event()
        holder=QueueHolder(guest,out)
        trace=TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
        trace.start()
        begin=time.monotonic_ns()
        try:
            with ExitStack() as owner:
                owner.enter_context(planner)
                owner.enter_context(holder)
                planner.activation.set()
                if not planner.both_denied.wait(15):
                    raise TimeoutError("Missing real EDQUOT on both background producers")
                holder.stop.set()
                if not holder.terminal.wait(15):
                    raise TimeoutError("Missing queue-holder release")
                planner.wait_ready(time.monotonic()+25)
        finally:
            trace.stop()
        end=time.monotonic_ns()
        after=client.get_embodied_status()["counters"]
        save(out/"kernel-after.json",after)
        fixture=read(holder.directory/"end.json")
        final=read(planner.directory/"end.json")
        received=records(planner.directory/"samples.jsonl")
        jobs=[v for r in received for v in r.get("events",[])]
        denials=[v for r in received for v in r.get("admission_rejections",[])]
        closed=fixture["last"]["closed"]
        granted=sum(x["initial"]==2 for x in closed)
        fixture_ids={j["job"] for j in closed}
        sdk=os.environ.get("EMBODIED_REPLAY_PYTHON","/tmp/eos-linux014-qualified/install/releases/0.1.4/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python")
        replay=json.loads(subprocess.check_output([sdk,str(Path(__file__).with_name("replay_batch_routes.py")),str(planner.directory)]))
        active={(r["worker"],r["tid"]) for r in denials}
        resumed=all(any((j["worker"],j["tid"])==(r["worker"],r["tid"]) and j["submitted_ns"]>r["denied_ns"]
                        for j in jobs) for r in denials)
        real=all(j.get("reaped") and j.get("terminal")==3 and j.get("paths")==24 and j.get("cpu_ns",0)>0
                 and j["path_digest"]==replay["batch_digests"][j["worker"]] for j in jobs)
        commands=[r for r in records(trial/"host-command-receipts.jsonl") if begin<=r["received_ns"]<=end]
        tr=trace.samples
        max_mm=max(1000*dist(r["base_pos"][:2],tr[0]["base_pos"][:2]) for r in tr)
        delta={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
        checks=dict(producer_rejected=len(active)==2 and len(denials)==final["last"].get("admission_denied")
                    and all(r.get("admission_errno")==errno.EDQUOT and r["paths"]==0 and "job" not in r for r in denials),
                    same_threads_resumed=resumed and {w for w,t in active}=={0,1},
                    real_routes=bool(real and jobs and len({j["job"] for j in jobs})==len(jobs) and not fixture_ids.intersection(j["job"] for j in jobs)),
                    queue_drained=fixture["released"] and final["released"] and after["accel_used_slots"]==0,
                    kernel_counts=delta["accel_worker_grants"]==delta["accel_worker_finishes"]==granted+len(jobs)
                                 and delta["accel_terminal"]==len(fixture_ids)+len(jobs),
                    no_motion=not commands and max_mm<=1 and len(tr)>=2
                        and all(r["instance_id"]==block["scene"] and r["generation"]==block["generation"] for r in tr))
        result.update(passed=all(checks.values()),checks=checks,denied=len(denials),computed=len(jobs),completed_paths=sum(j["paths"] for j in jobs),
                      fixture_jobs=len(fixture_ids),kernel_delta=delta,trace_samples=len(tr),max_base_mm=max_mm,host_commands=len(commands))
    except Exception as error:
        result.update(error=type(error).__name__,frames=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(error.__traceback__)])
    finally:
        save(out/"result.json",result)
