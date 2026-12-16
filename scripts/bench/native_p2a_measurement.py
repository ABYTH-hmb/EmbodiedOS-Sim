"""Exp-C/F3: injected stall, real recovery and frame-to-command proof in one guest."""
from contextlib import ExitStack
from math import dist
from pathlib import Path
import threading
import time
import traceback

from common import TrajectorySampler
from current_native_trial import qemu_runtime_identity
from native_arm_measurement import source, call
from native_measurement import audit_case, lines, policy, read, run_case, save
from native_s4_candidate_observation import candidate_input, candidate_metrics, candidate_proof
from native_s4_gripper_block import physical, reached
from native_s4_locate_observation import verify_locate
from s4_buffer_host import BufferPressure, CpuContention


def plan(folder, loc, invoke):
    payload=candidate_input(loc["debug"])
    save(folder/"GenerateCandidates-input.json",payload)
    begin=time.monotonic_ns()
    api=invoke("grasp_planning","GenerateCandidates",payload)
    end=time.monotonic_ns()
    candidate=candidate_metrics(1,begin,end,api,payload)
    save(folder/"GenerateCandidates.json",dict(response=api,row=candidate))
    return candidate


def setup(client, trial, mode):
    folder=trial/(mode+"-setup")
    folder.mkdir()
    tools=[dict(tool_ref="component://tool/"+side,target_position_m=0.0,maximum_force_n=60,hold=False)
           for side in ("left","right")]
    api=call(client,folder,[],"end_effector","SetOpening",dict(tools=tools))
    assert reached(api,0.0)
    time.sleep(.5)


def execute(client,guest,trial,mode,gen,rows,run_case):
    # No motion between the injected frame and a successful new capture and plan.
    stale=run_case(client,guest,trial,mode,True,gen)
    rows.append(stale)
    err=read(trial/(mode+"-stale")/"locate.json")["debug"].get("error") or {}
    assert not stale["target_matches"] and stale["status"]=="failed" and err.get("code")=="VISION_REJECTED"
    time.sleep(.5)
    row=run_case(client,guest,trial,mode,False,gen,planner=plan)
    rows.append(row)
    folder=trial/(mode+"-fresh")
    assert row["target_matches"] and row["status"]=="succeeded" and row["capture"]["sequence"]>stale["capture"]["sequence"]
    planned=read(folder/"GenerateCandidates.json")
    assert planned["row"]["target_matches"] and planned["row"]["status"]=="succeeded"
    chosen=next(c for c in planned["response"]["debug"]["result"]["candidates"] if c["strategy"]=="direct_bilateral")
    assert chosen["observation_revision"]==row["revision"]
    commands=[]
    opened=call(client,folder,commands,"end_effector","SetOpening",dict(tools=chosen["opening_setpoints"]))
    row["open"]=commands[0]
    targets={t["target_position_m"] for t in chosen["opening_setpoints"]}
    assert len(targets)==1 and reached(opened,next(iter(targets)))
    time.sleep(.65)


def audit_pair(trial,group,stale,row,streams,trace,pressure,host):
    mode=row["mode"]
    folder=trial/(mode+"-fresh")
    gates=streams["gate"]
    before=audit_case(stale,streams,trace,group,pressure)
    fresh=audit_case(row,streams,trace,group,pressure)
    src,=[g for g in gates if g["invocation"]==row["invocation"]]
    old,=[g for g in gates if g["invocation"]==stale["invocation"]]
    located=read(folder/"locate.json")["debug"]
    proof=verify_locate(row,src["scene"],src["generation"],group,gates,streams["scheduler"],trace,mode=mode)
    plan_result=read(folder/"GenerateCandidates.json")
    job=plan_result["row"]
    candidate=candidate_proof(job,located,streams["accel"],streams["issued-clearance"],[src],proof,src["scene"],src["generation"])
    meta,=[s for s in streams["candidate-source"] if s["invocation"]==job["invocation"]]
    chosen=next(x for x in plan_result["response"]["debug"]["result"]["candidates"] if x["strategy"]=="direct_bilateral")
    opening=read(folder/"SetOpening.json")
    op=opening["row"]
    target=chosen["opening_setpoints"][0]["target_position_m"]
    matched=bool(opening["response"]["debug"]["input"]["tools"]==chosen["opening_setpoints"]
                 and chosen["observation_revision"]==row["revision"] and reached(opening["response"],target))
    linked=bool(meta["allowed"] and meta["mode"]==("user" if mode=="user" else "enforce")
                and meta["source_invocation"]==row["invocation"] and not meta["exceeds_limit"]
                and 0<=meta["age_upper_ns"]<=1_500_000_000 and meta["target_revision"]==row["revision"]
                and all(meta[k]==src[k] for k in ("robot","scene","generation","sequence","host_capture_ns",
                        "sha256","capture_earliest_ns","capture_latest_ns")))
    res=physical(trace,host,op["invocation"],src["scene"],src["generation"],op["begin_ns"],op["end_ns"],target)
    matched_host=[r for r in host if op["begin_ns"]<=r["received_ns"]<=op["end_ns"]]
    first=min(r["received_ns"] for r in matched_host)
    moves={r["reference"]:r for r in gates if r["invocation"]==op["invocation"]}
    fresh_moves=bool(len(moves)==len(matched_host)==2 and all(
        e["command"] in moves and moves[e["command"]]["allowed"] and moves[e["command"]]["mode"]==mode
        and moves[e["command"]].get("runtime_ack") and moves[e["command"]].get("post_request_motion")
        and moves[e["command"]]["buffer_released"] and 0<=moves[e["command"]]["age_upper_ns"]<=1_500_000_000
        and 0<=e["received_ns"]-moves[e["command"]]["host_capture_ns"]<=1_500_000_000 for e in matched_host))
    window=[r for r in trace if stale["capture_begin_ns"]<=r["t_ns"]<row["capture_begin_ns"]]
    joints=[k for k in window[0]["joints"] if "_arm_joint" in k]
    drift=max(dist(x["base_pos"],window[0]["base_pos"]) for x in window)
    yaw=max(abs(x["base_yaw"]-window[0]["base_yaw"]) for x in window)
    angular=max(abs(x["joints"][k]-window[0]["joints"][k]) for x in window for k in joints)
    clamp=max(abs(x["joints"][k]-window[0]["joints"][k]) for x in window for k in ("left_tote_clamp_joint","right_tote_clamp_joint"))
    movement=next(x["t_ns"] for x in trace if op["begin_ns"]<=x["t_ns"]<=op["end_ns"] and any(
            x["joints"][side+"_tote_clamp_joint"]-pos["start_m"]>.001 for side,pos in res["joints"].items()))
    no_stale=bool(not any(stale["capture_begin_ns"]<=r["received_ns"]<op["begin_ns"] for r in host)
                  and not any(x.get("source_invocation")==stale["invocation"] for x in streams["candidate-source"])
                  and all(stale["vision_job_delta"][k]==0 for k in stale["vision_job_delta"]))
    counts={k:sum(row["capture_begin_ns"]<=v["host_received_ns"]<=op["end_ns"] for v in vs) for k,vs in pressure.items()}
    checks=dict(stall=before["verified"],recapture=fresh["verified"] and src["sequence"]>old["sequence"]
             and src["host_capture_ns"]>old["host_capture_ns"] and old["generation"]==src["generation"],
             same_plan=linked and matched and candidate["source_verified"] and candidate["worker_verified"],
             actuation=res["verified"] and first<=movement and fresh_moves,
             no_misoperation=no_stale and drift<.001 and yaw<.005 and clamp<.001 and angular<.005 and window[-1]["in_hold"],
             pressure=all(counts.values()))
    return dict(verified=all(checks.values()),checks=checks,mode=mode,stale=before,recovery=fresh,
                stale_trials=1,stale_plans_or_commands=int(not no_stale),stale_base_mm=drift*1000,stale_yaw_rad=yaw,
                stale_arm_rad=angular,stale_clamp_mm=clamp*1000,stale_samples=len(window),pressure_samples=counts,
                candidate_job=candidate["worker_job"],planner=job["invocation"],opening=op["invocation"],
                initial_sequence=old["sequence"],new_sequence=src["sequence"],source_sha256=src["sha256"],
                captured_ns=src["host_capture_ns"],candidate_age_upper_ms=meta["age_upper_ns"]/1e6,
                command_ages_ms=[(e["received_ns"]-moves[e["command"]]["host_capture_ns"])/1e6 for e in matched_host],
                host_command_ns=first,first_motion_ns=movement,physical=res,
                p2a_command_ms=(first-src["host_capture_ns"])/1e6,p2a_motion_ms=(movement-src["host_capture_ns"])/1e6)


def workflow(client,guest,trial,spec):
    from scheduler_receipts import read_receipts
    start=read(trial/"formal-start.json")
    machine=qemu_runtime_identity(start["guest_pid"])
    assert machine["kvm_vm_open"] and machine["vcpu_handles"]==["0"] and not spec["formal"]
    assert start["load"]==spec["load"]=="CPU+memory" and not client.get_device().get("current_execution_id")
    gen=client.reset_scene()
    eid,snap=source(client,trial,gen)
    assert snap["generation"]==gen and snap["instance_id"]==start["scene"]
    before=client.get_embodied_status()["counters"]
    offsets={k:len(read_receipts(guest,k)) for k in ("accel","gate","vision","scheduler","issued-clearance","candidate-source")}
    save(trial/"p2a-start.json",dict(counters=before,offsets=offsets,execution=eid,generation=gen))
    activation=threading.Event()
    sampler=TrajectorySampler(client,trial/"trajectory.jsonl",hz=25)
    loads=[BufferPressure(guest,trial,reuse_pending=True),CpuContention(guest,trial)]
    out=dict(passed=False,scene=start["scene"],generation=gen,setup_execution=eid,cases=[],pairs=[])
    try:
        with ExitStack() as stack:
            for obj in loads:
                obj.activation=activation
                stack.enter_context(obj)
            activation.set()
            deadline=time.monotonic()+60
            for obj in loads:
                obj.wait_ready(deadline)
            sampler.start()
            try:
                time.sleep(.75)
                for i,mode in enumerate(spec["controls"]):
                    if i:
                        setup(client,trial,mode)
                    runner=run_case
                    if spec.get("protocol")=="guest_verify":
                        from p2a_local_driver import guest_case
                        runner=guest_case
                    execute(client,guest,trial,mode,gen,out["cases"],runner)
            finally:
                trace=sampler.stop()
    except Exception as exc:
        out.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        policy(guest,"kernel",False)
        after=client.get_embodied_status()["counters"]
        streams={k:read_receipts(guest,k,skip_lines=n) for k,n in offsets.items()}
        save(trial/"p2a-after.json",dict(counters=after,streams=streams))
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal",
                                           "buffer_imported_objects","vision_frame_accepts","vision_frame_rejects")}
    out["counts"]=counts
    if out.get("error"):
        return out
    try:
        host=[x for x in lines(trial/"host-command-receipts.jsonl") if x["received_ns"]>=trace[0]["t_ns"]]
        pressure={name:[r for r in lines(trial/("background-"+name)/"samples.jsonl") if r["phase"]==phase]
                  for name,phase in (("buffer","holding"),("cpu","working"))}
        for idx in (0,2):
            out["pairs"].append(audit_pair(trial,spec["group"],*out["cases"][idx:idx+2],streams,trace,pressure,host))
        bg=read(trial/"background-buffer/end.json")
        held=bg["last"]
        gates=streams["gate"]
        mode_counts=[x for x in gates if x["mode"]=="kernel"]
        n=len(trace)
        hz=(n-1)*1e9/(trace[-1]["t_ns"]-trace[0]["t_ns"])
        checks=dict(pairs=len(out["pairs"])==2 and all(p["verified"] for p in out["pairs"]),
            scene=20<=hz<=50 and all(x["instance_id"]==start["scene"] and x["generation"]==gen and x["tote_observed"]
                and not x["left_contact"] and not x["right_contact"] and dist(x["base_pos"],trace[0]["base_pos"])<=.001 for x in trace),
            commands=len(host)==6 and len({h["command"] for h in host})==6 and all(
                (h["scene"],h["generation"])==(start["scene"],gen) for h in host),
            planning=len(streams["candidate-source"])==len(streams["accel"])==2 and all(counts[k]==2 for k in
                    ("accel_worker_grants","accel_worker_finishes","accel_terminal")),
            counters=counts["vision_frame_rejects"]==1 and counts["vision_frame_accepts"]==1+sum(bool(g["allowed"]) for g in mode_counts),
            buffer=held["acquired"]==held["released"] and len(streams["vision"])==8 and len(gates)==10
                and counts["buffer_imported_objects"]==len(streams["vision"])+len(gates)+held["acquired"],
            balanced=all(before[k]==after[k] for k in ("registered","buffer_objects","buffer_used_sensor","accel_used_slots","buffer_closing_bytes")),
            drained=bg["released"] and read(trial/"background-cpu/end.json")["released"])
        out.update(passed=all(checks.values()),checks=checks,hz=hz,samples=n)
    except Exception as exc:
        out.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    return out
