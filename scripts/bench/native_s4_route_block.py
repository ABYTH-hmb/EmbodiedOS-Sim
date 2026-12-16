"""Measure preregistered native PlanRoute calls in a fresh scene generation under the four real loads."""
from contextlib import ExitStack
from datetime import datetime
import json
from math import dist
from pathlib import Path
import sys
import subprocess
import threading
import time

from audit_full_s4 import common_activity, reports
from common import SemanticClient, TrajectorySampler
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def run(guest, trial, spec):
    work = trial.parent / "D2-opt2-integration"
    sys.path.insert(0, str(work))
    from scheduler_receipts import read_receipts
    start = read(trial / "formal-start.json")
    cfg = read(guest / "continue-run.json")
    assert trial.name == spec["parent"] == cfg["stage"]
    reference = trial.parent/spec["reference_trial"] if "reference_trial" in spec else trial
    parent = read(reference/"fixed-result.json")
    assert parent["passed"] and parent["directory"]==reference.name and parent["clearance_repair"]==cfg["clearance_revision"]==spec["revision"]
    assert parent["group"] == spec["group"] and start["guest_pid"] == int((guest/"run/pid").read_text())
    assert (spec["group"] == "Opt1+Opt2") == ("periodic-control-accounting" in cfg["mechanisms"])
    if reference != trial:
        ref_start=read(reference/"formal-start.json")
        assert read(reference/"priority-verdict.json")["passed"] and read(reference/"exp_a/scene-release.json")["guest_released"]
        assert all(start[k]==ref_start[k] for k in ("resources","kernel","mechanisms","layout","seed","scene_key","gate","delay_ms"))
        assert read(trial/"seed-storage.json")["top_sha256"]==read(reference/"seed-storage.json")["top_sha256"]
        assert read(reference/"runtime-clearance-version.json")==read(trial/"runtime-clearance-version.json")
    machine = qemu_runtime_identity(start["guest_pid"])
    assert machine["kvm_vm_open"] and machine["vcpu_handles"] == ["0"]
    out = trial.parent / spec["directory"]
    out.mkdir()
    save(out/"registered.json", spec)
    client = SemanticClient("http://127.0.0.1:"+str(cfg["port"]), "http://127.0.0.1:"+str(cfg["physics_port"]),
                            "admin", (guest/"admin-password").read_text().strip(), target="starry")
    client.login()
    scene = start["scene"]
    client.instance_id = scene
    if reference != trial:
        original_generation=start["generation"]
        assert original_generation+1==parent["generation"]
        assert client.reset_scene()==parent["generation"]
    generation = client.reset_scene()
    snap = client.runtime("GET", "/api/v1/scene-instances/"+scene+"/snapshot")
    assert generation == parent["generation"]+1 == snap["generation"]
    ability=spec["ability"]
    assert ability in ("PlanRoute","GetRobotState","LocateObject","CaptureRGBD","GenerateCandidates")
    if ability=="GenerateCandidates":
        from common import fixed_skill_steps,extract_execution_id
        from native_s4_candidate_observation import candidate_input,candidate_metrics
        case=dict(task_name=ability,role="grasp_planning",input={})
        locate_case=next(c for c in default_ability_cases() if c["task_name"]=="LocateObject")
        step=fixed_skill_steps(client.skill_versions)[0]
        code,reply=client.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],out.name+"-setup")
        execution=extract_execution_id(reply)
        assert code in (200,201,202) and execution
        nav=client.wait_robot_execution(execution,timeout=client.exec_timeout)
        save(out/"source-navigation.json",nav)
        assert nav["execution"]["status"].lower()=="completed"
        snap=client.runtime("GET","/api/v1/scene-instances/"+scene+"/snapshot")
        assert snap["generation"]==generation
    else:
        case = next(c for c in default_ability_cases() if c["task_name"]==ability)
    save(out/"start.json", dict(scene=scene,generation=generation,case=case,robot=client.robot_id,guest_pid=start["guest_pid"],
                                kernel=start["kernel"],resources=start["resources"],seed=read(trial/"seed-storage.json")["top_sha256"]))
    before = client.get_embodied_status()["counters"]
    save(out/"counters-before.json",before)
    prior = len(read_receipts(guest,"accel"))
    if ability in ("LocateObject","GenerateCandidates"):
        gate_offset=len(read_receipts(guest,"gate"))
    if ability in ("GetRobotState","LocateObject","CaptureRGBD","GenerateCandidates"):
        sched_offset=len(read_receipts(guest,"scheduler"))
    if ability=="CaptureRGBD":
        vision_offset=len(read_receipts(guest,"vision"))
        (trial/"sensor-series").mkdir()
    if ability=="GenerateCandidates":
        issue_offset=len(read_receipts(guest,"issued-clearance"))
    activation = threading.Event()
    loads = [BufferPressure(guest,out,reuse_pending=True),
             BatchPlanning(guest,out,snap,scene,client.robot_id,parent,spec["batch_size"]),CpuContention(guest,out)]
    sampler = TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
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
            time.sleep(0.4)
            for idx in range(1,spec["calls"]+1):
                payload=case["input"]
                if ability=="GenerateCandidates":
                    loc_start=time.monotonic_ns()
                    source=client.run_ability_debug(locate_case["role"],"LocateObject",locate_case["input"],timeout=client.ability_timeout)
                    loc_end=time.monotonic_ns()
                    save(out/f"source-{idx:02}.json",dict(begin_ns=loc_start,end_ns=loc_end,response=source))
                    if source["status"]!="succeeded":
                        break
                    payload=candidate_input(source["debug"])
                    save(out/f"input-{idx:02}.json",payload)
                save(out/f"submission-{idx:02}.json",dict(index=idx,at=datetime.now().astimezone().isoformat(),
                                                        task=case["task_name"],scene=scene,generation=generation))
                if ability=="CaptureRGBD":
                    per_capture=trial/"sensor-series"/f"{idx:02}-CaptureRGBD"
                    per_capture.mkdir()
                    before_frame=client.get_embodied_status()["counters"]
                begin=time.monotonic_ns()
                answer=client.run_ability_debug(case["role"],case["task_name"],payload,timeout=client.ability_timeout)
                end=time.monotonic_ns()
                save(out/f"call-{idx:02}.json",dict(start_ns=begin,end_ns=end,response=answer))
                if ability=="GenerateCandidates":
                    row=candidate_metrics(idx,begin,end,answer,payload)
                elif ability=="CaptureRGBD":
                    from native_s4_capture_observation import capture_metrics
                    save(per_capture/"capture-result.json",dict(scene=scene,before=before_frame,
                         after=client.get_embodied_status()["counters"],capture=answer))
                    row=capture_metrics(idx,begin,end,answer)
                elif ability=="GetRobotState":
                    from native_s4_state_observation import state_metrics
                    row=state_metrics(idx,begin,end,answer,generation,client.robot_id)
                elif ability=="LocateObject":
                    from native_s4_locate_observation import locate_metrics
                    row=locate_metrics(idx,begin,end,answer,scene,generation,client.robot_id,case["input"]["object_ref"])
                else:
                    row = call_metrics(idx,begin,end,answer,case)
                if row["status"]!="succeeded" or not row["target_matches"]:
                    break
            time.sleep(0.4)
        finally:
            sampler.stop()
    after=client.get_embodied_status()["counters"]
    save(out/"counters-after.json",after)
    workers=read_receipts(guest,"accel",skip_lines=prior)
    save(out/"foreground-workers.json",workers)
    if ability in ("GetRobotState","LocateObject","CaptureRGBD","GenerateCandidates"):
        save(out/"scheduler-window.json",read_receipts(guest,"scheduler",skip_lines=sched_offset))
        if ability=="GenerateCandidates":
            save(out/"issued-window.json",read_receipts(guest,"issued-clearance",skip_lines=issue_offset))
            save(out/"gate-window.json",read_receipts(guest,"gate",skip_lines=gate_offset))
            return audit(out,trial,output_name="candidates-block.json")
        if ability=="CaptureRGBD":
            save(out/"vision-window.json",read_receipts(guest,"vision",skip_lines=vision_offset))
            for record in sorted((trial/"sensor-series").glob("*-CaptureRGBD")):
                with (record/"artifact-audit.log").open("x") as log:
                    subprocess.run([sys.executable,str(work/"verify_sensor_receipts.py"),str(guest),str(record),"--s4-concurrent"],
                                   stdout=log,stderr=subprocess.STDOUT)
            capture_passed=audit(out,trial,output_name="capture-block.json")
            if capture_passed and not spec["formal"]:
                block=read(out/"capture-block.json")
                from native_s4_admission_control import run_registered
                try:
                    run_registered(work,guest,trial,parent,client,block)
                except Exception as exc:
                    import traceback
                    save(trial/"admission-control-setup-error.json",dict(error=type(exc).__name__,
                         source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)]))
            return capture_passed
        if ability=="LocateObject":
            save(out/"gate-window.json",read_receipts(guest,"gate",skip_lines=gate_offset))
            return audit(out,trial,output_name="locate-block.json")
        return audit(out,trial,output_name="state-block.json")
    return audit(out,trial,output_name="route-block.json")


def call_metrics(idx,begin,end,answer,case):
    debug=answer["debug"]
    result=debug.get("result") or {}
    return dict(index=idx,begin_ns=begin,end_ns=end,latency_s=(end-begin)/1e9,
             invocation=debug["invocation_id"],framework_task=debug.get("framework_task_id"),route_ref=result.get("route_ref"),
             target_matches=result.get("resolved_target",{}).get("pose")==case["input"]["target"]["pose"],
             status=answer["status"])


def call_pressure_windows(calls, streams):
    """Bind four live samplers to each API interval on the host monotonic clock."""
    windows=[]
    for call in calls:
        first,last=call["begin_ns"],call["end_ns"]
        spans={}
        for name,samples in streams.items():
            before=next((r for r in reversed(samples) if r["host_received_ns"]<=first),None)
            after=next((r for r in samples if r.get("host_request_ns",r["host_received_ns"])>=last),None)
            inside=[r for r in samples if first<=r.get("host_request_ns",r["host_received_ns"])<=r["host_received_ns"]<=last]
            item=dict(inside=len(inside),bracketed=bool(before and after))
            if inside:
                item.update(first_sample_ns=inside[0].get("host_request_ns",inside[0]["host_received_ns"]),
                            last_sample_ns=inside[-1]["host_received_ns"])
            if before and after:
                item["witness_ns"]=[before["host_received_ns"],after.get("host_request_ns",after["host_received_ns"])]
                if name=="buffer":
                    item["owner_stable"]=before["owner_pid"]==after["owner_pid"] and all(
                        r["owner_pid"]==before["owner_pid"] and r["handles"]==before["handles"]
                        and r["held_bytes"]==2*1048576 for r in [before,*inside,after])
                elif name in ("planning","cpu"):
                    item["owner_stable"]=all(r["pid"]==before["pid"] for r in [*inside,after])
                else:
                    item["owner_stable"]=all(r["ok"] and not r["sample"]["errors"] for r in [before,*inside,after])
            spans[name]=item
        windows.append(dict(invocation=call["invocation"],begin_ns=first,end_ns=last,samplers=spans,
                            verified=all(x["inside"]>0 and x["bracketed"] and x["owner_stable"] for x in spans.values())))
    return windows


def audit(out,trial,*,output_name):
    spec=read(out/"registered.json")
    assert trial.name==spec["parent"] and out.name==spec["directory"]
    start=read(out/"start.json")
    scene,generation=start["scene"],start["generation"]
    before=read(out/"counters-before.json")
    after=read(out/"counters-after.json")
    workers=read(out/"foreground-workers.json")
    trace=reports(out/"trajectory.jsonl")
    if spec["ability"] in ("LocateObject","GenerateCandidates"):
        from native_s4_locate_observation import locate_metrics,verify_locate
        gates=read(out/"gate-window.json")
        reservations=read(out/"scheduler-window.json")
    if spec["ability"]=="CaptureRGBD":
        from native_s4_capture_observation import capture_metrics,capture_proof
        frames=read(out/"vision-window.json")
        reservations=read(out/"scheduler-window.json")
    if spec["ability"]=="GenerateCandidates":
        from native_s4_candidate_observation import candidate_metrics,candidate_proof,candidate_accounting
        issued=read(out/"issued-window.json")
    rows=[]
    for path in sorted(out.glob("call-*.json")):
        idx=int(path.stem.split("-")[-1])
        assert idx==len(rows)+1
        raw=read(path)
        if spec["ability"]=="GenerateCandidates":
            source=read(out/f"source-{idx:02}.json")
            payload=read(out/f"input-{idx:02}.json")
            loc=locate_metrics(idx,source["begin_ns"],source["end_ns"],source["response"],scene,generation,start["robot"],payload["object_ref"])
            observed=verify_locate(loc,scene,generation,spec["group"],gates,reservations,trace)
            row=candidate_metrics(idx,raw["start_ns"],raw["end_ns"],raw["response"],payload)
            row["candidate"]=candidate_proof(row,source["response"]["debug"],workers,issued,
                    [g for g in gates if g["invocation"]==loc["invocation"]],observed,scene,generation)
            rows.append(row)
        elif spec["ability"]=="CaptureRGBD":
            row=capture_metrics(idx,raw["start_ns"],raw["end_ns"],raw["response"])
            proof=trial/"sensor-series"/f"{idx:02}-CaptureRGBD"/"verified-camera-artifacts.json"
            row["capture"]=capture_proof(row,read(proof) if proof.exists() else {},frames,reservations,scene,generation,start["robot"],spec["group"])
            rows.append(row)
        elif spec["ability"]=="GetRobotState":
            from native_s4_state_observation import state_metrics,compare_physics
            row=state_metrics(idx,raw["start_ns"],raw["end_ns"],raw["response"],generation,start["robot"])
            row["physics"]=compare_physics(row,trace)
            rows.append(row)
        elif spec["ability"]=="LocateObject":
            row=locate_metrics(idx,raw["start_ns"],raw["end_ns"],raw["response"],scene,generation,start["robot"],
                               start["case"]["input"]["object_ref"])
            row["location"]=verify_locate(row,scene,generation,spec["group"],gates,reservations,trace)
            rows.append(row)
        else:
            rows.append(call_metrics(idx,raw["start_ns"],raw["end_ns"],raw["response"],start["case"]))
    if spec["ability"]=="PlanRoute":
        for row in rows:
            matches=[x for x in workers if x["task"]=="PlanRoute" and x["invocation"]==row["invocation"]]
            row["worker_verified"]=bool(len(matches)==1 and matches[0]["terminal"]==3 and matches[0]["reaped"]
                    and matches[0]["callback_cpu_ns"]>0 and 0<matches[0]["submitted_ns"]<=matches[0]["callback_start_ns"]
                    <=matches[0]["callback_end_ns"]<=matches[0]["finished_ns"])
        foreground_jobs=len(rows)
        api_verified=bool(len(workers)==len(rows) and all(r["worker_verified"] and r["route_ref"] for r in rows))
    elif spec["ability"]=="LocateObject":
        foreground_jobs=0
        retained=read(out/"background-buffer/end.json")["last"]
        from native_s4_locate_observation import accounting_verified
        accounting=accounting_verified(before,after,retained,workers,gates,reservations,spec["group"],len(rows))
        api_verified=bool(accounting
              and all(all(r["location"][k] for k in ("gate_verified","reservation_verified","physics_verified")) for r in rows))
    elif spec["ability"]=="GenerateCandidates":
        foreground_jobs=len(rows)
        accounted=candidate_accounting(before,after,read(out/"background-buffer/end.json")["last"],workers,gates,reservations,rows,spec["group"])
        api_verified=accounted and all(r["candidate"]["source_verified"] and r["candidate"]["worker_verified"] for r in rows)
    elif spec["ability"]=="CaptureRGBD":
        foreground_jobs=0
        retained=read(out/"background-buffer/end.json")["last"]
        from native_s4_capture_observation import capture_accounting
        balanced=capture_accounting(before,after,retained,workers,frames,reservations,len(rows),spec["group"])
        api_verified=balanced and all(r["capture"]["artifacts_verified"] and r["capture"]["reservation_verified"] for r in rows)
    else:
        foreground_jobs=0
        imports=after["buffer_imported_objects"]-before["buffer_imported_objects"]
        retained=read(out/"background-buffer/end.json")["last"]
        scheduled=read(out/"scheduler-window.json")
        api_verified=bool(not workers and not scheduled and imports==retained["acquired"]==retained["released"]
                          and before["registered"]==after["registered"]==0
                          and before["registration_rejects"]==after["registration_rejects"]
                          and all(r["physics"]["verified"] for r in rows))
    streams={}
    for name,phase in (("cpu","working"),("planning","working"),("buffer","holding"),("browser",None)):
        stream=reports(out/("background-"+name)/"samples.jsonl")
        streams[name]=[r for r in stream if phase is None or r.get("phase")==phase]
    windows=call_pressure_windows(rows,streams)
    first,last=rows[0]["begin_ns"],rows[-1]["end_ns"]
    overlap=common_activity(dict(execution_id=spec["directory"],skill_name=spec["ability"]+" repeated calls",
            submit_monotonic_ns=first,terminal_observed_monotonic_ns=last),streams)
    physical=bool(trace and trace[0]["t_ns"]<=first<last<=trace[-1]["t_ns"]
                  and {(r["instance_id"],r["generation"]) for r in trace}=={(scene,generation)})
    max_mm=max((1000*dist(trace[0]["base_pos"],r["base_pos"]) for r in trace),default=None)
    commands=trial/"host-command-receipts.jsonl"
    matching=[r for r in reports(commands) if first<=r["received_ns"]<=last] if commands.is_file() else []
    drained=all(read(out/("background-"+n)/"end.json")["released"] for n in ("cpu","planning","buffer"))
    browser=read(out/"background-browser/end.json")
    background=read(out/"background-planning/end.json")["last"]["jobs"]
    expected=background+foreground_jobs
    counts={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
    balanced=all(v==expected for v in counts.values()) and after["accel_used_slots"]==before["accel_used_slots"]==0
    passed=bool(len(rows)==spec["calls"]==len({r["invocation"] for r in rows}) and api_verified and
                all(r["framework_task"] and r["target_matches"] and r["status"]=="succeeded" for r in rows)
                and overlap["verified"] and physical and max_mm<=1 and not matching and drained and browser["closed"] and browser["ok"] and balanced)
    if spec["formal"] or spec["ability"] in ("CaptureRGBD","GenerateCandidates"):
        passed=passed and all(item["verified"] for item in windows)
    save(out/output_name,dict(passed=passed,formal=spec["formal"],group=spec["group"],scene=scene,generation=generation,
         ability=spec["ability"],foreground_jobs=foreground_jobs,api_verified=api_verified,calls=rows,call_pressure_windows=windows,common_block_overlap=overlap,stable_physical_trace=physical,max_base_displacement_mm=max_mm,host_motion=len(matching),
         background_jobs=background,queue_counts=counts,queue_balanced=balanced,drained=drained,browser_closed=browser["closed"]))
    return passed


if __name__ == "__main__":
    from release_native_trial import release_native_trial

    guest=Path(sys.argv[1]).resolve()
    work=Path("build/bench/D2-opt2-integration").resolve()
    trial=work.parent/read(guest/"continue-run.json")["stage"]
    spec,=[r for r in read(work/"s4-route-block-order.json")["runs"] if r["parent"]==trial.name]
    assert trial.name.startswith(("D2-qual-s4-route-","D2-formal-s4-route-","D2-qual-s4-state-","D2-formal-s4-state-","D2-qual-s4-locate-","D2-formal-s4-locate-","D2-qual-s4-capture-","D2-formal-s4-capture-","D2-qual-s4-candidates-","D2-formal-s4-candidates-")) and spec.get("reference_trial")
    assert spec["formal"]==trial.name.startswith("D2-formal-")
    outcome=dict(passed=False,ability=spec["ability"],block_directory=spec["directory"])
    try:
        outcome["passed"]=run(guest,trial,spec)
        proof_name={"GenerateCandidates":"candidates","CaptureRGBD":"capture","LocateObject":"locate","GetRobotState":"state","PlanRoute":"route"}[spec["ability"]]+"-block.json"
        block=read(trial.parent/spec["directory"]/proof_name)
        outcome.update(calls=len(block["calls"]),generation=block["generation"],stable_physical_trace=block["stable_physical_trace"])
        if outcome["passed"] and spec["formal"] and spec["ability"] in ("PlanRoute","CaptureRGBD"):
            from native_f4_invalid import run_if_registered
            try:
                run_if_registered(work,guest,trial,spec,block)
            except Exception as exc:
                save(trial/"f4-invalid-setup-error.json",dict(error=type(exc).__name__))

        if outcome["passed"] and spec["formal"] and spec["ability"]=="LocateObject":
            from native_f4_ambiguous import run_if_registered
            try:
                run_if_registered(work,guest,trial,spec,block)
            except Exception as exc:
                save(trial/"f4-ambiguous-setup-error.json",dict(error=type(exc).__name__))

        if outcome["passed"] and spec["ability"] in ("CaptureRGBD","GenerateCandidates"):
            from native_f4_series import run_if_registered
            try:
                run_if_registered(work,guest,trial,spec,block)
            except Exception as exc:
                import traceback
                save(trial/"f4-series-setup-error.json",dict(error=type(exc).__name__,
                     source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)]))

        if outcome["passed"] and spec["ability"]=="CaptureRGBD" and spec["formal"]:
            from native_s4_gripper_block import run_registered as run_gripper
            run_gripper(work,guest,trial,block)

        if outcome["passed"] and spec["ability"]=="CaptureRGBD" and not spec["formal"]:
            from native_design_prompt_idle import run_registered
            try:
                run_registered(work,guest,trial)
            except Exception as exc:
                import traceback
                save(trial/"design-prompt-setup-error.json",dict(error=type(exc).__name__,
                     frames=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(exc.__traceback__)]))

    except Exception as exc:
        import traceback
        outcome.update(error=type(exc).__name__,source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        outcome["submitted"]=any((trial.parent/spec["directory"]).glob("submission-*.json"))
        kind={"GenerateCandidates":"candidates","CaptureRGBD":"capture","LocateObject":"locate","GetRobotState":"state","PlanRoute":"route"}[spec["ability"]]
        save(trial/(kind+"-only-result.json"),outcome)
        release_native_trial(work,guest,trial)
    sys.exit(0 if outcome["passed"] else 1)
