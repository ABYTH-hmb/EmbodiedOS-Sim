"""One DeepSeek Flash workflow under the four native loads, on its own preregistered guest."""
from contextlib import ExitStack
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from common import SemanticClient
from current_native_trial import qemu_runtime_identity
from exp_a_latency import DEFAULT_S3_PROMPT
from read_chain_box import box_result
from read_motion_terminals import collect
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def save(path, item):
    with path.open("x") as stream:
        json.dump(item,stream,indent=2,ensure_ascii=False)


def record_ability_events(client,trial,steps,raw):
    events=[]
    for step in steps:
        eid=step["execution_id"]
        view=client.get_robot_execution(eid)
        assert view["execution"]["id"]==eid and view["execution"]["workflow_id"]==raw["workflow_id"]
        for event in view["events"]:
            v=event.get("payload") or {}
            if not v.get("invocation_id"):continue
            events.append(dict(execution=eid,skill=step["skill_name"],workflow=raw["workflow_id"],
                               invocation_id=v["invocation_id"],ability_task=v.get("ability_task"),
                               action_id=v.get("action_id"),sequence=event["sequence"],event=event["type"],
                               status=v.get("status"),framework_task_id=v.get("framework_task_id"),
                               error_code=(v.get("error") or {}).get("code") if isinstance(v.get("error"),dict) else None))
            if events[-1]["error_code"]=="LOAD_NOT_STABLE":
                # Keep only known sensor reason labels, never arbitrary provider messages.
                message=str(v["error"].get("message") or "")
                events[-1]["load_blockers"]=[label for label in ("descriptor_unavailable","state_unavailable",
                    "sensor_fault","hook_contact_missing","clamp_contact_missing","hook_force_low",
                    "clamp_force_low","force_limit_exceeded") if ":"+label in message]
            if v.get("ability_task")=="PlanRoute" and event["type"]=="action.terminal":
                answer=v.get("result") or {}
                goal=answer.get("resolved_target") or {}
                events[-1]["resolved_route"]=dict(route_ref=answer.get("route_ref"),target_ref=goal.get("target_ref"),pose=goal.get("pose"))
    with (trial/"ability-invocations.jsonl").open("x") as f:
        for event in events:f.write(json.dumps(event)+"\n")
    return events


def run(guest):
    work=Path("build/bench/D2-opt2-integration").resolve()
    hw=work.parent/"D2-hwaccel-verification"
    sys.path[:0]=[str(work),str(hw)]
    from scheduler_receipts import read_receipts
    from advance import cred
    cfg=read(guest/"continue-run.json")
    trial=work.parent/cfg["stage"]
    spec,=[r for r in read(work/"s4-natural-order.json")["runs"] if r["directory"]==trial.name]
    prompt=DEFAULT_S3_PROMPT
    if spec.get("input_condition")=="design-verbatim":
        prompt=read(work/"s3-prompt-provenance.json")["design"]
        assert hashlib.sha256(prompt.encode()).hexdigest()==spec["prompt_sha256"]
    start=read(trial/"formal-start.json")
    scene=start["scene"]
    joint=spec["group"]=="Opt1+Opt2"
    assert joint==("periodic-control-accounting" in cfg["mechanisms"])
    fixed=work.parent/spec["matched_s4"]
    assert read(fixed/"priority-verdict.json")["passed"] and read(fixed/"s4-overlap.json")["strict_s4_verified"]
    assert read(trial/"seed-storage.json")["top_sha256"]==read(fixed/"seed-storage.json")["top_sha256"]
    assert read(trial/"runtime-clearance-version.json")==read(fixed/"runtime-clearance-version.json")
    q=qemu_runtime_identity(start["guest_pid"])
    assert start["resources"]==read(fixed/"formal-start.json")["resources"] and q["kvm_vm_open"] and q["vcpu_handles"]==["0"]
    save(trial/"natural-virtualization.json",q)
    client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                          "admin",(guest/"admin-password").read_text().strip(),target="starry")
    streams={"accel":"worker","vision":"vision","gate":"gate","scheduler":"scheduler","feedback":"feedback",
             "grasp-dispatch":"grasp-dispatch","ik-stop":"ik-stop"}
    result=dict(spec,submitted=False,physical_pass=False,mechanism_pass=False,passed=False)
    try:
        client.login()
        client.instance_id=scene
        generation=client.reset_scene()
        snapshot=client.runtime("GET","/api/v1/scene-instances/"+scene+"/snapshot")
        assert snapshot["generation"]==generation and start["generation"]+1==generation
        before=client.get_embodied_status()["counters"]
        offsets={key:len(read_receipts(guest,key)) for key in streams}
        activation=threading.Event()
        owners=[BufferPressure(guest,trial,reuse_pending=True),BatchPlanning(guest,trial,snapshot,scene,client.robot_id,
                read(work.parent/spec["baseline"]/"fixed-result.json"),spec["batch_size"]),CpuContention(guest,trial)]
        result.update(scene=scene,generation=generation,started=datetime.now().astimezone().isoformat())
        with ExitStack() as pressure:
            for owner in owners:
                owner.activation=activation
                pressure.enter_context(owner)
            pressure.enter_context(StudioBrowser(client,cfg["port"],trial,scene))
            armed={o.directory_name:read(o.directory/"armed.json")["host_received_ns"] for o in owners}
            begin=time.monotonic_ns()
            save(trial/"pressure-activation.json",dict(armed_host_ns=armed,activated_host_ns=begin,scene=scene,
                                                      generation=generation,guest_pid=start["guest_pid"],readiness_budget_s=60))
            activation.set()
            for owner in owners:
                owner.wait_ready(begin/1e9+60)
            with (trial/"transport-runner.log").open("x") as log:
                proc=subprocess.run([sys.executable,"-Bu",str(hw/"chain.py"),"--guest",str(guest),
                    "--tag",trial.name+"/transport","--prompt",prompt,"--rounds","1",
                    "--credential-file",str(cred),"--verify-robot-model","--prepared-generation",str(generation)],
                    stdout=log,stderr=subprocess.STDOUT)
        rr=trial/"transport/round-01"
        result["submitted"]=(rr/"s3-submitted.json").is_file()
        raw=read(rr/"result.json")["s3_live_ai"] if (rr/"result.json").is_file() else {}
        result["observed_prompt_matches"]=raw.get("prompt")==prompt
        if spec.get("input_condition")=="design-verbatim":
            result["observed_prompt_matches"] &= bool(raw.get("initial_user_message",{}).get("verified"))
        result["observed_prompt_sha256"]=hashlib.sha256(raw["prompt"].encode()).hexdigest() if raw.get("prompt") else None
        after=client.get_embodied_status()["counters"]
        save(trial/"transport-mechanisms.json",dict(before=before,after=after))
        receipts={}
        for name,label in streams.items():
            receipts[name]=read_receipts(guest,name,skip_lines=offsets[name])
            save(trial/(label+"-during-transport.json"),receipts[name])
        steps=[s for t in raw.get("tasks",[]) for s in t.get("subtasks",[]) if s.get("execution_id")]
        ids=[s["execution_id"] for s in steps]
        events=record_ability_events(client,trial,steps,raw)
        save(trial/"motion-terminals.json",collect(client,trial,ids,generation))
        box=box_result(trial)
        save(trial/"natural-box.json",box)
        if spec.get("clearance_repair") in ("compact-worker","placement-worker"):
            result["worker_result_format_exercised"]=False
            result["changed_worker_steps_completed"]=False
        if raw.get("workflow_id") and box.get("auxiliary_steps"):
            view=client.api("GET", f"/api/v1/projects/{client.resolve_project()}/workflows/{raw['workflow_id']}/view")["workflow_view"]
            profiles=read(trial/"native-worker-profile-receipts.json") if (trial/"native-worker-profile-receipts.json").is_file() else {}
            selected={r["role"] for r in profiles.get("profiles",[])}
            tasks={t["id"]:t for t in view.get("tasks",[])}
            workers=[]
            for step in view.get("subtasks",[]):
                if step.get("kind")!="agent_step":
                    continue
                task=tasks.get(step["task_id"],{})
                role=task.get("required_role")
                workers.append(dict(task=step["task_id"],subtask=step["id"],role=role,
                                    assigned_agent=task.get("assigned_agent_id"),status=step["status"],
                                    profile_changed=role in selected,
                                    incomplete_json="unexpected EOF" in (step.get("reason") or "")))
            if spec.get("clearance_repair") in ("compact-worker","placement-worker"):
                changed=[worker for worker in workers if worker["profile_changed"]]
                result["worker_result_format_exercised"]=bool(changed)
                result["changed_worker_steps_completed"]=bool(changed and all(worker["status"]=="completed" for worker in changed))
            save(trial/"auxiliary-workflow-evidence.json",dict(workflow=box["workflow"],worker_steps=workers,
                 robot_transport_complete=box["robot_transport_complete"],all_auxiliary_completed=bool(workers and all(r["status"]=="completed" for r in workers))))
        result.update(robot_transport_complete=box["robot_transport_complete"],auxiliary_steps=box["auxiliary_steps"],submitted=box["submitted"],physical_pass=box["physical_success"],elapsed_s=box["elapsed_s"],
                      final_xy_mm=box["final_xy_mm"],lift_mm=1000*box["max_lift_m"] if box.get("max_lift_m") is not None else None,
                      workflow=box["workflow"],executions=ids,model=box["model"],model_calls=box["model_calls"],
                      terminal=box["terminal"],model_tokens=box["tokens"],provider_exit=proc.returncode,
                      ttfp_s=raw.get("ttfp_s"),ttfm_s=raw.get("ttfm_s"),held_s=box["held_s"],settled_s=box["settled_s"],
                      route_length_m=box["path_length_m"],spl=box["spl"],model_conversation=box["conversation"],
                      scene=scene,generation=generation)
        from audit_native_s4_live import evaluate
        proof=evaluate(trial,work,raw,steps,receipts,events,box,spec,start,generation)
        save(trial/"natural-s4-evidence.json",proof)
        result["mechanism_pass"]=proof["verified"]
        result["passed"]=bool(result["observed_prompt_matches"] and proc.returncode==0 and box["physical_success"] and proof["verified"])
    except Exception as exc:
        result["review_reason"]=type(exc).__name__
        import traceback
        result["review_frames"]=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(exc.__traceback__)]
    finally:
        rr=trial/"transport/round-01"
        result["submitted"]=result["submitted"] or (rr/"s3-submitted.json").is_file()
        result["ended"]=datetime.now().astimezone().isoformat()
        save(trial/"natural-result.json",result)
        repeat_path=work/"worker-review-matched-repeat.json"
        repeat=read(repeat_path) if repeat_path.is_file() else {}
        matched_repeat=repeat.get("target")==trial.name
        schema_path=work/"worker-review-schema-tools-order.json"
        schema=read(schema_path) if schema_path.exists() else {}
        matched_schema=schema.get("target")==trial.name
        if result["passed"] and (result.get("worker_result_format_exercised") is False or matched_repeat or matched_schema):
            from native_worker_review import run as review_worker, compare_failed_review
            try:
                review_worker(client,trial,result)
                compare_failed_review(client,trial,result,work)
                if matched_repeat and not (trial/"worker-review-flat-evidence/result.json").is_file():
                    archived=read(work.parent/repeat["source"]/"worker-review-control/result.json")
                    assert archived["workflow"]==repeat["source_workflow"] and not archived["passed"] and not archived["physical_commands_added"]
                    assert read(trial/"seed-storage.json")["top_sha256"]==repeat["seed_image"] and start["kernel"]==repeat["kernel"]
                    default=read(trial/"worker-review-control/result.json")
                    if default.get("generation_preserved") and default.get("physical_commands_added") is False:
                        review_worker(client,trial,result,flat_evidence=True)
                if matched_schema:
                    assert read(trial/"seed-storage.json")["top_sha256"]==schema["seed_image"] and start["kernel"]==schema["kernel"]
                    default=read(trial/"worker-review-control/result.json")
                    if default.get("generation_preserved") and default.get("physical_commands_added") is False:
                        review_worker(client,trial,result,flat_evidence=True,schema_tools=True)


            except Exception as exc:
                save(trial/"worker-review-setup-error.json",dict(error_type=type(exc).__name__))
        subprocess.run([sys.executable,str(hw/"release.py"),str(guest),"--fault-only"],check=True)
        pid=read(trial/"private-runtime.json")["pid"]
        proc=Path("/proc")/str(pid)
        if proc.is_dir() and (proc/"stat").read_text().split(") ",1)[1][0]!="Z":
            assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
            os.kill(pid,signal.SIGTERM)
    return result["passed"]


if __name__=="__main__":
    raise SystemExit(0 if run(Path(sys.argv[1]).resolve()) else 1)
