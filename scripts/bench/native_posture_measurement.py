"""S4 single-wrist qualification with unmodified travel target and physical fixture."""
from contextlib import ExitStack
from datetime import datetime
import csv
import json
import math
from pathlib import Path
import threading
import time
import traceback
from urllib.parse import urlparse

from audit_full_s4 import common_activity
from common import TrajectorySampler
from current_native_trial import qemu_runtime_identity
from export_navigation_v1 import HEADER
from measure_posture_joint import JOINT, OFFSET, TOLERANCE, positions, prepare_offset, measure
from native_measurement import read, save, lines
from native_navigation_measurement import check_acquisition
from native_s4_design_chain import pressure_streams
from native_s4_route_block import call_pressure_windows
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def terminal(client, key, generation):
    x=client.runtime("GET",f"/api/v1/robots/{client.robot_id}/commands/{key}")
    return {k:x.get(k) for k in ("command_id","scene_generation","type","status","started_at","updated_at","finished_at","robot_id")}


def periods(trial,row,native,joint):
    inv=row["invocation"]
    loops=[x for x in native["feedback"] if x["loop"]=="posture_feedback" and x["task"]=="MoveToPosture"
           and x["invocation"]==inv and x["command"]==inv+":command"]
    if len(loops)!=1 or not loops[0]["samples"]:
        return dict(verified=False,matched_loops=len(loops))
    loop=loops[0]
    samples=loop["samples"]
    tid=loop["tid"]
    records=[r for r in native["scheduler"] if r["invocation"]==inv and r["task"]=="MoveToPosture"
             and r["tid"]==tid and r["pid"]==loop["pid"]]
    periods=[r for r in records if r["scope"]=="control_period"]
    reservations=[r for r in records if r["scope"]=="reservation" and r["registered"] and r["unregistered"] and r["task_class"]==0]
    period=loop["interval_ns"]
    matched=period==20_000_000 and all(0<r["release_ns"]<=r["wake_ns"]<=r["start_ns"]<=r["finish_ns"] and r["thread_cpu_ns"]>=0 for r in samples)
    if joint:
        matched &= len(reservations)==1 and len(samples)==len(periods) and all(
            j["begun"] and j["ended"] and j["release_ns"]==r["release_ns"] and j["task_class"]==0
            and reservations[0]["start_ns"]<=j["start_ns"]<=r["start_ns"]<=r["finish_ns"]<=j["end_ns"]<=reservations[0]["end_ns"]
            for j,r in zip(periods,samples))
    else:
        matched &= not native["scheduler"]
    io=check_acquisition(loop,samples,True)
    skipped=late=0
    rows=[]
    for i,r in enumerate(samples):
        seq=i+skipped
        matched &= r["release_ns"]==samples[0]["release_ns"]+period*seq
        rows.append([r["release_ns"],r["start_ns"],r["finish_ns"],r["thread_cpu_ns"],seq,
                     "HC" if joint else "unmanaged","NA","NA"])
        skipped+=r.get("skipped",0)
        late+=int(r["finish_ns"]>r["release_ns"]+period)
    valid=bool(matched and io["verified"] and samples[-1]["status"]=="succeeded")
    report=dict(verified=valid,run_id=trial.name+"-"+str(row["index"]),schema_version=1,tid=tid,
                pid=loop["pid"],invocation=inv,command=loop["command"],period_ns=period,io=io,
                executed=len(rows),skipped=skipped,late=late,planned=len(rows)+skipped,
                native_periods=len(periods),miss_ratio=(late+skipped)/(len(rows)+skipped))
    if valid:
        name=trial/f"posture-{row['index']:02}"
        with name.with_suffix(".csv").open("x",newline="") as f:
            out=csv.writer(f,lineterminator="\n")
            out.writerow(HEADER)
            out.writerows(rows)
        save(name.with_suffix(".manifest.json"),report)
    return report


def posture(client,guest,trial,spec):
    from scheduler_receipts import read_receipts
    cfg=read(guest/"continue-run.json")
    start=read(trial/"formal-start.json")
    joint=spec["group"]=="Opt1+Opt2"
    machine=qemu_runtime_identity(start["guest_pid"])
    assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0"] and not spec["formal"]
    assert spec["fixture_joint"]==JOINT and spec["offsets_rad"]==[OFFSET,-OFFSET,OFFSET]
    assert urlparse(client.runtime_url).hostname in {"127.0.0.1","localhost"}
    runtime=client.runtime("GET","/api/v1/runtime")
    assert runtime["engine"]=="mujoco" and runtime["active_instance_id"]==start["scene"]==client.instance_id
    assert not client.get_device().get("current_execution_id")
    generation=client.reset_scene()
    snap=client.get_mujoco_snapshot()
    assert snap["instance_id"]==start["scene"] and snap["generation"]==generation
    baseline=read(trial.parent/spec["reference_workflow"]/"fixed-result.json")
    assert baseline["passed"] and baseline["group"]==spec["group"]
    before=client.get_embodied_status()["counters"]
    offsets={k:len(read_receipts(guest,k)) for k in ("accel","gate","feedback","scheduler")}
    save(trial/"posture-start.json",dict(scene=start["scene"],generation=generation,offsets=offsets,counters=before))
    activation=threading.Event()
    loads=[BufferPressure(guest,trial,reuse_pending=True),BatchPlanning(guest,trial,snap,start["scene"],
           client.robot_id,baseline,spec["batch_size"]),CpuContention(guest,trial)]
    sampler=TrajectorySampler(client,trial/"trajectory.jsonl",hz=spec["sample_hz"])
    calls=[]
    phase="pressure"
    err=None
    trace=[]
    try:
        with ExitStack() as stack:
            for load in loads:
                load.activation=activation
                stack.enter_context(load)
            stack.enter_context(StudioBrowser(client,cfg["port"],trial,start["scene"]))
            deadline=time.monotonic()+60
            activation.set()
            for load in loads:
                load.wait_ready(deadline)
            sampler.start()
            try:
                time.sleep(1.0)
                for i,angle in enumerate(spec["offsets_rad"],1):
                    phase="fixture"
                    key=f"bench-wrist-{start['scene']}-{i}"
                    save(trial/f"fixture-{i:02}.json",dict(command=key,angle_rad=angle,joint=JOINT,generation=generation))
                    initial=prepare_offset(client,generation,angle,key)
                    request=dict(posture="travel")
                    phase="submission"
                    save(trial/f"submission-{i:02}.json",dict(initial=initial,request=request,fixture=key))
                    begin=time.monotonic_ns()
                    api=client.run_ability_debug("manipulator_motion","MoveToPosture",request,timeout=max(client.ability_timeout,120))
                    end=time.monotonic_ns()
                    dbg=api.get("debug") or {}
                    inv=dbg.get("invocation_id")
                    row=dict(index=i,fixture=key,invocation=inv,framework_task=dbg.get("framework_task_id"),
                             begin_ns=begin,end_ns=end,elapsed_s=(end-begin)/1e9,status=api.get("status"))
                    calls.append(row)
                    save(trial/f"call-{i:02}.json",dict(row=row,response=api))
                    row["api_verified"]=bool(inv and api.get("debug_id")==inv and row["framework_task"]
                                             and row["status"]=="succeeded" and (dbg.get("result") or {}).get("posture")=="travel")
                    if not row["api_verified"]:
                        break
                    phase="physical"
                    time.sleep(.4)
                    final=positions(client,generation)
                    row["initial"]=initial
                    row["final"]=final
                    row["terminal"]=terminal(client,inv+":command",generation)
                    if abs(final[JOINT])>TOLERANCE or row["terminal"]["status"]!="succeeded":
                        break
                time.sleep(1.2)
            finally:
                trace=sampler.stop()
    except Exception as exc:
        err=dict(stage=phase,kind=type(exc).__name__,frames=[(Path(y.filename).name,y.lineno) for y in traceback.extract_tb(exc.__traceback__)])
        if isinstance(exc,RuntimeError) and str(exc).startswith(("Initial one-joint","Fixture did not","Benchmark must")):
            err["detail"]=str(exc)[:135]
        save(trial/"posture-error.json",err)
    after=client.get_embodied_status()["counters"]
    native={k:read_receipts(guest,k,skip_lines=v) for k,v in offsets.items()}
    save(trial/"posture-after.json",dict(counters=after,streams=native))
    outcome=dict(passed=False,scene=start["scene"],generation=generation,calls=calls,issue=err)
    if err or not calls or not trace:
        return outcome
    commands=lines(trial/"host-command-receipts.jsonl")
    streams=pressure_streams(trial)
    for row,load in zip(calls,call_pressure_windows(calls,streams)):
        row["load"]=load
        if not row["api_verified"] or "terminal" not in row:
            continue
        inv=row["invocation"]
        key=inv+":command"
        section=[x for x in trace if row["begin_ns"]<=x["t_ns"]<=row["end_ns"]]
        if len(section)<3:
            continue
        obs=measure(section,row["initial"],row["final"])
        hz=(len(section)-1)*1e9/(section[-1]["t_ns"]-section[0]["t_ns"])
        cmd=row["terminal"]
        obs.update(sample_hz=hz)
        row["physical"]=obs
        row["periods"]=periods(trial,row,native,joint)
        jobs=[r for r in native["accel"] if r["invocation"]==inv and r["task"]=="MoveToPosture"]
        gate=[r for r in native["gate"] if r["invocation"]==inv and r["reference"]==key]
        actual=[r for r in commands if row["begin_ns"]<=r["received_ns"]<=row["end_ns"]]
        row["verified"]=bool(20<=hz<=50 and obs["endpoint_absolute_error_rad"]<=TOLERANCE
            and obs["other_joint_max_abs_rad"]<=TOLERANCE and obs["observed_movement_rad"]>=OFFSET-2*TOLERANCE
            and cmd["command_id"]==key and cmd["scene_generation"]==generation and cmd["robot_id"]==client.robot_id
            and cmd["status"]=="succeeded" and cmd["type"]=="joint_trajectory"
            and len(actual)==1 and actual[0]["command"]==key and len(jobs)==1 and jobs[0]["command_id"]==key
            and jobs[0]["terminal"]==3 and jobs[0]["reaped"] and jobs[0]["callback_cpu_ns"]>0
            and len(gate)==1 and gate[0]["allowed"] and gate[0]["buffer_released"] and row["periods"]["verified"] and load["verified"])
    common=common_activity(dict(execution_id=trial.name,skill_name="MoveToPosture",
           submit_monotonic_ns=calls[0]["begin_ns"],terminal_observed_monotonic_ns=calls[-1]["end_ns"]),streams)
    ends={k:read(trial/("background-"+k)/"end.json") for k in streams}
    bg=ends["planning"]["last"]["jobs"]
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal","jobs_completed")}
    expected={r["fixture"] for r in calls}|{r["invocation"]+":command" for r in calls if r.get("invocation")}
    total=sum(r.get("periods",{}).get("native_periods",0) for r in calls)
    checks=dict(calls=len(calls)==3==len({c["invocation"] for c in calls}) and all(c.get("verified",False) for c in calls),
        commands=len(commands)==len(expected)==6 and {c["command"] for c in commands}==expected
                 and all((r["scene"],r["generation"])==(start["scene"],generation) for r in commands),
        stable=all(x.get("instance_id")==start["scene"] and x["generation"]==generation and not x["left_contact"]
            and not x["right_contact"] and math.dist(trace[0]["base_pos"],x["base_pos"])<=.001 for x in trace),
        loads=common["verified"],workers=bg>0 and len(native["accel"])==3 and all(
            counts[k]==bg+3 for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")),
        periodic=counts["jobs_completed"]==total and (total>0 if joint else not native["scheduler"]),
        balanced=all(before[k]==after[k] for k in ("registered","buffer_objects","buffer_used_sensor","accel_used_slots")),
        drained=all(ends[n]["released"] for n in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"])
    outcome.update(passed=all(checks.values()),checks=checks,common=common,background_jobs=bg,counts=counts)
    return outcome
