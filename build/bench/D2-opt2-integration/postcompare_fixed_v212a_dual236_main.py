"""One preregistered S2 round using the original four skill calls and one matched native guest."""
import json
import os
import signal
import subprocess
import time
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "scripts/bench")
from common import SemanticClient
from current_native_trial import qemu_runtime_identity
from exp_b_pick_place_v114 import run_pick_place_round
from fixed_trace_v114 import Observer
from postcompare_poll_v83a_receipts import read_receipts

work = Path(__file__).resolve().parent
guest = Path(sys.argv[1])
def read(p): return json.loads(p.read_text())
def save(p, value):
    with p.open("x") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
def now(): return datetime.now().astimezone().isoformat()

cfg = read(guest/"continue-run.json")
trial = work.parent/cfg["stage"]
buffer_control="--held-be-buffer" in sys.argv[2:]
batch_control="--be-batch-planning" in sys.argv[2:]
cpu_control="--four-guest-cpu" in sys.argv[2:]
browser_control="--studio-browser" in sys.argv[2:]
full_s4="--s4-full" in sys.argv[2:]
mixed=trial.name.startswith("D2-qual-mixed-")
if mixed and "--mixed-idle-control" in sys.argv[2:]:
    spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
    assert spec["kind"]=="mixed" and spec["directory"]==trial.name and not spec["formal"]
    assert spec["seed_image"]==read(trial/"seed-storage.json")["top_sha256"]
    assert spec["control_only"] and spec["load"]=="idle" and not spec["strict_s4_requested"]
    assert not any((full_s4,buffer_control,batch_control,cpu_control,browser_control))
elif full_s4 and mixed:
    spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
    assert spec["kind"]=="mixed" and spec["directory"]==trial.name and not spec["formal"]
    assert spec["seed_image"]==read(trial/"seed-storage.json")["top_sha256"]
    assert spec["strict_s4_requested"] and spec["load"]=="S4" and spec["revision"] in ("be-admission-v1","state-wire-v1")
    buffer_control=batch_control=cpu_control=browser_control=True
elif full_s4 and trial.name.startswith("D2-qual-navigation-"):
    spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
    assert spec["kind"]=="navigation" and spec["directory"]==trial.name and not spec["formal"]
    assert spec["seed_image"]==read(trial/"seed-storage.json")["top_sha256"]
    buffer_control=batch_control=cpu_control=browser_control=True
elif full_s4:
    spec,=[s for s in read(work/"postcompare-fixed-v212a-formal.json")["runs"] if s["directory"]==trial.name]
    assert spec["strict_s4_requested"] and spec["load"]=="S4"
    buffer_control=batch_control=cpu_control=browser_control=True
elif "--hold-first-idle" in sys.argv[2:]:
    spec, = [s for s in read(work/"postcompare-fixed-v212a-formal.json")["runs"] if s["directory"]==trial.name]
    assert spec["load"]=="idle" and not spec["formal"]
elif browser_control:
    spec=read(work/("browser-control-motion-order.json" if trial.name.endswith("-a3") else "browser-control-retest-order.json" if trial.name.endswith("-a2") else "browser-control-order.json"))
    assert spec["directory"]==trial.name and not spec["formal"]
elif batch_control or cpu_control:
    spec=read(work/("cpu-control-order.json" if cpu_control else "batch-control-order.json"))
    assert spec["directory"]==trial.name and not spec["formal"]
elif buffer_control:
    spec=read(work/("buffer-control-retest-order.json" if trial.name.endswith("-a2") else "buffer-control-order.json"))
    assert spec["directory"]==trial.name and not spec["formal"]
else:
    rows=read(work/"fixed-idle-order.json")["runs"]
    recovery=work/"fixed-idle-launch-recovery.json"
    if recovery.is_file():rows=rows+read(recovery)["runs"]
    spec, = [s for s in rows if s["directory"]==trial.name]
start = read(trial/"formal-start.json")
scene = start["scene"]
qemu = qemu_runtime_identity(start["guest_pid"])
assert qemu["kvm_vm_open"] and qemu["vcpu_handles"]==["0","1"] and qemu["seed_drive"]["format"]=="qcow2"
from stage_invariant_tsc_mc238 import launch_identity
launch_identity(qemu)
save(trial/"fixed-virtualization.json",qemu)
client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                      "admin",(guest/"admin-password").read_text().strip(),target="starry")
client.login()
client.instance_id=scene
assert client.runtime("GET","/api/v1/runtime")["active_instance_id"]==scene
joint = spec["group"]=="Opt1+Opt2"
assert joint==("periodic-control-accounting" in cfg["mechanisms"])
sys.path.insert(0,str(work.parent/"D2-hwaccel-verification"))
from fixed_verdict import audit
sources={"poll-read":"poll-read","accel":"worker","vision":"vision","gate":"gate","scheduler":"scheduler","feedback":"feedback","grasp-dispatch":"grasp-dispatch"}
result=dict(spec,started=now(),submitted=False,passed=False,physical_pass=False,mechanism_pass=False)
try:
    if mixed:
        from exp_d_policy import select, postflight
        assert start["kernel"]==spec["kernel"] and start["ablation"]==0
        select(guest,trial,client,spec)
    before=client.get_embodied_status()["counters"]
    if mixed:
        assert before["ablation"]==spec["policy_mask"] and before["mode"]==before["registered"]==0
    offsets={name:len(read_receipts(guest,name)) for name in sources}
    if spec.get("clearance_repair") in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
        ik_offset=len(read_receipts(guest,"ik-stop"))
    trajectory=trial/"trajectories"
    trajectory.mkdir()
    send=client.start_skill_execution
    attempts=[]
    def record_submit(skill,version,payload,request_id):
        index=len(attempts)+1
        stage=dict(step=index,skill=skill,version=version,request_id=request_id,observed=now(),submitted_ns=time.monotonic_ns())
        if skill=="semantic-navigation":
            stage["requested_navigation_goal"]=payload.get("target")
        save(trial/f"step-{index:02}-submitted.json",stage)
        attempts.append(stage)
        result["submitted"]=True
        status,body=send(skill,version,payload,request_id)
        from common import extract_execution_id
        save(trial/f"step-{index:02}-response.json",dict(status=status,execution=extract_execution_id(body) if isinstance(body,dict) else None,observed=now()))
        return status,body
    client.start_skill_execution=record_submit
    from contextlib import ExitStack
    from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
    with ExitStack() as pressure:
        pressure.enter_context(Observer(client, trial))
        if batch_control or browser_control:
            generation=client.reset_scene()
            snapshot=client.runtime("GET","/api/v1/scene-instances/"+scene+"/snapshot")
            assert snapshot["generation"]==generation
        owners=[]
        if buffer_control:
            owners.append(BufferPressure(guest,trial,reuse_pending=spec.get("retry_pending",False)))
        if batch_control:
            baseline=read(work.parent/spec["baseline"]/"fixed-result.json")
            owners.append(BatchPlanning(guest,trial,snapshot,scene,client.robot_id,baseline,spec["batch_size"]))
        if cpu_control:
            owners.append(CpuContention(guest,trial))
        if full_s4:
            import threading
            activation=threading.Event()
        for owner in owners:
            if full_s4:owner.activation=activation
            pressure.enter_context(owner)
        if browser_control:
            from postcompare_browser_v83b import StudioBrowser
            pressure.enter_context(StudioBrowser(client,cfg["port"],trial,scene))
        if full_s4:
            armed={o.directory_name:read(o.directory/"armed.json")["host_received_ns"] for o in owners}
            started_ns=time.monotonic_ns()
            save(trial/"pressure-activation.json",dict(armed_host_ns=armed,activated_host_ns=started_ns,
                  scene=scene,generation=generation,guest_pid=start["guest_pid"],readiness_budget_s=60))
            activation.set()
            deadline=started_ns/1e9+60
            for owner in owners:owner.wait_ready(deadline)
        raw=run_pick_place_round(client,spec["pair"],spec["load"],trial.name,trajectory,reset_first=not (batch_control or browser_control))
        measured_end=now()
        result["ended"]=measured_end
        save(trial/"result.json",{"experiment":"B","measured_load":spec["load"],"loads":{spec["load"]:{"rounds":[raw]}}})
    if spec.get("clearance_repair") in ("split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker"):
        records=read_receipts(guest,"ik-stop",skip_lines=ik_offset)
        save(trial/"ik-stop-during-transport.json",dict(source_sha256=cfg["diagnostic_sha256"],budget_s=cfg["solver_wall_budget_s"],
                                                       before_count=ik_offset,rows=records))
    verdict=audit(trial/"result.json")
    steps=raw["steps"]
    ids=[s["execution_id"] for s in steps if s.get("execution_id")]
    if ids and (browser_control or not verdict or not verdict["strict_pass"] or spec.get("clearance_repair") in ("placement-pose","placement-commit","placement-worker")):
        from read_motion_terminals import collect as collect_motion_terminals
        save(trial/"motion-terminals.json",collect_motion_terminals(client,trial,ids,raw["generation"]))
    # start_skill_execution returning an HTTP rejection is still a measured attempt.
    result.update(submitted=bool(attempts),executions=ids,physical_pass=bool(verdict and verdict["strict_pass"]),
                  elapsed_s=raw["wct_s"],ttfm_s=raw.get("ttfm_s"),lift_mm=raw["lift_height_mm"],
                  goal_completion=raw["gc_stage"]/4,terminal_xy_distance_mm=verdict["xy_mm"] if verdict else None,
                  final_xy_mm=verdict["xy_mm"] if verdict and verdict["strict_pass"] else None)
    after=client.get_embodied_status()["counters"]
    save(trial/"transport-mechanisms.json",dict(before=before,after=after))
    receipts={}
    for name,label in sources.items():
        receipts[name]=read_receipts(guest,name,skip_lines=offsets[name])
        save(trial/(label+"-during-transport.json"),receipts[name])
    if mixed:
        diagnostic=postflight(guest,trial,client,spec,before,after)
        result.update(policy_verified=diagnostic["passed"])
    events=[]
    for step in steps:
        eid=step.get("execution_id")
        if not eid: continue
        view=client.get_robot_execution(eid)
        assert view["execution"]["id"]==eid
        for event in view["events"]:
            payload=event.get("payload") or {}
            if not payload.get("invocation_id"): continue
            events.append(dict(execution=eid,skill=step["skill_name"],workflow=view["execution"].get("workflow_id"),
                               invocation_id=payload["invocation_id"],ability_task=payload.get("ability_task"),
                               action_id=payload.get("action_id"),sequence=event["sequence"],event=event["type"]))
            if mixed:
                failure=payload.get("error")
                events[-1].update(status=payload.get("status"), framework_task_id=payload.get("framework_task_id"),
                                  error_code=failure.get("code") if isinstance(failure,dict) else None)
            if payload.get("ability_task")=="PlanRoute" and event["type"]=="action.terminal":
                answer=payload.get("result") or {}
                goal=answer.get("resolved_target") or {}
                events[-1]["resolved_route"]=dict(route_ref=answer.get("route_ref"),target_ref=goal.get("target_ref"),
                                                   pose=goal.get("pose"))
    with (trial/"ability-invocations.jsonl").open("x") as f:
        for e in events: f.write(json.dumps(e)+"\n")
    owned={(e["invocation_id"],e["ability_task"]) for e in events}
    jobs=receipts["accel"]
    # A denied submission has no job id. Keep the failure linked to the real task.
    denied=[j for j in jobs if "admission_errno" in j or not j.get("job")]
    if denied:
        result.update(queue_verified=False,worker_jobs=sum(bool(j.get("job")) for j in jobs),
                      foreground_denials=denied,mode_before=before["mode"],mode_after=after["mode"],
                      over_budget=after["jobs_over_budget"]-before["jobs_over_budget"])
        raise ValueError("Foreground admission failed: "+", ".join(
            f"{j.get('task')} errno={j.get('admission_errno','missing job')}" for j in denied))
    required={"PlanRoute","GenerateCandidates","MoveToPosture"}
    expected={k for k in owned if k[1] in required}
    source={(j["invocation"],j["task"]) for j in jobs}
    counts=Counter(j["task"] for j in jobs)
    queue=bool(source==expected and len(source)==len(jobs)==len({j["job"] for j in jobs})
               and all(counts[t]>=n for t,n in (("PlanRoute",2),("GenerateCandidates",1),("MoveToPosture",1)))
               and all(j["terminal"]==3 and j["reaped"] and j["callback_cpu_ns"]>0 and
                       j["submitted_ns"]<=j["callback_start_ns"]<=j["callback_end_ns"]<=j["finished_ns"] for j in jobs)
               and after["accel_used_slots"]==before["accel_used_slots"]==0)
    vision=receipts["vision"]
    gates=receipts["gate"]
    captures={(e["invocation_id"]) for e in events if e["ability_task"]=="CaptureRGBD"}
    imports=after["buffer_imported_objects"]-before["buffer_imported_objects"]
    background_imports=0
    pressure_ok=True
    if buffer_control:
        bg=trial/"background-buffer"
        last=read(bg/"end.json")
        samples=[json.loads(l) for l in (bg/"samples.jsonl").read_text().splitlines()]
        start_ns=steps[0]["submit_monotonic_ns"]
        end_ns=steps[-1]["terminal_observed_monotonic_ns"]
        inside=[r for r in samples if start_ns<=r["host_received_ns"]<=end_ns]
        holding=[r for r in samples if r["phase"]=="holding"]
        baseline=read(bg/"start.json")["first_qualified"]
        background_imports=last["last"]["acquired"]
        quota={k:after[k]-before[k] for k in ("buffer_quota_rejects","buffer_reject_owner","buffer_reject_capacity")}
        pressure_ok=bool(last["released"] and inside and
             holding[0]["host_received_ns"]<start_ns and last["last"]["host_received_ns"]>end_ns and
             all(r["owner_pid"]==baseline["owner_pid"] and r["handles"]==baseline["handles"] and
                 r["task_class"]==3 and r["released"]==0 and r["held_bytes"]==background_imports*1048576 for r in inside)
             and inside[-1]["edquot"]>inside[0]["edquot"] and after["buffer_used_background"]==before["buffer_used_background"]
             and any(x>0 for x in quota.values()))
        result.update(buffer_pressure_verified=pressure_ok,held_bytes=baseline["held_bytes"],background_imports=background_imports,
                      owner_pid=baseline["owner_pid"],foreground_pressure_samples=len(inside),kernel_reject_deltas=quota,
                      timed_rejections=inside[-1]["edquot"]-inside[0]["edquot"] if inside else None)
    if batch_control:
        from audit_batch_planning import audit as audit_batches
        evidence=audit_batches(trial)
        save(trial/"batch-interval-audit.json",evidence)
        pressure_ok=pressure_ok and evidence["verified"]
        result.update(batch_planning_verified=evidence["verified"],background_jobs=evidence["background_jobs"],
                      background_paths=evidence["background_paths"],front_observed_precedence=len(evidence["foreground_precedence"]))
    if cpu_control:
        import runpy
        audit_cpu=runpy.run_path('build/bench/D2-opt2-integration/postcompare/s4-v212a-formal/dual_cpu236.py')["audit"]
        evidence=audit_cpu(trial)
        save(trial/"cpu-interval-audit.json",evidence)
        pressure_ok=pressure_ok and evidence["verified"]
        result.update(cpu_pressure_verified=evidence["verified"],cpu_threads=len(evidence["workers"]),
                      cpu_seconds_inside_skills=sum(step["background_cpu_s_lower_bound"] for step in evidence["steps"]))
    if browser_control:
        from audit_studio_browser import audit as audit_browser
        evidence=audit_browser(trial)
        save(trial/"browser-interval-audit.json",evidence)
        pressure_ok=pressure_ok and evidence["verified"]
        result.update(browser_pressure_verified=evidence["verified"],browser_counts=evidence["totals"])
    image_ok=bool(vision and {r["invocation"] for r in vision}==captures and
                  all(r["scene"]==scene and r["generation"]==raw["generation"] and r["size"]>0 for r in vision) and
                  imports==background_imports+len(vision)+sum(bool(r.get("buffer_handle")) for r in gates))
    gate_ok=bool(gates and all((r["invocation"],r["task"]) in owned and
                 (not r.get("buffer_handle") or r.get("buffer_released")) for r in gates))
    host=[json.loads(line) for line in (trial/"host-command-receipts.jsonl").open()
          if line.strip()] if (trial/"host-command-receipts.jsonl").exists() else []
    host=[r for r in host if r["scene"]==scene and r["generation"]==raw["generation"]]
    host_ids={r["command"] for r in host}
    posture_linked=any(j["task"]=="MoveToPosture" and j.get("command_id") in host_ids for j in jobs)
    if joint:
        subprocess.run([sys.executable,str(work/"verify_control_periods.py"),str(trial),"--fixed"],check=True)
        periods=read(trial/"control-period-verification.json")
        scheduler=periods["verified"]
        result.update(matched_periods=periods["matched"],reservations=periods["reservations"])
    else:
        scheduler=not receipts["scheduler"] and after["registered"]==0
    four_ids=len(ids)==len(set(ids))==4
    result.update(mechanism_pass=bool(queue and image_ok and gate_ok and scheduler and posture_linked and pressure_ok),
                  unique_four_executions=four_ids,worker_jobs=len(jobs),buffer_imports=imports,physical_host_commands=len(host),
                  queue_verified=queue,vision_verified=image_ok,gate_verified=gate_ok,
                  posture_command_linked=posture_linked,scheduler_verified=scheduler,kernel=start["kernel"],scene=scene,
                  generation=raw["generation"],held_s=verdict["physical"]["lifted_dual_contact_s"] if verdict else None,
                  settled_s=verdict["physical"]["settled_observed_s"] if verdict else None)
    result["goal_completion"]=sum(step["status"]=="completed" and
            (i<3 or result["physical_pass"]) for i,step in enumerate(steps))/4
    result["spl"]=0.0 if not result["physical_pass"] else None
    route_goals=[]
    for step in steps:
        if step["skill_name"]=="semantic-navigation":
            legs=[e["resolved_route"] for e in events if e["execution"]==step["execution_id"] and
                  (e.get("resolved_route") or {}).get("route_ref")]
            if legs: route_goals.append(legs[-1])
    if len(route_goals)==2 and all((r.get("pose") or {}).get("frame_id")=="world" for r in route_goals):
        import math
        with Path(raw["trajectory_file"]).open() as trace: initial=json.loads(next(trace))["base_pos"][:2]
        goals=[r["pose"]["position_m"][:2] for r in route_goals]
        ideal=math.dist(initial,goals[0])+math.dist(goals[0],goals[1])
        distance=raw.get("path_length_m")
        result.update(ideal_route_m=ideal,path_length_m=distance,route_goals=route_goals)
        if result["physical_pass"] and ideal>0 and distance is not None:
            result["spl"]=ideal/max(ideal,distance)
    result["passed"]=bool(result["physical_pass"] and result["mechanism_pass"] and four_ids)
    if mixed and spec.get("paired_close"):
        inside = [j for j in gates if j["task"]=="CloseUntilContact" and j["boundary"]=="motion"]
        started = trial/"paired-starts.jsonl"
        pairs = [json.loads(s) for s in started.read_text().splitlines()] if started.exists() else []
        refs = {j["reference"] for j in inside}
        valid = bool(pairs and len(inside)==len(refs)==len(pairs)*2 and
                     {name for r in pairs for name in r["started_sim_s"]}==refs and
                     all(r["scene"]==scene and r["generation"]==raw["generation"] and
                         r["invocation"] in {j["invocation"] for j in inside} and
                         set(r["started_sim_s"])==set(r["arrivals_ns"])=={r["invocation"]+":tool:"+i for i in "01"} and
                         len(set(r["started_sim_s"].values()))==1 and all(v is not None for v in r["started_sim_s"].values())
                         for r in pairs))
        result.update(paired_start_verified=valid,paired_closes=len(pairs))
        result["passed"]=bool(result["passed"] and valid)
except Exception as error:
    import traceback
    result["review_frames"] = [dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                               for f in traceback.extract_tb(error.__traceback__)]
    try:
        failed_loads = {}
        for end in sorted(trial.glob("background-*/end.json")):
            receipt = read(end)
            if receipt.get("released",receipt.get("ok")) is False:
                failed_loads[end.parent.name] = (receipt.get("last") or {}).get("phase","failed")
        result["failed_loads"] = failed_loads
        if (trial/"result.json").is_file() and "elapsed_s" not in result:
            observed = audit(trial/"result.json")
            if observed:
                raw = read(trial/"result.json")["loads"][spec["load"]]["rounds"][0]
                result.update(physical_pass=bool(observed["strict_pass"]),elapsed_s=raw["wct_s"],
                              lift_mm=raw["lift_height_mm"],terminal_xy_distance_mm=observed["xy_mm"],
                              final_xy_mm=observed["xy_mm"] if observed["strict_pass"] else None,
                              executions=[step["execution_id"] for step in raw["steps"] if step.get("execution_id")])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as evidence_error:
        result["evidence_read_error"] = type(evidence_error).__name__
    result["review_reason"]=type(error).__name__+": "+str(error)[:180] if isinstance(error,(ValueError,AssertionError,KeyError)) else type(error).__name__
finally:
    result["archived_at"]=now()
    if spec.get("step_trace"):
        result["trace_recorded"]=bool(list(trial.glob("contact-trace-*/meta.json"))
                                      and not (trial/"contact-trace-errors.jsonl").exists())
        result["passed"]=bool(result["passed"] and result["trace_recorded"])
    save(trial/"fixed-result.json",result)
    if mixed:
        save(trial/"measurement.json",dict(result,passed=bool(result["passed"] and result.get("policy_verified")),
             scope="idle control and separate postflight only" if spec.get("control_only") else "physical, four loads and separate postflight only",formal=False))
    route_plan = work/"s4-route-block-order.json"
    if result.get("passed") and route_plan.is_file():
        matches = [r for r in read(route_plan)["runs"] if r["parent"]==trial.name]
        if matches:
            route_spec, = matches
            try:
                from native_s4_route_block import run as run_route_block
                run_route_block(guest,trial,route_spec)
            except Exception as error:
                import traceback
                save(trial/"s4-route-block-error.json",dict(parent=trial.name,directory=route_spec["directory"],
                     error=type(error).__name__,frames=[dict(file=Path(x.filename).name,line=x.lineno,function=x.name) for x in traceback.extract_tb(error.__traceback__)]))
    from release_native_trial import release_native_trial
    release_native_trial(work,guest,trial)
if not result["passed"]:
    raise SystemExit("Fixed round requires examination")
