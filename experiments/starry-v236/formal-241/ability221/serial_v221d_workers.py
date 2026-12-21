"""Measure the original candidate planner and travel-posture worker in an otherwise idle matched guest."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0,"scripts/bench")
from common import SemanticClient,TrajectorySampler,extract_execution_id,fixed_skill_steps
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from verify_grasp_reobservation import checked_pose
from scheduler_receipts import read_receipts
w=Path(__file__).resolve().parent
guest=Path(sys.argv[1])
def read(p):return json.loads(p.read_text())
def save(p,x):
    with p.open("x") as out: json.dump(x,out,ensure_ascii=False,indent=2)
def replace(p,x):
    temp=p.with_suffix(".workers.tmp")
    temp.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n");temp.replace(p)
def now():return datetime.now().astimezone().isoformat()
cfg=read(guest/"continue-run.json")
trial=w.parent/cfg["stage"]
plans=read(w/"serial-v221d-workers.json")["blocks"]
continuations=w/"s1-workers-continuations.json"
if continuations.is_file():plans=plans+read(continuations)["runs"]
spec,=[b for b in plans if b["directory"]==trial.name]
state=trial/"workers-active.json"
joint=spec["group"]=="Opt1+Opt2"
assert joint==("ability-scheduler" in cfg["mechanisms"])
start=read(trial/"formal-start.json")
scene=start["scene"]
qemu=qemu_runtime_identity(start["guest_pid"])
assert qemu["seed_drive"]["format"]=="qcow2" and qemu["kvm_vm_open"] and qemu["vcpu_handles"]==["0","1"]
save(trial/"worker-virtualization.json",qemu)
client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                      "admin",(guest/"admin-password").read_text().strip(),target="starry")
client.login()
client.instance_id=scene
assert client.runtime("GET","/api/v1/runtime")["active_instance_id"]==scene
loc=next(c for c in default_ability_cases() if c["task_name"]=="LocateObject")
arms=[f"{side}_arm_joint{i}" for side in ("left","right") for i in range(1,8)]
def mark(phase,idx=None,ability=None):
    replace(state,dict(phase=phase,group=spec["group"],ability=ability,group_round=idx,pair=idx,block=spec["block"],
                       order_in_pair=spec["order_in_pair"],attempt=spec["attempt"],box_in_chain=None,formal=True,directory=trial.name,observed=now()))
def invoke(role,name,payload):
    return client.run_ability_debug(role,name,payload,timeout=max(client.ability_timeout,120))
def actual_setup(role,name,payload,path):
    answer=invoke(role,name,payload)
    save(path,answer)
    if answer["status"]!="succeeded":
        raise RuntimeError(f"Setup {name} failed in {path}")
    return answer["debug"]
def register(result):
    p=trial/"ability-ledger.json"
    m=read(p)
    cell,=[c for c in m["formal_cells"] if c["group"]==result["group"] and c["case"]==result["ability"] and c["load"]=="idle"]
    assert not any(r["group_round"]==result["group_round"] for r in cell["trials"])
    cell["trials"].append(result)
    cell["attempted"]+=1
    cell["passed" if result["passed"] else "failed"]+=1
    cell["missing"]=cell["target"]-cell["attempted"]
    m["updated"]=now()
    replace(p,m)
def measure(role,name,payload,idx,out,located=None):
    out.mkdir()
    save(out/"request.json",payload)
    before=client.get_embodied_status()["counters"]
    sampler=TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
    sampler.start()
    try:
        time.sleep(.35)
        mark("measuring",idx,name)
        started=now()
        t0=time.monotonic_ns()
        api=invoke(role,name,payload)
        t1=time.monotonic_ns()
        ended=now()
        save(out/"api.json",api)
        time.sleep(.5)
    finally:
        trace=sampler.stop()
    after=client.get_embodied_status()["counters"]
    dbg=api.get("debug") or {}
    inv=dbg.get("invocation_id")
    jobs=[r for r in read_receipts(guest,"accel") if inv and r.get("invocation")==inv]
    schedules=[r for r in read_receipts(guest,"scheduler") if inv and r.get("invocation")==inv]
    host=trial/"host-command-receipts.jsonl"
    posts=[r for r in map(json.loads,host.read_text().splitlines()) if t0<=r["received_ns"]<=t1] if host.exists() else []
    issued=[]
    gates=[]
    answer=dbg.get("result") or {}
    planning=name=="GenerateCandidates"
    api_ok=bool(api["status"]=="succeeded" and inv==api.get("debug_id") and inv and dbg.get("framework_task_id"))
    deltas={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
    queue_ok=bool(len(jobs)==1 and jobs[0]["task"]==name and jobs[0]["task_class"]==(2 if planning else 0) and
                  0<jobs[0]["submitted_ns"]<=jobs[0]["callback_start_ns"]<=jobs[0]["callback_end_ns"]<=jobs[0]["finished_ns"] and
                  jobs[0]["callback_cpu_ns"]>0 and jobs[0]["terminal"]==3 and jobs[0]["reaped"] and
                  set(deltas.values())=={1} and before["accel_used_slots"]==after["accel_used_slots"]==0)
    sched_ok=bool(len(schedules)==int(joint and not planning) and all(r["task"]==name and r["task_class"]==0 and
                  r.get("registered") and r.get("unregistered") and r["start_ns"]<r["end_ns"] for r in schedules))
    trace_ok=bool(len(trace)>1 and trace[0]["t_ns"]<=t0<t1<=trace[-1]["t_ns"] and
                  {(r["instance_id"],r["generation"]) for r in trace}=={(scene,start["generation"])})
    detail={}
    if planning:
        candidates=answer.get("candidates") or []
        ids=[r["candidate_id"] for r in candidates]
        issued=[r for r in read_receipts(guest,"issued-clearance") if r["source"]["invocation"]==inv]
        gates=[r for r in read_receipts(guest,"gate") if r["invocation"]==located["invocation_id"] and r["boundary"]=="locate"]
        matched=bool(len(issued)==len(candidates) and len(gates)==1 and gates[0]["allowed"] and gates[0]["buffer_released"] and
                     {r["candidate"] for r in issued}==set(ids) and all(checked_pose(r["source"])["verified"] and
                     r["source"]["source_invocation"]==located["invocation_id"] and r["source"]["target_revision"]==payload["target_revision"] and
                     r["source"]["sha256"]==gates[0]["sha256"] and r["source"]["sequence"]==gates[0]["sequence"] for r in issued))
        business_ok=bool(matched and 1<=len(ids)<=payload["maximum_candidates"] and len(set(ids))==len(ids) and
                         all(c["object_ref"]==payload["object_ref"] and c["observation_revision"]==payload["target_revision"] for c in candidates)
                         and not posts)
        detail.update(candidate_ids=ids,locate_invocation=located["invocation_id"],source_verified=matched)
    else:
        host_ok=bool(inv and len(posts)==1 and posts[0]["command"]==inv+":command" and posts[0]["scene"]==scene and
                     posts[0]["generation"]==start["generation"] and len(jobs)==1 and jobs[0]["command_id"]==posts[0]["command"])
        displacement=start_error=end_error=None
        if trace_ok and all(k in trace[0]["joints"] and k in trace[-1]["joints"] for k in arms):
            initial=[trace[0]["joints"][k] for k in arms]
            final=[trace[-1]["joints"][k] for k in arms]
            displacement=max(abs(a-b) for a,b in zip(initial,final))
            start_error=math.sqrt(sum(v*v for v in initial)/len(initial))
            end_error=math.sqrt(sum(v*v for v in final)/len(final))
        business_ok=bool(answer.get("posture")=="travel" and host_ok and displacement is not None and
                         displacement>.05 and end_error<start_error and all(not x["left_contact"] and not x["right_contact"] for x in trace))
        detail.update(host_linked=host_ok,max_joint_delta_rad=displacement,start_joint_rms_rad=start_error,end_joint_rms_rad=end_error)
    save(out/"native.json",dict(before=before,after=after,jobs=jobs,schedules=schedules,issued=issued,gates=gates,host=posts,
                                begin_ns=t0,end_ns=t1))
    result=dict(group=spec["group"],block=spec["block"],group_round=idx,pair=idx,order_in_pair=spec["order_in_pair"],
                attempt=1,guest_attempt=spec["attempt"],formal=True,load="idle",box_in_chain=None,ability=name,directory=str(out.relative_to(w.parent)),
                started=started,ended=ended,invocation=inv,framework_task=dbg.get("framework_task_id"),status=api["status"],
                passed=bool(api_ok and queue_ok and sched_ok and trace_ok and business_ok),api_ok=api_ok,queue_ok=queue_ok,
                scheduler_ok=sched_ok,trajectory_ok=trace_ok,business_ok=business_ok,elapsed_s=api["elapsed_s"],wall_s=(t1-t0)/1e9,
                physical_samples=len(trace),host_commands=len(posts),worker_job=jobs[0]["job"] if jobs else None,
                callback_cpu_ns=jobs[0]["callback_cpu_ns"] if jobs else None,scene=scene,generation=start["generation"],
                kernel=cfg["kernel_sha256"],**detail)
    save(out/"result.json",result)
    register(result)
    if not result["passed"]:
        raise RuntimeError("Formal measurement needs review in "+str(out))
    return result,answer
def release():
    subprocess.run([sys.executable,str(w.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
    physics=read(trial/"private-runtime.json")
    proc=Path("/proc")/str(physics["pid"])
    assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
    assert read(trial/"exp_a/scene-release.json")["guest_released"] and b"plugin-mujoco" in (proc/"cmdline").read_bytes()
    os.kill(physics["pid"],signal.SIGTERM)
results=[]
issue=None
try:
    mark("source_navigation_setup")
    step=fixed_skill_steps(client.skill_versions)[0]
    code,reply=client.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],trial.name+"-setup")
    eid=extract_execution_id(reply)
    assert code in (200,201,202) and eid
    nav=client.wait_robot_execution(eid,timeout=client.exec_timeout)
    save(trial/"source-navigation.json",nav)
    assert nav["execution"]["status"].lower()=="completed"
    for idx in spec["rounds"]:
        setup=trial/f"setup-{idx:02}"
        setup.mkdir()
        mark("locating_source",idx,"GenerateCandidates")
        located=actual_setup(loc["role"],"LocateObject",loc["input"],setup/"locate.json")
        obs,=[o for o in located["observations"] if o["kind"]=="target_pose"]
        value=obs["value"]
        payload=dict(object_ref=value["object_ref"],target_pose=value["pose"],object_extent_m=value["extent_m"],
                     target_revision=obs["revision"],preferred_strategy="auto",maximum_candidates=4)
        planned=spec.get("measurements_by_round",{}).get(str(idx),["GenerateCandidates","MoveToPosture"])
        if "GenerateCandidates" in planned:
            res,answer=measure("grasp_planning","GenerateCandidates",payload,idx,trial/f"{idx:02}-GenerateCandidates",located)
            results.append(res)
            candidate_invocation=res["invocation"]
        else:
            regenerated=actual_setup("grasp_planning","GenerateCandidates",payload,setup/"untimed-candidates.json")
            candidate_invocation=regenerated["invocation_id"]
            answer=regenerated["result"]
        if "MoveToPosture" not in planned: continue
        chosen=next(c for c in answer["candidates"] if c["strategy"]=="direct_bilateral")
        mark("preparing_clearance",idx,"MoveToPosture")
        actual_setup("end_effector","SetOpening",dict(tools=chosen["opening_setpoints"]),setup/"opening.json")
        command=dict(targets=chosen["clearance_poses"],coordination="synchronized",purpose="clearance",object_ref=value["object_ref"],
                     candidate_id=chosen["candidate_id"],target_revision=obs["revision"],maximum_speed_mps=.15,required_contact_tools=[])
        save(setup/"clearance-request.json",command)
        def send_clearance(name):
            reply=invoke("manipulator_motion","MoveEndEffector",command)
            save(setup/(name+".json"),reply)
            detail=reply["debug"]
            guards=[r for r in read_receipts(guest,"grasp-dispatch") if r["invocation"]==detail["invocation_id"]]
            save(setup/(name+"-gate.json"),guards)
            return reply,guards
        received_since=time.monotonic_ns()
        reply,guards=send_clearance("clearance")
        if reply["status"]!="succeeded" and spec.get("on_confirmed_expiry"):
            error=reply["debug"].get("error",{})
            guard,=guards
            if (error!={"code":"VISION_REJECTED","message":"Frame expired during geometry revalidation"}
                or guard["allowed"] or not guard.get("recovery_hold_confirmed")
                or guard.get("safety_final_age_upper_ns",0)<=1_500_000_000
                or not 0<guard.get("new_final_age_upper_ns",0)<=1_500_000_000
                or guard["candidate_invocation"]!=candidate_invocation):
                raise RuntimeError("Clearance failure outside observed recovery conditions")
            host_log=trial/"host-command-receipts.jsonl"
            if any(json.loads(line)["received_ns"]>=received_since for line in host_log.open() if line.strip()):
                raise RuntimeError("A host action occurred after the failed clearance submission")
            capture=next(c for c in default_ability_cases() if c["task_name"]=="CaptureRGBD")
            rgbd=actual_setup(capture["role"],"CaptureRGBD",capture["input"],setup/"clearance-recovery-capture.json")
            frames=[v for v in read_receipts(guest,"vision") if v["invocation"]==rgbd["invocation_id"] and v["sensor"]=="camera.depth"]
            frame,=frames
            save(setup/"clearance-recovery-depth.json",frame)
            if not (frame["scene"]==scene and frame["generation"]==guard["generation"] and frame["size"]>0
                    and frame["sequence"]>guard["new_sequence"] and frame["host_capture_ns"]>guard["new_host_capture_ns"]
                    and 0<=time.monotonic_ns()-frame["host_capture_ns"]<=1_500_000_000):
                raise RuntimeError("Recovery capture did not deliver a fresh independent depth frame")
            reply,guards=send_clearance("clearance-after-fresh-frame")
        if reply["status"]!="succeeded":
            raise RuntimeError("Untimed clearance failed: "+str(reply["debug"].get("error",{}))[:110])
        assert len(guards)==1 and guards[0]["allowed"] and guards[0]["candidate_invocation"]==candidate_invocation
        res,_=measure("manipulator_motion","MoveToPosture",{"posture":"travel"},idx,trial/f"{idx:02}-MoveToPosture")
        results.append(res)
except Exception as error:
    issue=type(error).__name__+": "+str(error)[:210]
finally:
    release()
save(trial/"worker-block.json",dict(**spec,verified=not issue and len(results)==spec.get("expected_calls",10),issue=issue,
                                     passed_calls=len(results),completed=now()))
mark("verified" if not issue else "needs_review")
if issue: raise SystemExit(issue)
