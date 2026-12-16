"""S5 F2. Interrupt one running workflow-bound Pilot session, never resubmit a skill."""
import hashlib
import threading
import json
import time
import traceback
from pathlib import Path

def write(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2)

def load(path):
    return json.loads(path.read_text())

def observe(client, project, previous, relay, root, scene, generation, done, row):
    from reconnect_workflow import bound_grasp, executions
    from checkpoint_map import mapinfo, outcome
    from common import SemanticError
    try:
        limit=time.monotonic()+450
        while not done.is_set() and time.monotonic()<limit:
            ex=bound_grasp(client,project,previous)
            if ex:
                break
            done.wait(.6)
        else:
            raise RuntimeError("No running workflow grasp")
        eid=ex["id"]
        request=ex["request_key"]
        row.update(execution_id=eid, workflow_id=ex["workflow_id"], subtask_id=ex["subtask_id"],
                   request_digest=hashlib.sha256(request.encode()).hexdigest(),
                   map_before=mapinfo(client,project))
        instance=client.api("GET",f"/api/v1/projects/{project}/simulation/snapshot")["simulation"]["instance"]
        assert scene==instance["instance_id"]==client.runtime("GET","/api/v1/runtime")["active_instance_id"]
        snap=client.get_mujoco_snapshot()
        assert snap["generation"]==generation and snap["instance_id"]==scene
        number=relay.current()
        assert number is not None
        current=client.get_robot_execution(eid,after_sequence=2147483647)["execution"]
        assert current["id"]==eid and current["status"]=="running" and not done.is_set()
        row.update(previous_connection=number,before_status=current["status"],checked_ns=time.monotonic_ns())
        write(root/"disconnect-intent.json",row)
        start=time.monotonic_ns()
        relay.disconnect(number)
        row.update(disconnected=True,disconnect_ns=start)
        write(root/"disconnected.json",row)
        while time.monotonic_ns()-start<90_000_000_000:
            new=relay.current()
            if new is not None and new>number and (client.get_device().get("pilot")or{}).get("status")=="online":
                break
            time.sleep(.4)
        else:
            raise RuntimeError("Pilot did not reconnect")
        row.update(reconnected=True,next_connection=new,reconnect_s=(time.monotonic_ns()-start)/1e9)
        write(root/"reconnected.json",row)
        terminal={"completed","failed","stopped","cancelled","canceled"}
        history=[]
        limit=time.monotonic()+500
        state="unobserved"
        while time.monotonic()<limit:
            try:
                original=client.get_robot_execution(eid,after_sequence=2147483647)["execution"]
                assert original["id"]==eid
                state=original["status"]
            except SemanticError:
                state="observation_unavailable"
            if not history or history[-1]["status"]!=state:
                history.append(dict(since_disconnect_s=(time.monotonic_ns()-start)/1e9,status=state))
            if state in terminal or done.is_set():
                break
            done.wait(1 if state in ("interrupted","observation_unavailable","waiting_agent") else .4)
        row.update(execution_observations=history,terminal_verified=state in terminal,final_status=state)
        row.update(outcome(client,project,row["map_before"]))
        rows=executions(client,project)
        assert len(rows)<200
        ids=[r["id"] for r in rows if r.get("robot_id")==client.robot_id and r.get("request_key")==request]
        row.update(execution_rows=ids,duplicate_violations=max(0,len(ids)-1),
                   same_execution_completed=ids==[eid] and state=="completed")
    except Exception as exc:
        row.update(error=type(exc).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(exc.__traceback__)])
    finally:
        write(root/"grasp-observation.json",row)

def measure(work,guest,client,trial,spec,relay):
    from native_design_prompt_idle import measure_box
    from formal_design_s3_idle import approval_audit, motion_audit, snapshot, complete_executions, same_guest
    from reconnect_workflow import executions
    from checkpoint_map import verify_checkpoint_trace
    from scheduler_receipts import read_receipts
    from audit_trajectory_clock import inspect as clock
    from audit_load_preflight import audit as load_audit
    from pilot_drop_v1_jaw import audit as jaw
    from audit_lift_stream import audit as lift
    start=load(trial/"formal-start.json")
    assert spec["formal"] and start["formal"] and spec["protocol"]==start["protocol"]=="matched-pilot-drop-v1" and start["experiment"]=="F2" and start["load"]=="idle" and start["gate"]=="kernel"
    assert start["resources"]==spec["resources"] and start["seed"]==7 and start["ablation"]==start["delay_ms"]==0
    assert relay.current() is not None and relay.destination==("127.0.0.1",load(guest/"continue-run.json")["port"])
    project=client.resolve_project()
    scene=start["scene"]
    assert project==load(trial/"exp_a/fault-ready.json")["project_id"]
    first=snapshot(guest,trial,start)
    box=trial/"box-01"
    box.mkdir()
    write(box/"identity-before.json",first)
    previous={r["id"] for r in executions(client,project)}
    assert len(previous)<200 and not client.get_device().get('current_execution_id')
    offsets={name:len(read_receipts(guest,name)) for name in ("ik-stop","grasp-dispatch","feedback")}
    notices=spec["revision"]=="pilot-drop-v2"
    if notices:
        offsets["offline-events"]=len(read_receipts(guest,"offline-events"))
    generation=client.get_mujoco_snapshot()["generation"]+1
    row=dict(round=spec["index"],disconnected=False,reconnected=False,project_id=project,
             robot_id=client.robot_id,generation=generation,scene_instance_id=scene)
    done=threading.Event()
    monitor=threading.Thread(target=observe,args=(client,project,previous,relay,trial,scene,generation,done,row))
    monitor.start()
    try:
        result=measure_box(work,guest,trial,box,dict(spec,box=1))
    finally:
        done.set()
        monitor.join()
    for name,count in offsets.items():
        write(box/(name+"-window.json"),read_receipts(guest,name,skip_lines=count))
    rr=box/"transport/round-01"
    path=rr/"s3-trajectory.jsonl"
    if path.exists() and row.get("map_after"):
        verify_checkpoint_trace(row,path)
    row.update(final_connection=relay.current())
    write(trial/"pilot-reconnect.json",row)
    if (rr/"scene-recovery.json").exists() or not path.exists() or not result.get("execution_ids"):
        return dict(passed=False,injected=row["disconnected"],reason="workflow_or_scene_incomplete")
    after=snapshot(guest,trial,start)
    write(box/"identity-after.json",after)
    motion=motion_audit(trial,box,result)
    write(box/"motion-check.json",motion)
    timings=clock(path)
    write(box/"clock-audit.json",timings)
    readings=load_audit(box)
    write(box/"load-evidence.json",readings)
    lifts=lift(box)
    write(box/"lift-audit.json",lifts)
    jaws={}
    for name in ("CloseUntilContact","SetOpening","Release","LiftHeldObject"):
        info=jaw(box,name)
        write(box/(name+".json"),info)
        jaws[name]=info["verified"]
    # Recheck at workflow completion as well as at the original grasp terminal.
    final=executions(client,project)
    assert len(final)<200
    ids=[a["id"]for a in final if a.get("robot_id")==client.robot_id and a.get("request_key") and
         hashlib.sha256(a["request_key"].encode()).hexdigest()==row.get("request_digest")]
    write(trial/"execution-rows-after.json",dict(ids=ids,violations=max(len(ids)-1,0)))
    ik=load(box/"ik-stop-window.json")
    obs=readings["observations"]
    prec=readings["preflights"]
    jobs=sum(v["matched_jobs"]for v in obs)
    cycles=sum(v["readings"]for v in obs)
    checks=dict(chain=result.get("passed",False),steps=complete_executions([result],1),
                original_grasp=row.get("same_execution_completed",False) and row["execution_id"]==result["execution_ids"][1],
                no_duplicate=ids==[row.get("execution_id")] and row.get("duplicate_violations")==0,
                bound_workflow=row.get("workflow_id")==result.get("workflow"),
                connection=row["disconnected"] and row["reconnected"] and row["next_connection"]==row["previous_connection"]+1==row["final_connection"],
                checkpoint=bool(row.get("map_revision_advanced") and row.get("grasp_checkpoint_correlated")
                    and row["physics_generation"]==generation and row.get("map_tote_within_5mm")),
                motion=motion["verified"],clock=not timings["requires_review"],
                approval=approval_audit(box,result),guest=same_guest(first,after) and after["platform"]["generation"]==generation,
                solver=bool(ik and all(r["budget_s"]==3 for r in ik)),
                jaw=all(jaws.values()),lift=lifts["transport_verified"],
                preflight=bool(prec)and all(v["safe_admission"]and v["confirmed_window"]and v["state_window"]for v in prec),
                stable=any(v["task"]=="VerifyGrasp"for v in obs)and all(v["confirmed_window"]and v["state_span_ms"]>=500 for v in obs if v["task"]=="VerifyGrasp"),
                accounting=cycles>0 and jobs==cycles*int(spec["group"]=="Opt1+Opt2"))
    if notices:
        events=[json.loads(line)for line in (box/"ability-invocations.jsonl").read_text().splitlines()]
        pending=load(box/"offline-events-window.json")
        refs=[(x["execution"],x["invocation"],x["action"],x["event"])for x in pending]
        actual=[(x["execution"],x["invocation_id"],x["action_id"],x["event"])for x in events]
        checks["reports"]=bool(len(refs)==len(set(refs)) and all(v["written"] for v in pending) and
            all(actual.count(key)==1 and key[0]==row["execution_id"] for key in refs))
        checks["generation_proof"]=(load(box/"before-reset.json")["generation"]+1==generation==
            load(box/"before.json")["generation"]==row.get("physics_generation"))
        checks["tool_stream"]=all(z.get("verify_transport",{}).get("verified") for z in obs if z["task"]=="VerifyToolLoad")
        write(trial/"offline-event-check.json",dict(count=len(refs),unique=checks["reports"],
            observed=bool(refs),baseline=offsets["offline-events"]))
    return dict(passed=all(checks.values()),checks=checks,jaws=jaws,injected=row["disconnected"],cycles=cycles,jobs=jobs,
                measurements=result.get("counts"),executions=result.get("execution_ids"),workflow=result.get("workflow"))
