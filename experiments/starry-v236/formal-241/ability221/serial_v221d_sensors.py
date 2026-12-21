"""Measure three original S1 APIs after the route benchmark in an owned idle guest."""
from datetime import datetime
import json
import math
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,"scripts/bench")
from common import SemanticClient, TrajectorySampler
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from scheduler_receipts import read_receipts

w=Path(__file__).resolve().parent
guest=Path(sys.argv[1])
def read(p):
    return json.loads(p.read_text())
def save(p,data):
    with p.open("x") as f:json.dump(data,f,ensure_ascii=False,indent=2)
def replace(p,data):
    tmp=p.with_suffix(".state.tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(p)
def now():
    return datetime.now().astimezone().isoformat()
cfg=read(guest/"continue-run.json")
trial=w.parent/cfg["stage"]
route=read(trial/"s1-result.json")
start=read(trial/"formal-start.json")
order=read(w/"s1-sensor-order.json")
calls=[r for r in order["calls"] if r["route_pair"]==route["pair"] and r["group"]==route["group"]]
assert route["passed"] and len(calls)==15
dest=trial/"sensor-series"
dest.mkdir()
state=trial/"sensor-series-state.json"
cases={v["task_name"]:v for v in default_ability_cases()}
client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                      "admin",(guest/"admin-password").read_text().strip(),target="starry")
client.login()
scene=start["scene"]
client.instance_id=scene
qemu=qemu_runtime_identity(start["guest_pid"])
assert qemu["kvm_device_open"] and qemu["kvm_vm_open"] and qemu["vcpu_handles"]==["0","1"]
assert client.runtime("GET","/api/v1/runtime")["active_instance_id"]==scene
save(dest/"boot.json",dict(boot=read(trial/"exp_a/boot-evidence.json"),qemu=qemu,scene=scene,generation=start["generation"],
                            route_invocation=route["invocation"],route_ended=route["ended"]))
offset={kind:len(read_receipts(guest,kind)) for kind in ("vision","gate","scheduler")}
def register(summary):
    p=trial/"ability-ledger.json"
    matrix=read(p)
    cell,=[r for r in matrix["formal_cells"] if r["case"]==summary["ability"] and r["group"]==route["group"] and r["load"]=="idle"]
    assert not any(r.get("group_round")==summary["group_round"] for r in cell["trials"])
    cell["trials"].append(summary)
    cell["attempted"]+=1
    cell["passed" if summary["passed"] else "failed"]+=1
    cell["missing"]=cell["target"]-cell["attempted"]
    matrix["updated"]=now()
    replace(p,matrix)
def measure(spec):
    name=spec["ability"]
    case=cases[name]
    out=dest/f"{spec['group_round']:02}-{name}"
    out.mkdir()
    replace(state,dict(phase="measuring",observed=now(),directory=str(out.relative_to(w.parent)),**spec))
    before=client.get_embodied_status()["counters"]
    sampler=TrajectorySampler(client,out/"trajectory.jsonl",hz=25)
    sampler.start()
    try:
        time.sleep(.35)
        started=now()
        t0=time.monotonic_ns()
        resp=client.run_ability_debug(case["role"],name,case["input"],timeout=client.ability_timeout)
        t1=time.monotonic_ns()
        ended=now()
        save(out/"api.json",resp)
        time.sleep(.35)
    finally:
        trace=sampler.stop()
    after=client.get_embodied_status()["counters"]
    dbg=resp["debug"]
    inv=dbg["invocation_id"]
    scheduled=route["group"]=="Opt1+Opt2"
    kinds=["scheduler"]
    if name=="CaptureRGBD":kinds.append("vision")
    if name=="LocateObject":kinds.append("gate")
    streams={}
    for kind in kinds:
        data=read_receipts(guest,kind,skip_lines=offset[kind])
        offset[kind]+=len(data)
        streams[kind]=data
    save(out/"native.json",dict(before=before,after=after,receipts=streams))
    api_ok=bool(resp["status"]=="succeeded" and dbg.get("framework_task_id") and
                dbg["invocation_id"]==resp["debug_id"] and dbg["robot_id"]==client.robot_id)
    sched=streams.get("scheduler",[])
    sched_ok=(all(v["task"]==name and v["invocation"]==inv and v.get("registered") and v.get("unregistered")
                  and v["start_ns"]<v["end_ns"] and v["after_cpu_ns"]>=v["before_cpu_ns"] for v in sched)
              and len(sched)==int(scheduled and name in ("CaptureRGBD","LocateObject"))
              and after["registered"]==before["registered"]==0 and
              after["registration_rejects"]==before["registration_rejects"])
    snapshot_ok=(len(trace)>1 and trace[0]["t_ns"]<=t0<t1<=trace[-1]["t_ns"] and
                 all(r["instance_id"]==scene and r["generation"]==start["generation"] for r in trace) and
                 max(b["t_ns"]-a["t_ns"] for a,b in zip(trace,trace[1:]))<=500_000_000)
    host=trial/"host-command-receipts.jsonl"
    posts=[r for r in map(json.loads,host.open()) if t0<=r["received_ns"]<=t1] if host.is_file() else []
    motion=max((math.dist(trace[0]["base_pos"],r["base_pos"])*1000 for r in trace),default=None)
    delta=after["buffer_imported_objects"]-before["buffer_imported_objects"]
    sensor_ok=True
    detail={}
    observations=dbg.get("observations") or []
    if api_ok and name=="GetRobotState":
        values=[o["value"] for o in observations if o["kind"]=="robot.state"]
        sensor_ok=(len(values)==1 and values[0]["robot_id"]==dbg["robot_id"] and
                   values[0]["generation"]==start["generation"] and bool(values[0]["joint_positions"]) and delta==0)
    elif api_ok and name=="CaptureRGBD":
        save(out/"capture-result.json",dict(scene=scene,before=before,after=after,capture=resp))
        proof_run=subprocess.run([sys.executable,str(w/"verify_sensor_receipts.py"),str(guest),str(out)],capture_output=True,text=True)
        if proof_run.returncode:
            (out/"collection-error.log").write_text(proof_run.stderr[-2200:])
            sensor_ok=False
        else:
            frames=streams["vision"]
            proof=read(out/"verified-camera-artifacts.json")
            sensor_ok=(delta==len(frames)==2 and {f["sensor"] for f in frames}=={"camera.rgb","camera.depth"}
                       and all(f["invocation"]==inv and f["scene"]==scene and f["generation"]==start["generation"]
                               and proof["published_sha256"][Path(f["artifact"]).name]==f["sha256"] for f in frames))
            detail["pixel_hashes"]=[f["sha256"] for f in frames]
    elif api_ok and name=="LocateObject":
        gates=streams["gate"]
        values=[o for o in observations if o["kind"]=="target_pose"]
        sensor_ok=(delta==len(gates)==len(values)==1 and gates[0]["invocation"]==inv and gates[0]["scene"]==scene
                   and gates[0]["reference"]==values[0]["revision"] and gates[0]["generation"]==start["generation"]
                   and gates[0]["allowed"] and gates[0]["buffer_released"] and gates[0]["buffer_handle"]>0
                   and 0<gates[0]["age_upper_ns"]<=1_500_000_000 and values[0]["value"]["object_ref"]==case["input"]["object_ref"]
                   and after["vision_frame_accepts"]-before["vision_frame_accepts"]==1)
        if gates:detail["source_sha256"]=gates[0].get("sha256")
    passed=bool(api_ok and sched_ok and snapshot_ok and sensor_ok and motion is not None and motion<=1 and not posts)
    summary=dict(**spec,directory=str(out.relative_to(w.parent)),started=started,ended=ended,invocation=inv,
                 framework_task=dbg.get("framework_task_id"),status=resp["status"],passed=passed,
                 api_ok=api_ok,scheduler_ok=sched_ok,trajectory_ok=snapshot_ok,observation_ok=sensor_ok,
                 elapsed_s=resp["elapsed_s"],wall_s=(t1-t0)/1e9,scene=scene,generation=start["generation"],
                 seed=start["seed"],kernel=route["kernel"],host_commands=len(posts),trajectory_samples=len(trace),
                 base_motion_mm=motion,buffer_imports=delta,registered_callbacks=len(sched),**detail)
    save(out/"result.json",summary)
    register(summary)
    if not passed:raise RuntimeError(f"Measured {name} failed, see {out}")
    return summary
results=[]
try:
    for spec in calls:
        results.append(measure(spec))
    assert len({r["invocation"] for r in results})==len(results)
    save(dest/"completed.json",dict(verified=True,calls=len(results),order=order["route_pairs"],results=results))
    replace(state,dict(phase="verified",observed=now(),calls=len(results)))
except Exception as error:
    current=read(state) if state.exists() else {}
    current.update(phase="needs_review",observed=now(),reason=f"{type(error).__name__}: {error}"[:260])
    replace(state,current)
    raise
