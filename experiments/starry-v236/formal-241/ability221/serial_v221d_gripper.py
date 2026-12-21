"""Measure a real two-clamp opening on the original unloaded scene, after the timed route."""
from datetime import datetime
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, "scripts/bench")
from common import SemanticClient, TrajectorySampler
from current_native_trial import qemu_runtime_identity
from scheduler_receipts import read_receipts

w = Path(__file__).resolve().parent
guest = Path(sys.argv[1])

def read(path):
    return json.loads(path.read_text())

def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)

def replace(path, value):
    tmp = path.with_suffix(".gripper.tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)

def now():
    return datetime.now().astimezone().isoformat()

cfg = read(guest / "continue-run.json")
trial = w.parent / cfg["stage"]
route = read(trial / "s1-result.json")
start = read(trial / "formal-start.json")
order = read(w / "s1-gripper-order.json")
calls = [row for row in order["calls"] if row["route_pair"] == route["pair"] and row["group"] == route["group"]]
assert len(calls) == 5 and route["passed"]
dest = trial / "gripper-series"
dest.mkdir()
state = trial / "gripper-series-state.json"
qemu = qemu_runtime_identity(start["guest_pid"])
assert qemu["kvm_device_open"] and qemu["kvm_vm_open"] and qemu["vcpu_handles"]==["0","1"]
client = SemanticClient("http://127.0.0.1:" + str(cfg["port"]), "http://127.0.0.1:" + str(cfg["physics_port"]),
                        "admin", (guest / "admin-password").read_text().strip(), target="starry")
client.login()
scene = start["scene"]
client.instance_id = scene
assert client.runtime("GET", "/api/v1/runtime")["active_instance_id"] == scene
write(dest / "boot.json", dict(boot=read(trial / "exp_a/boot-evidence.json"), qemu=qemu,
                               scene=scene, generation=start["generation"], route_invocation=route["invocation"]))
sides = ("left", "right")
def move(position, force):
    tools = [{"tool_ref": "component://tool/" + side, "target_position_m": position,
              "maximum_force_n": force, "hold": False} for side in sides]
    return client.run_ability_debug("end_effector", "SetOpening", {"tools": tools}, timeout=client.ability_timeout)

def reached(api, position):
    states = ((api.get("debug") or {}).get("result") or {}).get("tool_states", {})
    return (api.get("status") == "succeeded" and len(states) == 2 and all(
        states.get("component://tool/" + side, {}).get("reached_target") is True and
        states["component://tool/" + side]["target_position"] == position and
        not states["component://tool/" + side]["sensor_fault"] for side in sides))

def measure(spec):
    out = dest / f"{spec['group_round']:02}-SetOpening"
    out.mkdir()
    replace(state, dict(**spec, phase="setup", observed=now(), directory=str(out.relative_to(w.parent))))
    setup = move(spec["setup_position_m"], spec["maximum_force_n"])
    write(out / "setup.json", setup)
    if not reached(setup, spec["setup_position_m"]):
        raise RuntimeError("Setup could not restore the unloaded clamps; no timed invocation submitted")
    before = client.get_embodied_status()["counters"]
    offset = len(read_receipts(guest, "scheduler"))
    sampler = TrajectorySampler(client, out / "trajectory.jsonl", hz=25)
    sampler.start()
    try:
        time.sleep(.35)
        replace(state, dict(**spec, phase="measuring", observed=now(), directory=str(out.relative_to(w.parent))))
        started = now()
        begin = time.monotonic_ns()
        api = move(spec["target_position_m"], spec["maximum_force_n"])
        end = time.monotonic_ns()
        ended = now()
        write(out / "api.json", api)
        time.sleep(.35)
    finally:
        trace = sampler.stop()
    after = client.get_embodied_status()["counters"]
    schedules = read_receipts(guest, "scheduler", skip_lines=offset)
    host = trial / "host-command-receipts.jsonl"
    posts = [x for x in map(json.loads,host.read_text().splitlines()) if begin <= x["received_ns"] <= end] if host.is_file() else []
    write(out / "native.json", dict(before=before, after=after, scheduler=schedules, posts=posts, begin_ns=begin, end_ns=end))
    dbg = api.get("debug") or {}
    inv = dbg.get("invocation_id")
    api_ok = bool(inv and api.get("debug_id") == inv and inv != setup["debug"]["invocation_id"] and
                  dbg.get("framework_task_id") and reached(api, spec["target_position_m"]))
    host_ok = bool(inv and sorted(x["command"] for x in posts) == [inv + ":tool:0", inv + ":tool:1"] and
                   all(x["scene"] == scene and x["generation"] == start["generation"] for x in posts))
    trace_ok = bool(len(trace)>1 and trace[0]["t_ns"] <= begin < end <= trace[-1]["t_ns"] and
                    all(x["instance_id"] == scene and x["generation"] == start["generation"] and
                        x.get("left_contact") is False and x.get("right_contact") is False for x in trace))
    motion = {}
    for side in sides:
        key = side + "_tote_clamp_joint"
        samples = [x["joints"].get(key) for x in trace]
        if samples and all(isinstance(value,(float,int)) for value in samples):
            motion[side] = dict(start_m=samples[0], end_m=samples[-1], displacement_m=samples[-1]-samples[0])
    motion_ok = len(motion) == 2 and all(abs(m["start_m"]) <= .003 and m["displacement_m"] >= .020 and
                                            abs(m["end_m"]-spec["target_position_m"]) <= .003 for m in motion.values())
    scheduler_ok = not schedules and before["registered"] == after["registered"] == 0
    passed = bool(api_ok and host_ok and trace_ok and motion_ok and scheduler_ok)
    result = dict(**spec, directory=str(out.relative_to(w.parent)), started=started, ended=ended, passed=passed,
                  status=api.get("status"), invocation=inv, setup_invocation=setup["debug"]["invocation_id"],
                  framework_task=dbg.get("framework_task_id"), api_ok=api_ok, host_ok=host_ok, trajectory_ok=trace_ok,
                  motion_ok=motion_ok, scheduler_ok=scheduler_ok, motion=motion, host_commands=len(posts),
                  scene=scene, generation=start["generation"], seed=start["seed"], kernel=route["kernel"],
                  elapsed_s=api.get("elapsed_s"), wall_s=(end-begin)/1e9, trajectory_samples=len(trace))
    write(out / "result.json", result)
    matrix_path = trial / "ability-ledger.json"
    matrix = read(matrix_path)
    cell, = [x for x in matrix["formal_cells"] if x["case"]=="SetOpening" and x["group"]==spec["group"] and x["load"]=="idle"]
    assert not any(x.get("group_round")==spec["group_round"] for x in cell["trials"])
    cell["trials"].append(result)
    cell["attempted"] += 1
    cell["passed" if passed else "failed"] += 1
    cell["missing"] = cell["target"] - cell["attempted"]
    matrix["updated"] = now()
    replace(matrix_path, matrix)
    if not passed:
        raise RuntimeError("SetOpening did not meet the measured checks in " + str(out))
    return result

try:
    results = [measure(spec) for spec in calls]
    assert len({x["invocation"] for x in results}) == len(results)
    write(dest / "completed.json", dict(verified=True, calls=len(results), results=results))
    replace(state, dict(phase="verified", observed=now(), calls=len(results)))
except Exception as error:
    last = read(state) if state.is_file() else {}
    replace(state, dict(last, phase="needs_review", observed=now(), reason=str(error)[:240]))
    raise
