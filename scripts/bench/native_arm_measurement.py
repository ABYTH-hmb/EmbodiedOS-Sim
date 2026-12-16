"""Exp-A S4: measure canonical travel after the stock grasp-clearance setup."""
from contextlib import ExitStack
import math
from pathlib import Path
import threading
import time
import traceback

from audit_full_s4 import common_activity
from common import TrajectorySampler, fixed_skill_steps, extract_execution_id
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from native_measurement import read, save, lines
from native_s4_candidate_observation import candidate_input, candidate_metrics, candidate_proof
from native_s4_design_chain import pressure_streams
from native_s4_locate_observation import locate_metrics, verify_locate
from native_s4_route_block import call_pressure_windows
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def source(client, trial, generation):
    step=fixed_skill_steps(client.skill_versions)[0]
    code,reply=client.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],trial.name+"-setup")
    eid=extract_execution_id(reply)
    save(trial/"source-request.json",dict(step=step,status=code,execution=eid))
    assert code in (200,201,202) and eid
    nav=client.wait_robot_execution(eid,timeout=client.exec_timeout)
    save(trial/"source-navigation.json",nav)
    assert nav["execution"]["status"].lower()=="completed"
    snap=client.get_mujoco_snapshot()
    assert snap["instance_id"]==client.instance_id and snap["generation"]==generation
    return eid,snap


def call(client,trial,rows,role,task,payload):
    save(trial/(task+"-input.json"),payload)
    begin=time.monotonic_ns()
    api=client.run_ability_debug(role,task,payload,timeout=max(client.ability_timeout,120))
    end=time.monotonic_ns()
    dbg=api.get("debug") or {}
    row=dict(task=task,invocation=dbg.get("invocation_id"),framework_task=dbg.get("framework_task_id"),
             status=api.get("status"),begin_ns=begin,end_ns=end,wall_s=(end-begin)/1e9,elapsed_s=api.get("elapsed_s"))
    rows.append(row)
    save(trial/(task+".json"),dict(row=row,response=api))
    assert row["status"]=="succeeded" and row["invocation"] and row["invocation"]==api.get("debug_id") and row["framework_task"]
    return api


def run_sequence(client,trial,rows):
    loc=next(c for c in default_ability_cases() if c["task_name"]=="LocateObject")
    located=call(client,trial,rows,loc["role"],"LocateObject",loc["input"])["debug"]
    payload=candidate_input(located)
    candidates=call(client,trial,rows,"grasp_planning","GenerateCandidates",payload)["debug"]["result"]["candidates"]
    chosen=next(c for c in candidates if c["strategy"]=="direct_bilateral")
    assert chosen["observation_revision"]==payload["target_revision"]
    call(client,trial,rows,"end_effector","SetOpening",dict(tools=chosen["opening_setpoints"]))
    command=dict(targets=chosen["clearance_poses"],coordination="synchronized",purpose="clearance",
                 object_ref=payload["object_ref"],candidate_id=chosen["candidate_id"],
                 target_revision=payload["target_revision"],maximum_speed_mps=.15,required_contact_tools=[])
    call(client,trial,rows,"manipulator_motion","MoveEndEffector",command)
    time.sleep(.35)
    call(client,trial,rows,"manipulator_motion","MoveToPosture",dict(posture="travel"))
    time.sleep(1.2)


def evaluate(client,trial,spec,out,trace,native,streams,commands,before,after):
    rows=out["calls"]
    scene=out["scene"]
    generation=out["generation"]
    loc,gen,opening,clear,posture=rows
    def api(row):
        return read(trial/(row["task"]+".json"))["response"]
    for r,window in zip(rows,call_pressure_windows(rows,streams)):
        r["load"]=window
    gates=native["gate"]
    schedules=native["scheduler"]
    jobs=native["accel"]
    target=read(trial/"LocateObject-input.json")["object_ref"]
    obs=locate_metrics(1,loc["begin_ns"],loc["end_ns"],api(loc),scene,generation,client.robot_id,target)
    verified=verify_locate(obs,scene,generation,spec["group"],gates,schedules,trace)
    src=[e for e in gates if e["invocation"]==loc["invocation"]]
    candidate=candidate_metrics(1,gen["begin_ns"],gen["end_ns"],api(gen),read(trial/"GenerateCandidates-input.json"))
    proof=candidate_proof(candidate,api(loc)["debug"],jobs,native["issued-clearance"],src,verified,scene,generation)
    guard=[e for e in native["grasp-dispatch"] if e["invocation"]==clear["invocation"]]
    request=read(trial/"MoveEndEffector-input.json")
    current=bool(len(guard)==len(src)==1 and guard[0]["allowed"] and guard[0]["scene"]==scene
        and guard[0]["generation"]==generation and guard[0]["candidate_invocation"]==gen["invocation"]
        and guard[0]["candidate"]==request["candidate_id"] and guard[0]["locate_invocation"]==loc["invocation"]
        and guard[0]["source_sha256"]==src[0]["sha256"] and guard[0]["source_sequence"]==src[0]["sequence"])
    p=posture["invocation"]
    key=p+":command"
    expected={opening["invocation"]+":tool:"+s for s in ("0","1")}|{clear["invocation"]+":command",key}
    actual=[e for e in commands if loc["begin_ns"]<=e["received_ns"]<=trace[-1]["t_ns"]]
    motion=[e for e in gates if e["boundary"]=="motion"]
    authorized={e["reference"]:e for e in motion}
    host=bool(len(actual)==len(motion)==4 and set(authorized)=={e["command"] for e in actual}==expected
              and all(e["scene"]==scene and e["generation"]==generation and e["robot"]==client.robot_id
                and authorized[e["command"]].get("runtime_ack") and
                0<=e["received_ns"]-authorized[e["command"]]["host_capture_ns"]<=1_500_000_000 for e in actual))
    posts=[e for e in actual if e["command"]==key]
    post_jobs=[e for e in jobs if e["invocation"]==p]
    ok_job=bool(len(post_jobs)==1 and post_jobs[0]["task"]=="MoveToPosture" and post_jobs[0]["task_class"]==0
        and post_jobs[0]["command_id"]==key and post_jobs[0]["terminal"]==3 and post_jobs[0]["reaped"]
        and post_jobs[0]["callback_cpu_ns"]>0 and 0<post_jobs[0]["submitted_ns"]<=post_jobs[0]["callback_start_ns"]
        <=post_jobs[0]["callback_end_ns"]<=post_jobs[0]["finished_ns"])
    reservations=[e for e in schedules if e.get("invocation")==p]
    sched=not schedules if spec["group"]=="Opt2" else bool(len(reservations)==1 and all(
        e["registered"] and e["unregistered"] and e["task_class"]==0 and e["start_ns"]<e["end_ns"] for e in reservations))
    begin,end=posture["begin_ns"],posture["end_ns"]
    arm=[s+"_arm_joint"+str(j) for s in ("left","right") for j in range(1,8)]
    initial=next(x for x in reversed(trace) if x["t_ns"]<=begin)["joints"]
    final=next(x for x in trace if x["t_ns"]>=end+350_000_000)["joints"]
    section=[x for x in trace if begin<=x["t_ns"]<=end]
    hz=(len(section)-1)*1e9/(section[-1]["t_ns"]-section[0]["t_ns"])
    travel={s:max(abs(initial[k]-final[k]) for k in arm if k.startswith(s)) for s in ("left","right")}
    rms=lambda joints:math.sqrt(sum(joints[k]**2 for k in arm)/len(arm))
    first=next((x["t_ns"] for x in section if max(abs(x["joints"][k]-initial[k]) for k in arm)>.005),None)
    physical=dict(max_delta_rad=travel,start_rms_rad=rms(initial),end_rms_rad=rms(final),hz=hz,samples=len(section),
                  call_to_motion_s=(first-begin)/1e9 if first else None,
                  call_to_command_s=(posts[0]["received_ns"]-begin)/1e9 if posts else None)
    common=common_activity(dict(execution_id=trial.name,skill_name="MoveToPosture",submit_monotonic_ns=loc["begin_ns"],
                           terminal_observed_monotonic_ns=end),streams)
    ends={name:read(trial/("background-"+name)/"end.json") for name in streams}
    held=ends["buffer"]["last"]
    bg=ends["planning"]["last"]["jobs"]
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal",
                                           "buffer_imported_objects","vision_frame_accepts","vision_frame_rejects")}
    checks=dict(source=bool(proof["source_verified"] and candidate["target_matches"] and proof["worker_verified"]),
        clearance=current,commands=host,unique=len({e["invocation"] for e in rows})==len({e["framework_task"] for e in rows})==5,
        gate=all(e["allowed"] and e["buffer_released"] and e["mode"]=="kernel" and e["scene"]==scene
                 and e["generation"]==generation and 0<=e["age_upper_ns"]<=1_500_000_000 for e in gates),
        travel=bool(api(posture)["debug"]["result"]["posture"]=="travel" and 20<=hz<=50 and len(posts)==1
                    and first and begin<=posts[0]["received_ns"]<=first<=end and min(travel.values())>.05 and rms(final)<rms(initial)),
        stable=all(x["instance_id"]==scene and x["generation"]==generation and x["tote_observed"] and
                   not x["left_contact"] and not x["right_contact"] and math.dist(trace[0]["base_pos"],x["base_pos"])<=.001 for x in trace),
        workers=bool(bg and ok_job and len(jobs)==2 and all(counts[k]==bg+2 for k in
                ("accel_worker_grants","accel_worker_finishes","accel_terminal"))),
        scheduling=sched,buffer=held["released"]==held["acquired"] and
                counts["buffer_imported_objects"]==held["acquired"]+len(gates),
        balanced=all(before[k]==after[k] for k in ("registered","buffer_used_sensor","buffer_objects","accel_used_slots","buffer_closing_bytes")),
        drained=all(ends[n]["released"] for n in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"],
        load=bool(common["verified"] and posture["load"]["verified"]))
    out.update(passed=all(checks.values()),checks=checks,physical=physical,background_jobs=bg,counts=counts,
               source_proof=proof,common_load=common,posture_job=post_jobs,posture_schedule=reservations)


def arm(client,guest,trial,spec):
    if spec.get("protocol")=="matched-s4-supplement-v1":
        from native_s4_matched_abilities import qualify
        return qualify(client,guest,trial,spec)
    from scheduler_receipts import read_receipts
    start=read(trial/"formal-start.json")
    cfg=read(guest/"continue-run.json")
    machine=qemu_runtime_identity(start["guest_pid"])
    assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0"] and not spec["formal"]
    assert start["load"]==spec["load"]=="S4" and start["ability"]==spec["ability"]=="MoveToPosture"
    assert not client.get_device().get("current_execution_id")
    gen=client.reset_scene()
    eid,snap=source(client,trial,gen)
    reference=read(trial.parent/spec["reference_workflow"]/"fixed-result.json")
    assert reference["passed"] and reference["group"]==spec["group"]
    before=client.get_embodied_status()["counters"]
    offsets={k:len(read_receipts(guest,k)) for k in ("accel","gate","scheduler","issued-clearance","grasp-dispatch")}
    save(trial/"arm-start.json",dict(counters=before,offsets=offsets,execution=eid,generation=gen))
    sampler=TrajectorySampler(client,trial/"trajectory.jsonl",hz=25)
    loads=[BufferPressure(guest,trial,reuse_pending=True),BatchPlanning(guest,trial,snap,start["scene"],client.robot_id,
           reference,spec["batch_size"]),CpuContention(guest,trial)]
    activation=threading.Event()
    out=dict(passed=False,scene=start["scene"],generation=gen,setup_execution=eid,calls=[])
    try:
        with ExitStack() as stack:
            for owner in loads:
                owner.activation=activation
                stack.enter_context(owner)
            stack.enter_context(StudioBrowser(client,cfg["port"],trial,start["scene"]))
            deadline=time.monotonic()+60
            activation.set()
            for owner in loads:
                owner.wait_ready(deadline)
            sampler.start()
            try:
                time.sleep(1.0)
                run_sequence(client,trial,out["calls"])
            finally:
                trace=sampler.stop()
    except Exception as exc:
        out.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    after=client.get_embodied_status()["counters"]
    native={k:read_receipts(guest,k,skip_lines=n) for k,n in offsets.items()}
    save(trial/"arm-after.json",dict(counters=after,streams=native))
    if "error" not in out:
        try:
            evaluate(client,trial,spec,out,trace,native,pressure_streams(trial),lines(trial/"host-command-receipts.jsonl"),before,after)
        except Exception as exc:
            out.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    return out
