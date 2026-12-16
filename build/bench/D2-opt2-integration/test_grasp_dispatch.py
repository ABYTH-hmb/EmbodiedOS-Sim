"""Exercise the actual SDK clearance dispatch on the same issued physical grasp candidate."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0,"scripts/bench")
from common import SemanticClient, TrajectorySampler, extract_execution_id, fixed_skill_steps
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from scheduler_receipts import read_receipts

w = Path(__file__).resolve().parent
guest = Path(sys.argv[1])
def read(p):
    return json.loads(p.read_text())
def save(p,value):
    with p.open("x") as f:
        json.dump(value,f,indent=2,ensure_ascii=False)
cfg = read(guest/"continue-run.json")
trial = w.parent/cfg["stage"]
assert trial.name.startswith("D2-diag-dispatch-opt2-feedback-") and "grasp-clearance-dispatch" in cfg["mechanisms"]
pid = int((guest/"run/pid").read_text())
live = qemu_runtime_identity(pid)
assert live["kvm_device_open"] and live["kvm_vm_open"] and live["vcpu_handles"]==["0"]
save(trial/"dispatch-virtualization.json",live)
scene = read(trial/"exp_a/fault-ready.json")["scene_id"]
client = SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                        "admin",(guest/"admin-password").read_text().strip(),target="starry")
client.login()
client.instance_id = scene
assert client.runtime("GET","/api/v1/runtime")["active_instance_id"]==scene
def mode(value):
    assert value in ("observe","enforce")
    tag = "SCOPE"+secrets.token_hex(5)
    cmd = f"p=/etc/embodied-platform/grasp-dispatch-mode; echo {value} > $p.new && mv $p.new $p && test \"$(cat $p)\" = {value} && echo {tag[:5]}'{tag[5:]}'"
    channel = guest/"run/console.sock"
    assert os.fsencode(channel) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(1)
        sock.connect(str(channel))
        sock.sendall(b"\x15"+cmd.encode()+b"\n")
        end = time.monotonic()+12
        buf = b""
        while time.monotonic()<end and tag.encode() not in buf.splitlines():
            try: part=sock.recv(8192)
            except socket.timeout: continue
            if not part: break
            buf+=part
        assert tag.encode() in buf.splitlines(), "Policy not read back"

def ability(role,name,payload,path):
    result = client.run_ability_debug(role,name,payload,timeout=120)
    save(path,result)
    return result

def run():
    step = fixed_skill_steps(client.skill_versions)[0]
    code,body = client.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],trial.name+"-navigation")
    eid = extract_execution_id(body)
    assert code in (200,201,202) and eid
    nav = client.wait_robot_execution(eid,timeout=client.exec_timeout)
    save(trial/"dispatch-navigation.json",nav)
    assert nav["execution"]["status"]=="completed"
    loc = next(c for c in default_ability_cases() if c["task_name"]=="LocateObject")
    located = ability(loc["role"],loc["task_name"],loc["input"],trial/"dispatch-locate.json")
    assert located["status"]=="succeeded"
    observation, = [o for o in located["debug"]["observations"] if o["kind"]=="target_pose"]
    value = observation["value"]
    args = dict(object_ref=value["object_ref"],target_pose=value["pose"],object_extent_m=value["extent_m"],
                target_revision=observation["revision"],preferred_strategy="auto",maximum_candidates=4)
    result = ability("grasp_planning","GenerateCandidates",args,trial/"dispatch-candidates.json")
    assert result["status"]=="succeeded"
    candidate = next(c for c in result["debug"]["result"]["candidates"] if c["strategy"]=="direct_bilateral")
    opening = ability("end_effector","SetOpening",dict(tools=candidate["opening_setpoints"]),trial/"dispatch-opening.json")
    assert opening["status"]=="succeeded"
    command = dict(targets=candidate["clearance_poses"],coordination="synchronized",purpose="clearance",
                   object_ref=value["object_ref"],candidate_id=candidate["candidate_id"],target_revision=observation["revision"],
                   maximum_speed_mps=.15,required_contact_tools=[])
    save(trial/"dispatch-request.json",command)
    # Test the refusal first so both calls start from the same arm pose.
    outcomes=[]
    for policy in ("enforce","observe"):
        dest=trial/policy
        dest.mkdir()
        mode(policy)
        before=client.get_embodied_status()["counters"]
        sampler=TrajectorySampler(client,dest/"trajectory.jsonl",hz=25)
        sampler.start()
        try:
            time.sleep(.45)
            begin=time.monotonic_ns()
            action=ability("manipulator_motion","MoveEndEffector",command,dest/"ability.json")
            end=time.monotonic_ns()
            time.sleep(1.1)
        finally:
            trace=sampler.stop()
        after=client.get_embodied_status()["counters"]
        inv=action["debug"]["invocation_id"]
        gates=[r for r in read_receipts(guest,"grasp-dispatch") if r["invocation"]==inv]
        safety=[r for r in read_receipts(guest,"gate") if r["invocation"]==inv and r["boundary"]=="motion"]
        hosts=trial/"host-command-receipts.jsonl"
        posts=[r for r in map(json.loads,hosts.open()) if begin<=r["received_ns"]<=end] if hosts.is_file() else []
        save(dest/"receipts.json",dict(origin=gates,safety=safety,posts=posts,before=before,after=after))
        assert len(gates)==len(safety)==1, "Missing SDK original/safety decision"
        g,sg=gates[0],safety[0]
        joints=[k for k in trace[0]["joints"] if "arm" in k or "shoulder" in k or "elbow" in k or "wrist" in k]
        assert joints, "No arm joints measured"
        arm=max(abs(r["joints"][k]-trace[0]["joints"][k]) for r in trace for k in joints)
        delta=after["vision_frame_rejects"]-before["vision_frame_rejects"]
        linked=(g.get("locate_invocation")==located["debug"]["invocation_id"] and g.get("candidate_invocation")==result["debug"]["invocation_id"]
                and g["scene"]==scene and g["generation"]==sg["generation"] and g["command"]==sg["reference"]
                and sg["allowed"] and g["safety_sha256"]==sg["sha256"] and g["safety_sequence"]==sg["sequence"]
                and sg["age_upper_ns"]<=1_500_000_000 and g.get("age_lower_ns",0)>1_500_000_000
                and {(r["instance_id"],r["generation"]) for r in trace}=={(scene,g["generation"])}
                and trace[0]["t_ns"]<=begin<end<=trace[-1]["t_ns"]
                and max(b["t_ns"]-a["t_ns"] for a,b in zip(trace,trace[1:]))<=500_000_000)
        if policy=="enforce":
            valid=(not g["allowed"] and g.get("kernel_allowed") is False and g.get("hold_confirmed") and delta==1
                   and not posts and not sg.get("runtime_ack") and action["status"] in ("failed","rejected") and arm<.01)
        else:
            valid=(g["allowed"] and delta==0 and len(posts)==1 and posts[0]["command"]==g["command"]
                   and posts[0]["scene"]==scene and sg.get("runtime_ack") and action["status"]=="succeeded" and arm>.01)
        summary=dict(policy=policy,passed=bool(linked and valid),source=g.get("source_sha256"),candidate_id=command["candidate_id"],
                     invocation=inv,command=g["command"],original_age_min_s=g.get("age_lower_ns",0)/1e9,
                     safety_age_max_s=sg["age_upper_ns"]/1e9,arm_displacement_rad=arm,host_posts=len(posts),reject_delta=delta,
                     samples=len(trace),generation=g["generation"])
        save(dest/"verdict.json",summary)
        outcomes.append(summary)
        if not summary["passed"]:break
    passed=len(outcomes)==2 and all(r["passed"] for r in outcomes)
    save(trial/"dispatch-result.json",dict(passed=passed,cases=outcomes,navigation_execution=eid,
                                           scope="matched stale original at first clearance SDK dispatch"))
    if not passed:raise RuntimeError("Dispatch observations require review")

try:
    run()
finally:
    subprocess.run([sys.executable,str(w.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
    physics=read(trial/"private-runtime.json")["pid"]
    proc=Path("/proc")/str(physics)
    assert b"plugin-mujoco" in (proc/"cmdline").read_bytes()
    assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
    os.kill(physics,signal.SIGTERM)
