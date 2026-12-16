"""Independently probe declared navigation input validation after a registered native route block."""
import json
from math import dist
from pathlib import Path
import time
from urllib.parse import quote

from common import SemanticClient, TrajectorySampler, extract_execution_id, fixed_skill_steps


def read(path):
    return json.loads(path.read_text())


def save(path,data):
    with path.open("x") as stream:
        json.dump(data,stream,indent=2,ensure_ascii=False)


def rejection_details(code,body):
    error=(body.get("error") or {}) if isinstance(body,dict) else {}
    message=str(error.get("message",""))
    field="maximum_speed_mps" in message
    declared="输入不满足声明模型" in message
    lower=message.lower()
    constraint=any(s in lower for s in ("greater than","greater_than","positive","must be >","大于"))
    return dict(http=code,error_code=error.get("code"),field_seen=field,declared_validation=declared,
                lower_bound_seen=constraint,typed_field_rejection=bool(code in (400,422,500) and declared and field and constraint))


def run_if_registered(work,guest,parent,spec,block):
    plan=work/"f4-invalid-order.json"
    if not plan.exists():
        return
    entry=next((r for r in read(plan)["runs"] if r["parent"]==parent.name),None)
    if entry is None:
        return
    assert spec["ability"]==entry.get("after_ability","PlanRoute")
    if entry.get("report_series")=="missing-condition-only":
        assert not (work.parent/entry["original"]/"invalid/submission.json").exists()
        start=read(parent/"formal-start.json")
        assert start["resources"]==entry["resources"] and start["kernel"]==entry["kernel"]
        assert read(parent/"seed-storage.json")["top_sha256"]==entry["seed_image"]
    run_trial(work,guest,parent,spec,block,entry)


def run_trial(work,guest,parent,spec,block,entry):
    assert entry["group"]==spec["group"]
    assert block["passed"] and block["drained"] and block["browser_closed"] and block["host_motion"]==0
    out=work.parent/entry["directory"]
    out.mkdir()
    save(out/"registration.json",entry)
    receipt=dict(passed=False,submitted=False,formal=entry["formal"],group=entry["group"],scene=block["scene"],
                 generation=block["generation"],parent=parent.name)
    try:
        cfg=read(guest/"continue-run.json")
        client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                              "admin",(guest/"admin-password").read_text().strip(),target="starry")
        client.login()
        client.instance_id=block["scene"]
        project=client.resolve_project()
        goal=fixed_skill_steps()[0]
        donor=work.parent/spec["reference_trial"]
        positive=read(donor/"step-01-submitted.json")
        assert positive["skill"]==goal["skill_name"]=="semantic-navigation" and read(donor/"priority-verdict.json")["passed"]
        request=dict(skill_name=goal["skill_name"],skill_version=positive["version"],request_key=entry.get("request_key",out.name),
                     input=dict(goal["input"],maximum_speed_mps=-5.0))
        receipt.update(robot=client.robot_id,reference_valid_skill=donor.name,skill_version=positive["version"])
        list_path=f"/api/v1/devices/{quote(client.robot_id,safe='')}/executions?project_id={quote(project,safe='')}&limit=200"
        def executions():
            return client.api("GET",list_path).get("executions") or []
        previous=executions()
        save(out/"executions-before.json",[e["id"] for e in previous])
        assert len(previous)<200
        sampler=TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
        sampler.start()
        try:
            time.sleep(.5)
            begin=time.monotonic_ns()
            save(out/"submission.json",dict(request=request,started_ns=begin))
            receipt["submitted"]=True
            status,body=client.req_json(client.studio_url,"POST",f"/api/v1/projects/{project}/robots/{client.robot_id}/skill-executions",
                                        request,expected=(200,201,202,400,403,404,409,422,500,503))
            end=time.monotonic_ns()
            decision=rejection_details(status,body)
            accepted=extract_execution_id(body) if status in (200,201,202) else None
            save(out/"validation.json",dict(decision,execution=accepted,ended_ns=end))
            if accepted:
                client.stop_robot_execution(accepted)
            time.sleep(2)
        finally:
            trace=sampler.stop()
        current=executions()
        current_ids={e["id"] for e in current}
        prior_ids={e["id"] for e in previous}
        added=sorted(current_ids-prior_ids)
        save(out/"executions-after.json",sorted(current_ids))
        commands=parent/"host-command-receipts.jsonl"
        during=[r for r in (map(json.loads,commands.open()) if commands.is_file() else [])
                if begin<=r["received_ns"]<=trace[-1]["t_ns"]]
        assert trace[0]["t_ns"]<=begin<end<=trace[-1]["t_ns"] and len(trace)>2
        assert {(x["instance_id"],x["generation"]) for x in trace}=={(block["scene"],block["generation"])}
        assert all(x.get("joints") and x.get("tote_observed") for x in trace)
        pos=trace[0]
        base_mm=max(1000*dist(pos["base_pos"],s["base_pos"]) for s in trace)
        tote_mm=max(1000*dist(pos["tote_pos"],s["tote_pos"]) for s in trace)
        joint_delta=max(abs(s["joints"][k]-v) for k,v in pos["joints"].items() for s in trace)
        receipt.update(validation=decision,request_elapsed_s=(end-begin)/1e9,samples=len(trace),
                       new_execution_ids=added,host_commands=len(during),base_max_mm=base_mm,tote_max_mm=tote_mm,
                       max_joint_delta_native_units=joint_delta,
                       passed=bool(decision["typed_field_rejection"] and not accepted and current_ids==prior_ids
                                   and not during and base_mm<2))
    except Exception as exc:
        import traceback
        receipt.update(error=type(exc).__name__,source=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        save(out/"result.json",receipt)
