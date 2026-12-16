"""Qualify unloaded-clamp SetOpening with measured four-way interference on an owned native guest."""
from contextlib import ExitStack
from datetime import datetime
from math import dist
import threading
import time
import traceback
from pathlib import Path

from audit_full_s4 import reports, common_activity
from common import SemanticClient, TrajectorySampler
from current_native_trial import qemu_runtime_identity
from native_s4_route_block import save, read, call_pressure_windows
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def reached(api, target):
    states = ((api.get("debug") or {}).get("result") or {}).get("tool_states", {})
    return api.get("status") == "succeeded" and len(states) == 2 and all(
        s.get("reached_target") and s.get("target_position")==target and not s.get("sensor_fault")
        for s in (states.get("component://tool/"+side,{}) for side in ("left","right")))


def physical(trace, commands, invocation, scene, generation, begin, end, target):
    window=[r for r in trace if begin <= r["t_ns"] <= end]
    before=next((r for r in reversed(trace) if r["t_ns"]<=begin),None)
    post=[r for r in trace if end < r["t_ns"] <= end+350_000_000]
    after=post[-1] if post else None
    samples=([before] if before else [])+window+post
    same=bool(before and after and window and all(
        (r["instance_id"],r["generation"])==(scene,generation) and r.get("tote_observed")
        and r.get("left_contact") is False and r.get("right_contact") is False for r in samples))
    motion={}
    if same:
        for side in ("left","right"):
            name=side+"_tote_clamp_joint"
            motion[side]=dict(start_m=before["joints"][name],end_m=after["joints"][name])
    matched=[r for r in commands if begin<=r["received_ns"]<=end]
    host_ok=bool(invocation and sorted(r["command"] for r in matched)==[invocation+":tool:0",invocation+":tool:1"]
                 and all((r["scene"],r["generation"])==(scene,generation) for r in matched))
    ok=same and len(motion)==2 and all(abs(m["start_m"])<=.003 and m["end_m"]-m["start_m"]>=.020
                 and abs(m["end_m"]-target)<=.003 for m in motion.values())
    return dict(verified=bool(ok and host_ok),host_verified=host_ok,samples=len(window),settling_samples=len(post),joints=motion)


def run_registered(work,guest,parent,previous):
    plan=work/"s4-gripper-qualification-order.json"
    entries=[r for r in read(plan)["runs"] if r["parent"]==parent.name] if plan.exists() else []
    if not entries:
        return
    spec,=entries
    out=work.parent/spec["directory"]
    out.mkdir()
    save(out/"registration.json",spec)
    return run_block(work,guest,parent,out,spec,previous=previous)


def gate_audit(events, commands, motion_ids, scene, generation, before, after, held):
    """Match every individual jaw request to a real depth lease and host arrival."""
    by_id={c["command"]:c for c in commands if (c["scene"],c["generation"])==(scene,generation)}
    ns=1_500_000_000
    evidence=[]
    for e in events:
        ref=e.get("reference")
        c=by_id.get(ref)
        valid=bool(c and ref in motion_ids and e.get("task")=="SetOpening" and e.get("boundary")=="motion"
                   and e.get("invocation")==ref.split(":tool:")[0] and e.get("robot")==c["robot"]
                   and e.get("expected_generation")==e.get("generation")==generation and e.get("scene")==scene
                   and e.get("mode")=="kernel" and e.get("sensor")=="camera.depth" and e.get("post_request_motion")
                   and e.get("buffer_handle") and e.get("buffer_released") and e.get("runtime_ack")
                   and e.get("size") and len(e.get("sha256",""))==64 and e.get("sequence") is not None
                   and e.get("allowed") and 0<=e["age_upper_ns"]<=ns
                   and e["host_request_ns"]<=e["host_capture_ns"]<=e["host_serve_ns"]<=c["received_ns"]<=e["host_capture_ns"]+ns)
        age=(c["received_ns"]-e["host_capture_ns"])/1e6 if c and e.get("host_capture_ns") else None
        evidence.append(dict(command=ref,verified=valid,host_age_ms=age,sequence=e.get("sequence")))
    checks={k:after[k]-before[k] for k in ("buffer_imported_objects","vision_frame_accepts","vision_frame_rejects")}
    identity=(len(evidence)==len(motion_ids) and {r["command"] for r in evidence}==motion_ids
              and all(r["verified"] for r in evidence))
    handles=set(held["handles"])|{e.get("buffer_handle") for e in events}
    buffer_ok=(held["acquired"]==held["released"] and len(handles)==held["acquired"]+len(events)
               ==checks["buffer_imported_objects"] and all(before[k]==after[k] for k in
               ("buffer_closing_bytes","buffer_objects","buffer_used_sensor","buffer_used_background")))
    return dict(commands=evidence,counts=checks,background_imports=held["acquired"],buffer_ok=buffer_ok,
                verified=bool(identity and checks["vision_frame_accepts"]==len(events) and not checks["vision_frame_rejects"]))


def run_block(work,guest,parent,out,spec,*,client=None,previous=None):
    result=dict(spec,passed=False,submitted=False,calls=[])
    try:
        from scheduler_receipts import read_receipts
        cfg=read(guest/"continue-run.json")
        start=read(parent/"formal-start.json")
        if previous is None:
            assert parent==out and client is not None and spec["kind"]=="gripper" and not spec["formal"]
            assert start["ability"]==spec["ability"]=="SetOpening" and start["load"]==spec["load"]=="S4"
            ref=work.parent/spec["reference_workflow"]
            assert cfg["clearance_revision"]==spec["clearance_repair"] and read(ref/"fixed-result.json")["group"]==spec["group"]
        else:
            ref=work.parent/spec["reference_trial"]
            assert previous["passed"] and previous["drained"] and previous["browser_closed"]
            assert not previous["host_motion"] and previous["scene"]==start["scene"]
            assert cfg["clearance_revision"]==spec["revision"]
            assert read(ref/"seed-storage.json")["top_sha256"]==spec["seed_image"]
        assert read(ref/"priority-verdict.json")["passed"]
        assert read(parent/"seed-storage.json")["top_sha256"]==spec["seed_image"]
        assert cfg["stage"]==parent.name and start["kernel"]==spec["kernel"]
        assert start["resources"]==dict(vcpu=1,mib=4096,acceleration="kvm",solver_wall_s=3)
        machine=qemu_runtime_identity(start["guest_pid"])
        assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0"]
        scene=start["scene"]
        if client is None:
            client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                                  "admin",(guest/"admin-password").read_text().strip(),target="starry")
            client.login()
            client.instance_id=scene
        assert not client.get_device().get("current_execution_id")
        generation=client.reset_scene()
        snapshot=client.get_mujoco_snapshot()
        assert snapshot["instance_id"]==scene and generation==snapshot["generation"]
        if previous is not None:
            assert generation==previous["generation"]+1
        before=client.get_embodied_status()["counters"]
        prior={k:len(read_receipts(guest,k)) for k in ("accel","scheduler","gate")}
        result.update(scene=scene,generation=generation,resources=start["resources"])
        save(out/"before.json",dict(counters=before,offsets=prior))
        def move(target):
            tools=[{"tool_ref":"component://tool/"+s,"target_position_m":target,
                    "maximum_force_n":spec["maximum_force_n"],"hold":False} for s in ("left","right")]
            return client.run_ability_debug("end_effector","SetOpening",{"tools":tools},timeout=client.ability_timeout)
        activation=threading.Event()
        loads=[BufferPressure(guest,out,reuse_pending=True), BatchPlanning(guest,out,snapshot,scene,
              client.robot_id,read(ref/"fixed-result.json"),spec["batch_size"]), CpuContention(guest,out)]
        sampler=TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
        with ExitStack() as stack:
            for load in loads:
                load.activation=activation
                stack.enter_context(load)
            stack.enter_context(StudioBrowser(client,cfg["port"],out,scene))
            deadline=time.monotonic()+60
            activation.set()
            for load in loads:
                load.wait_ready(deadline)
            sampler.start()
            try:
                for i in range(1,spec["calls"]+1):
                    setup=move(spec["setup_position_m"])
                    save(out/f"setup-{i:02}.json",setup)
                    if not reached(setup,spec["setup_position_m"]):
                        break
                    time.sleep(.4)
                    save(out/f"submission-{i:02}.json",dict(index=i,scene=scene,generation=generation,
                         target_position_m=spec["target_position_m"],observed=datetime.now().astimezone().isoformat()))
                    result["submitted"]=True
                    begin=time.monotonic_ns()
                    api=move(spec["target_position_m"])
                    end=time.monotonic_ns()
                    debug=api.get("debug") or {}
                    inv=debug.get("invocation_id")
                    row=dict(index=i,begin_ns=begin,end_ns=end,invocation=inv,framework_task=debug.get("framework_task_id"),
                             setup_invocation=setup["debug"]["invocation_id"],wall_s=(end-begin)/1e9)
                    row["api_verified"]=bool(inv and inv==api.get("debug_id") and inv!=row["setup_invocation"]
                                             and row["framework_task"] and reached(api,spec["target_position_m"]))
                    save(out/f"call-{i:02}.json",dict(row=row,response=api))
                    result["calls"].append(row)
                    time.sleep(.4)
                    if not row["api_verified"]:
                        break
            finally:
                trace=sampler.stop()
        after=client.get_embodied_status()["counters"]
        save(out/"after.json",after)
        native={k:read_receipts(guest,k,skip_lines=v) for k,v in prior.items()}
        save(out/"native-window.json",native)
        commands=reports(parent/"host-command-receipts.jsonl")
        streams={}
        for name,phase in (("cpu","working"),("planning","working"),("buffer","holding"),("browser",None)):
            streams[name]=[s for s in reports(out/("background-"+name)/"samples.jsonl") if phase is None or s.get("phase")==phase]
        calls=result["calls"]
        for row,window in zip(calls,call_pressure_windows(calls,streams)):
            row["physical"]=physical(trace,commands,row["invocation"],scene,generation,row["begin_ns"],row["end_ns"],spec["target_position_m"])
            row["load_window"]=window
        if calls:
            activity=common_activity(dict(execution_id=out.name,skill_name="SetOpening repeated calls",
                 submit_monotonic_ns=calls[0]["begin_ns"],terminal_observed_monotonic_ns=calls[-1]["end_ns"]),streams)
        else:
            activity={"verified":False}
        ends={name:read(out/("background-"+name)/"end.json") for name in streams}
        bg=ends["planning"]["last"]["jobs"]
        counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
        held=ends["buffer"]["last"]
        motion_ids={r[k]+":tool:"+side for r in calls for k in ("invocation","setup_invocation") if r[k] for side in ("0","1")}
        scene_commands=[r["command"] for r in commands if (r["scene"],r["generation"])==(scene,generation)]
        base_shift=max((1000*dist(trace[0]["base_pos"],r["base_pos"]) for r in trace),default=None)
        frames=gate_audit(native["gate"],commands,motion_ids,scene,generation,before,after,held)
        result.update(gate=frames)
        checks=dict(api=len(calls)==spec["calls"]==len({r["invocation"] for r in calls})==len({r["framework_task"] for r in calls})
                        and all(r["api_verified"] for r in calls),
                    physical=bool(calls and all(r["physical"]["verified"] for r in calls)),
                    base_stable=bool(base_shift is not None and base_shift<=1),
                    expected_commands=set(scene_commands)==motion_ids and len(scene_commands)==4*spec["calls"],
                    per_call_load=bool(calls and all(r["load_window"]["verified"] for r in calls)),
                    common_load=activity["verified"],workers=bg>0 and not native["accel"] and all(v==bg for v in counts.values()),
                    slots=before["accel_used_slots"]==after["accel_used_slots"]==0,
                    scheduling=not native["scheduler"] and before["registered"]==after["registered"]==0,
                    buffer=frames["buffer_ok"],depth_gate=frames["verified"],
                    drained=all(ends[n]["released"] for n in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"])
        result.update(checks=checks,background_jobs=bg,kernel_counts=counts,common_load=activity,
                      max_base_mm=base_shift,physical_commands=len(scene_commands),passed=all(checks.values()))
    except Exception as error:
        result.update(error=type(error).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(error.__traceback__)])
    finally:
        save(out/"gripper-block.json",result)
    return result
