"""Measure one predeclared S1 PlanRoute invocation in an isolated StarryOS guest."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0, "scripts/bench")
from common import SemanticClient, TrajectorySampler
from current_native_trial import qemu_runtime_identity
from exp_a_latency import default_ability_cases
from scheduler_receipts import read_receipts

w = Path(__file__).resolve().parent
guest = Path(sys.argv[1])
def read(p):
    return json.loads(p.read_text())

def save(p, value):
    with p.open("x") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)

cfg = read(guest / "continue-run.json")
trial = w.parent / cfg["stage"]
assert trial.name.startswith("D2-formal-s1-route-")
base_name, sep, suffix = trial.name.rpartition("-a")
attempt = int(suffix) if sep and suffix.isdigit() else 1
planned = base_name if attempt > 1 else trial.name
design = next(r for r in read(w / "serial-v221d-route.json")["runs"] if r["directory"] == planned)
design = dict(design, directory=trial.name, attempt=attempt)
start = read(trial / "formal-start.json")
assert design["group"] == ("Opt1+Opt2" if "ability-scheduler" in cfg["mechanisms"] else "Opt2")
assert start["ability"] == "PlanRoute" and start["generation"] >= 1
qemu = qemu_runtime_identity(start["guest_pid"])
assert qemu["kvm_device_open"] and qemu["kvm_vm_open"] and qemu["vcpu_handles"]==["0","1"]
save(trial / "s1-virtualization.json", qemu)
capture = read(trial / "capture-result.json")["capture"]["debug"]["invocation_id"]
preflight = read_receipts(guest, "scheduler")
registered = [r for r in preflight if r.get("invocation") == capture and r.get("registered") and r.get("unregistered")]
assert bool(registered) == (design["group"] == "Opt1+Opt2")
scene = start["scene"]
client = SemanticClient("http://127.0.0.1:"+str(cfg["port"]), "http://127.0.0.1:"+str(cfg["physics_port"]),
                        "admin",(guest/"admin-password").read_text().strip(),target="starry")
client.login()
client.instance_id = scene
assert client.runtime("GET","/api/v1/runtime")["active_instance_id"] == scene
case = next(c for c in default_ability_cases() if c["task_name"] == "PlanRoute")
before = client.get_embodied_status()["counters"]
prior = read_receipts(guest, "accel")
save(trial / "s1-preflight.json", dict(design=design,case=case,scene=scene,registered=registered,before=before))
sampler = TrajectorySampler(client, trial / "s1-trajectory.jsonl", hz=25)
sampler.start()
try:
    time.sleep(.4)
    started = datetime.now().astimezone().isoformat()
    begin = time.monotonic_ns()
    result = client.run_ability_debug(case["role"],case["task_name"],case["input"],timeout=client.ability_timeout)
    end = time.monotonic_ns()
    ended = datetime.now().astimezone().isoformat()
    save(trial / "s1-api.json",result)
    time.sleep(.4)
finally:
    trajectory = sampler.stop()
after = client.get_embodied_status()["counters"]
all_rows = read_receipts(guest,"accel")
assert all_rows[:len(prior)] == prior
rows = all_rows[len(prior):]
save(trial / "s1-native.json",dict(workers=rows,before=before,after=after))
data = result["debug"]
invocation = data["invocation_id"]
work = [r for r in rows if r["task"] == "PlanRoute" and r["invocation"] == invocation]
answer = data.get("result") or {}
same_scene = {(r["instance_id"], r["generation"]) for r in trajectory} == {(scene,start["generation"])}
poses = [r["base_pos"] for r in trajectory]
max_mm = max((math.dist(poses[0],p)*1000 for p in poses), default=None)
host_file = trial / "host-command-receipts.jsonl"
host = [r for r in map(json.loads,host_file.open()) if begin <= r["received_ns"] <= end] if host_file.is_file() else []
grants = after["accel_worker_grants"]-before["accel_worker_grants"]
finishes = after["accel_worker_finishes"]-before["accel_worker_finishes"]
terminal = after["accel_terminal"]-before["accel_terminal"]
valid = bool(len(work)==len(rows)==1 and work[0]["terminal"]==3 and work[0]["reaped"] and work[0]["callback_cpu_ns"]>0
             and 0<work[0]["submitted_ns"]<=work[0]["callback_start_ns"]<=work[0]["callback_end_ns"]<=work[0]["finished_ns"]
             and grants==finishes==terminal==1 and before["accel_used_slots"]==after["accel_used_slots"]==0)
passed = bool(result["status"]=="succeeded" and data.get("framework_task_id") and answer.get("route_ref")
              and answer.get("resolved_target",{}).get("pose")==case["input"]["target"]["pose"] and valid and same_scene
              and trajectory[0]["t_ns"]<=begin<end<=trajectory[-1]["t_ns"] and not host and max_mm<=1)
save(trial / "s1-result.json",dict(**design,started=started,ended=ended,passed=passed,status=result["status"],
     invocation=invocation,framework_task=data.get("framework_task_id"),route_ref=answer.get("route_ref"),scene=scene,
     generation=start["generation"],seed=start["seed"],kernel=cfg["kernel_sha256"],elapsed_s=result["elapsed_s"],
     wall_s=(end-begin)/1e9,trajectory_samples=len(trajectory),max_base_mm=max_mm,host_commands=len(host),
     worker_verified=valid,grants=grants,finishes=finishes,terminal=terminal,
     callback_cpu_ns=work[0]["callback_cpu_ns"] if work else None))
suite_code=0
declared=w/"s1-sensor-order.json"
if passed and declared.is_file() and design["pair"] in read(declared)["route_pairs"]:
    suite_code=subprocess.run([sys.executable,"-Bu",str(w/"serial_v221d_sensors.py"),str(guest)]).returncode
gripper_order=w/"s1-gripper-order.json"
if passed and not suite_code and gripper_order.is_file() and design["pair"] in read(gripper_order)["route_pairs"]:
    suite_code=subprocess.run([sys.executable,"-Bu",str(w/"serial_v221d_gripper.py"),str(guest)]).returncode
subprocess.run([sys.executable,str(w.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
pid = read(trial / "private-runtime.json")["pid"]
proc = Path("/proc")/str(pid)
assert b"plugin-mujoco" in (proc/"cmdline").read_bytes()
assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
os.kill(pid,signal.SIGTERM)
if not passed:
    raise SystemExit("PlanRoute needs review")

if suite_code:
    raise SystemExit("S1 capability suite needs review")
