"""Exp-A S4. Execute the original three supplemental skills in one scene, in order."""
from contextlib import ExitStack
from datetime import datetime
import math
from pathlib import Path
import threading
import time
import traceback

from audit_full_s4 import common_activity
from common import TrajectorySampler
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from native_arm_measurement import source
from native_measurement import read, save, lines
from native_s4_candidate_observation import candidate_input, candidate_metrics, candidate_proof
from native_s4_design_chain import pressure_streams
from native_s4_gripper_block import reached
from native_s4_locate_observation import locate_metrics, verify_locate
from native_s4_route_block import call_pressure_windows
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser

PROTOCOL = "matched-s4-supplement-v1"
TASKS = ["MoveToPosture","SetOpening","LocateObject","GenerateCandidates"]


def submit(client, folder, index, rows, role, name, payload):
    save(folder/(name+"-input.json"),dict(at=datetime.now().astimezone().isoformat(),role=role,input=payload))
    begin=time.monotonic_ns()
    answer=client.run_ability_debug(role,name,payload,timeout=client.ability_timeout)
    end=time.monotonic_ns()
    data=answer.get("debug") or {}
    row=dict(index=index,task=name,invocation=data.get("invocation_id"),framework_task=data.get("framework_task_id"),
             begin_ns=begin,end_ns=end,wall_s=(end-begin)/1e9,elapsed_s=answer.get("elapsed_s"),status=answer.get("status"))
    save(folder/(name+".json"),dict(row=row,response=answer))
    rows.append(row)
    if not (row["status"]=="succeeded" and row["invocation"] and row["framework_task"] and
            row["invocation"]==answer.get("debug_id") and (row["elapsed_s"] or 0)>0):
        raise RuntimeError("Invalid terminal or missing invocation in "+name)
    return answer


def run_round(client, trial, index, rows):
    folder=trial/("supplement-%02d"%index)
    folder.mkdir()
    locate=next(t for t in default_ability_cases() if t["task_name"]=="LocateObject")
    tools=[dict(tool_ref="component://tool/"+side,target_position_m=.03,maximum_force_n=60.,hold=False)
           for side in ("left","right")]
    submit(client,folder,index,rows,"manipulator_motion",TASKS[0],dict(posture="travel"))
    opened=submit(client,folder,index,rows,"end_effector",TASKS[1],dict(tools=tools))
    if not reached(opened,.03):
        raise RuntimeError("Clamp position not confirmed")
    located=submit(client,folder,index,rows,locate["role"],TASKS[2],locate["input"])
    payload=candidate_input(located["debug"])
    assert payload["target_revision"]==payload["target_pose"]["revision"]
    submit(client,folder,index,rows,"grasp_planning",TASKS[3],payload)


def navigation_images(nav, frames, scene, generation, robot):
    """Join actual pre-measurement image imports to the completed navigation."""
    from collections import Counter
    execution=nav["execution"]
    eid=execution["id"]
    captures=[e["payload"] for e in nav["events"] if e["type"]=="action.terminal"
              and e["payload"].get("ability_task")=="CaptureRGBD"]
    ids=[e["invocation_id"] for e in captures]
    images=[e for e in execution["artifact_sync"] if e["media_type"]=="image/jpeg"]
    verified=bool(ids and execution["status"]=="completed"
        and all(c["status"]=="succeeded" and c["execution_id"]==eid for c in captures)
        and len(set(ids))==len(ids)==len(images)==len({e["local_artifact_id"] for e in images})
        and all(e["execution_id"]==eid and e["status"]=="synced" for e in images)
        and Counter(f["invocation"]for f in frames)==Counter(ids)
        and Counter(f["size"]for f in frames)==Counter(e["size_bytes"]for e in images)
        and len({f["candidate_id"]for f in frames})==len(frames)
        and all(f["scene"]==scene and f["robot"]==robot and f["generation"]==generation
                and f["sensor"]=="camera.rgb" and f["sequence"]>0 and f["size"]>0
                and len(f["sha256"])==64 and 0<f["host_capture_ns"]<=f["host_serve_ns"]
                and 0<f["capture_earliest_ns"]<=f["capture_latest_ns"]<=f["guest_receive_ns"] for f in frames))
    return dict(verified=verified,execution=eid,invocations=ids,imports=len(frames),
                sizes=[f["size"]for f in frames],sequences=[f["sequence"]for f in frames])


def evidence(client,trial,spec,out,trace,native,streams,commands,before,after,setup,at_source):
    rows=out["calls"]
    scene,gen=out["scene"],out["generation"]
    assert len(rows)==spec["calls"]*4
    first,last=rows[0]["begin_ns"],rows[-1]["end_ns"]
    trace=[x for x in trace if x["t_ns"]>=first-300_000_000]
    commands=[x for x in commands if first<=x["received_ns"]<=trace[-1]["t_ns"]]
    for r,window in zip(rows,call_pressure_windows(rows,streams)):
        r["load"]=window
    gates=native["gate"]
    sched=native["scheduler"]
    jobs=native["accel"]
    evidence_rows=[]
    for offset in range(0,len(rows),4):
        part=rows[offset:offset+4]
        index=1+offset//4
        assert [r["task"]for r in part]==TASKS
        post,op,loc,cand=part
        folder=trial/("supplement-%02d"%index)
        def answer(name):
            return read(folder/(name+".json"))["response"]
        def payload(name):
            return read(folder/(name+"-input.json"))["input"]
        target=payload(TASKS[2])["object_ref"]
        obs=locate_metrics(index,loc["begin_ns"],loc["end_ns"],answer(TASKS[2]),scene,gen,client.robot_id,target)
        verified=verify_locate(obs,scene,gen,spec["group"],gates,sched,trace)
        result=candidate_metrics(index,cand["begin_ns"],cand["end_ns"],answer(TASKS[3]),payload(TASKS[3]))
        src=[e for e in gates if e["invocation"]==loc["invocation"]]
        proof=candidate_proof(result,answer(TASKS[2])["debug"],jobs,native["issued-clearance"],src,verified,scene,gen)
        p,o=post["invocation"],op["invocation"]
        expected={p+":command",o+":tool:0",o+":tool:1"}
        motion=[e for e in gates if e["invocation"]in (p,o) and e.get("boundary")=="motion"]
        actual=[e for e in commands if post["begin_ns"]<=e["received_ns"]<=op["end_ns"]]
        host_ok=len(actual)==len(motion)==3 and {e["reference"]for e in motion}=={e["command"]for e in actual}==expected
        for e in motion:
            host=[m for m in actual if m["command"]==e["reference"]]
            call=post if e["invocation"]==p else op
            host_ok &= bool(len(host)==1 and e["task"]==call["task"] and e.get("runtime_ack")
                     and host[0]["robot"]==client.robot_id==e["robot"] and host[0]["scene"]==scene and host[0]["generation"]==gen
                     and call["begin_ns"]<=host[0]["received_ns"]<=call["end_ns"]
                     and e["host_capture_ns"]<=e["host_serve_ns"]<=host[0]["received_ns"]<=e["host_capture_ns"]+1_500_000_000
                     and (call is post or (e.get("post_request_motion") and e["host_request_ns"]<=e["host_capture_ns"])))
        worker=[j for j in jobs if j.get("invocation")==p]
        worker_ok=len(worker)==1 and all(j["task"]==TASKS[0] and j["task_class"]==0 and j["command_id"]==p+":command"
            and j["terminal"]==3 and j["reaped"] and j["callback_cpu_ns"]>0
            and 0<j["submitted_ns"]<=j["callback_start_ns"]<=j["callback_end_ns"]<=j["finished_ns"] for j in worker)
        reservations=[e for e in sched if e.get("invocation")==p]
        scheduled=len(reservations)==int(spec["group"]=="Opt1+Opt2") and all(
            e["registered"] and e["unregistered"] and e["task_class"]==0 and e["start_ns"]<e["end_ns"] for e in reservations)
        def joint_sample(ns):
            return next(s["joints"]for s in trace if s["t_ns"]>=ns)
        # This series measures repeated target requests. Keep displacement separate
        # from actual target attainment when a joint starts at the commanded value.
        sides=("left","right")
        arms=[s+"_arm_joint"+str(k)for s in sides for k in range(1,8)]
        jaw=[s+"_tote_clamp_joint"for s in sides]
        s0=joint_sample(post["begin_ns"])
        s1=joint_sample(post["end_ns"]+350_000_000)
        s2=joint_sample(op["begin_ns"])
        s3=joint_sample(op["end_ns"]+350_000_000)
        arm_max=max(abs(s1[k])for k in arms)
        jaw_end=[s3[k]for k in jaw]
        checks=dict(source=bool(proof["source_verified"] and result["target_matches"] and proof["worker_verified"]),
            location=all(verified.get(k)for k in ("physics_verified","gate_verified","reservation_verified")),
            commands=host_ok,worker=worker_ok,schedule=scheduled,
            posture=answer(TASKS[0])["debug"]["result"]["posture"]=="travel" and arm_max<=.005,
            opening=reached(answer(TASKS[1]),.03) and all(abs(v-.03)<=.003 for v in jaw_end),
            sampled=all(x["load"]["verified"]for x in part))
        evidence_rows.append(dict(index=index,checks=checks,passed=all(checks.values()),source=proof,location=verified,
            arm_end_max_rad=arm_max,arm_delta_rad=max(abs(s1[k]-s0[k])for k in arms),
            jaw_start_m=[s2[k]for k in jaw],jaw_end_m=jaw_end,ids=result["candidate_ids"]))
    common=common_activity(dict(execution_id=trial.name,skill_name=PROTOCOL,submit_monotonic_ns=first,
                                 terminal_observed_monotonic_ns=last),streams)
    ends={name:read(trial/("background-"+name)/"end.json")for name in streams}
    held=ends["buffer"]["last"]
    bg=ends["planning"]["last"]["jobs"]
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal",
                                           "buffer_imported_objects","vision_frame_accepts","vision_frame_rejects")}
    nav=navigation_images(read(trial/"source-navigation.json"),setup["vision"],scene,gen,client.robot_id)
    nav_imports=at_source["buffer_imported_objects"]-before["buffer_imported_objects"]
    measured_imports=after["buffer_imported_objects"]-at_source["buffer_imported_objects"]
    out["import_proof"]=dict(navigation=nav,prior=nav_imports,measured=measured_imports,
                             background=held["acquired"],setup_gates=len(setup["gate"]),call_gates=len(gates))
    n=len(evidence_rows)
    checks=dict(all_rounds=all(r["passed"]for r in evidence_rows),
        unique=len({r["invocation"]for r in rows})==len({r["framework_task"]for r in rows})==4*n,
        host=len(commands)==3*n,common_load=common["verified"],
        trajectory=trace[0]["t_ns"]<=first and trace[-1]["t_ns"]>=last and all(
            x["instance_id"]==scene and x["generation"]==gen and x["tote_observed"] and
            not x["left_contact"] and not x["right_contact"] and math.dist(x["base_pos"],trace[0]["base_pos"])<=.001
            for x in trace),
        workers=bool(bg and len(jobs)==2*n and all(counts[k]==bg+len(jobs)+len(setup["accel"]) for k in
                    ("accel_worker_grants","accel_worker_finishes","accel_terminal"))),
        scheduling=len(sched)==(2*n if spec["group"]=="Opt1+Opt2" else 0),
        depth=len(gates)==4*n and len({e["buffer_handle"] for e in gates})==4*n and all(
            e["allowed"] and e["sensor"]=="camera.depth" and e["mode"]=="kernel" and e["scene"]==scene
            and e["generation"]==e["expected_generation"]==gen and e["buffer_released"] and e["size"]>0
            and len(e["sha256"])==64 and 0<=e["age_upper_ns"]<=1_500_000_000 for e in gates),
        buffer=nav["verified"] and not native["vision"] and held["acquired"]==held["released"]
               and all(g.get("buffer_handle") and g.get("buffer_released") for g in setup["gate"])
               and nav_imports==held["acquired"]+len(setup["gate"])+nav["imports"]
               and measured_imports==len(gates)
               and counts["buffer_imported_objects"]==held["acquired"]+len(gates)+len(setup["gate"])+nav["imports"]
               and after["vision_frame_accepts"]-at_source["vision_frame_accepts"]==len(gates)
               and after["vision_frame_rejects"]==at_source["vision_frame_rejects"],
        balanced=all(before[k]==after[k] for k in ("registered","registration_rejects","buffer_used_sensor",
                             "buffer_objects","accel_used_slots","buffer_closing_bytes","buffer_job_leases")),
        drained=all(ends[n]["released"]for n in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"])
    out.update(checks=checks,passed=all(checks.values()),rounds=evidence_rows,common_load=common,
               background_jobs=bg,counts=counts,trajectory_samples=len(trace),physical_commands=len(commands))


def qualify(client,guest,trial,spec):
    from scheduler_receipts import read_receipts
    start=read(trial/"formal-start.json")
    cfg=read(guest/"continue-run.json")
    machine=qemu_runtime_identity(start["guest_pid"])
    assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0","1"]
    assert spec["protocol"]==PROTOCOL and spec["revision"]=="nav-v5"
    if spec["formal"]:
        assert start["formal"] and trial.name.startswith("D2-formal-s4-supplement-")
        assert spec["profile"]=="matched-cohort-v1" and spec["calls"]==30 and spec["qualification"]
        assert start["counted"]==spec["counted"]==[TASKS[i] for i in (0,1,3)]
    else:
        assert not start["formal"] and spec["calls"]==2
    assert start["load"]==spec["load"]=="S4" and cfg["clearance_revision"]=="placement-worker"
    assert not client.get_device().get("current_execution_id")
    gen=client.reset_scene()
    scene=start["scene"]
    snap=client.get_mujoco_snapshot()
    assert snap["instance_id"]==scene==client.instance_id and snap["generation"]==gen
    ref=read(trial.parent/spec["reference_workflow"]/"fixed-result.json")
    assert ref["passed"] and ref["group"]==spec["group"] and ref["batch_size"]==spec["batch_size"]==24
    sampler=TrajectorySampler(client,trial/"trajectory.jsonl",hz=25)
    nav_trace=TrajectorySampler(client,trial/"navigation-trajectory.jsonl",hz=25)
    loads=[BufferPressure(guest,trial,reuse_pending=True),BatchPlanning(guest,trial,snap,scene,client.robot_id,
           ref,spec["batch_size"]),CpuContention(guest,trial)]
    activation=threading.Event()
    out=dict(passed=False,scene=scene,generation=gen,calls=[])
    before=client.get_embodied_status()["counters"]
    streams=("accel","gate","scheduler","issued-clearance","vision")
    initial={k:len(read_receipts(guest,k))for k in streams}
    save(trial/"before-load.json",dict(counters=before,offsets=initial))
    try:
        with ExitStack() as stack:
            for owner in loads:
                owner.activation=activation
                stack.enter_context(owner)
            stack.enter_context(StudioBrowser(client,cfg["port"],trial,scene))
            deadline=time.monotonic()+60
            activation.set()
            for owner in loads:
                owner.wait_ready(deadline)
            nav_trace.start()
            try:
                out["navigation_begin_ns"]=time.monotonic_ns()
                out["setup_execution"],snap=source(client,trial,gen)
                out["navigation_end_ns"]=time.monotonic_ns()
            finally:
                nav_trace.stop()
            offsets={k:len(read_receipts(guest,k))for k in streams}
            at_source=client.get_embodied_status()["counters"]
            save(trial/"supplement-start.json",dict(**out,offsets=offsets,counters=at_source))
            sampler.start()
            try:
                time.sleep(.5)
                for idx in range(1,spec["calls"]+1):
                    run_round(client,trial,idx,out["calls"])
                time.sleep(.5)
            finally:
                trace=sampler.stop()
        after=client.get_embodied_status()["counters"]
        native={k:read_receipts(guest,k,skip_lines=n)for k,n in offsets.items()}
        setup={k:read_receipts(guest,k)[initial[k]:n]for k,n in offsets.items()}
        save(trial/"supplement-after.json",dict(counters=after,streams=native,setup=setup))
        evidence(client,trial,spec,out,trace,native,pressure_streams(trial),lines(trial/"host-command-receipts.jsonl"),
                 before,after,setup,at_source)
    except Exception as exc:
        out.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(exc.__traceback__)])
    return out
