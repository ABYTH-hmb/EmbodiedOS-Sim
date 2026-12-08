"""Drive the fixed D2 scenario against the isolated latest-main guest."""
import argparse
import json
import sys
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("d2", type=Path)
parser.add_argument("guest", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.d2))
from common import SemanticClient, TrajectorySampler, extract_execution_id, fixed_skill_steps

args.out.mkdir(parents=True, exist_ok=True)
client = SemanticClient(
    "http://127.0.0.1:13107",
    "http://127.0.0.1:18047",
    "admin",
    (args.guest / "admin-password").read_text().strip(),
    timeout=100,
)
summary = {
    "commit": "ed8853712e82f20728d8b390ba96c349f761ae75",
    "semantic": "v0.1.4",
    "scene": "depalletizing-r1pro@1.0.0/layout_smoke",
    "seed": 7,
    "grasp_strategy": "left_extract_first",
    "background_load": "none",
    "native_vision_gate": False,
    "warmups": [],
    "steps": [],
}

def save(name, value):
    (args.out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

def checkpoint():
    save("acceptance-summary.json", summary)

def tote_xyz(snapshot):
    obj = next(item for item in snapshot.get("objects", []) if item.get("source_id") == "tote-large-smoke")
    return obj["pose"]["position"]

try:
    client.login()
    project = client.api("POST", "/api/v1/projects", {
        "name": f"Latest main native verification {int(time.time())}",
        "runtime_profile_id": "native-mujoco",
    })["project"]
    pid = project["id"]
    client.api("POST", f"/api/v1/projects/{pid}/activate", {})
    client.api("POST", f"/api/v1/projects/{pid}/simulation/project-scenes", {
        "catalog_scene_id": "depalletizing-r1pro",
        "scene_version": "1.0.0",
        "default_variant_id": "layout_smoke",
    })
    t0 = time.monotonic()
    device = client.ensure_ready(variant="layout_smoke", seed=7, wait_sec=650)
    summary["ready"] = {
        "elapsed_s": time.monotonic() - t0,
        "project_id": client.project_id,
        "instance_id": client.instance_id,
        "generation": client.generation,
        "pilot": (device.get("pilot") or {}).get("status"),
        "ability_framework": (device.get("ability_framework") or {}).get("status"),
        "selected_healthy": sum(1 for a in device.get("abilities", []) if a.get("selected") and a.get("healthy")),
    }
    print("ready", summary["ready"], flush=True)
    checkpoint()
    for _ in range(3):
        result = client.run_ability_debug("robot_state", "GetRobotState", {}, timeout=45)
        summary["warmups"].append({key: result[key] for key in ("status", "elapsed_s")})
        print("warmup", summary["warmups"][-1], flush=True)
        checkpoint()
        if result["status"] not in ("completed", "succeeded"):
            raise RuntimeError(f"GetRobotState ended as {result['status']}")
    initial_snapshot = client.get_mujoco_snapshot()
    save("mujoco-initial.json", initial_snapshot)
    summary["tote_initial_xyz_m"] = tote_xyz(initial_snapshot)
    steps = fixed_skill_steps()
    steps[1]["input"]["preferred_strategy"] = "left_extract_first"
    save("skill-inputs.json", steps)
    for step in steps:
        stage = step["id"]
        record = {"id": stage}
        summary["steps"].append(record)
        sampler = TrajectorySampler(client, args.out / f"{stage}.jsonl", hz=25)
        sampler.start()
        time.sleep(0.25)
        t_submit_ns = time.monotonic_ns()
        execution_id = ""
        try:
            http, submission = client.start_skill_execution(
                step["skill_name"], step["skill_version"], step["input"], f"main1207-{stage}",
            )
            save(f"{stage}-submission.json", submission)
            execution_id = extract_execution_id(submission)
            record.update(http=http, execution_id=execution_id)
            print("submit", record, flush=True)
            checkpoint()
            if not execution_id:
                raise RuntimeError(f"{stage} returned HTTP {http} without an execution ID")
            result = client.wait_robot_execution(execution_id, timeout=390, stop_on_waiting_agent=True)
            save(f"{stage}-execution.json", result)
            record["status"] = result.get("original_status") or result["execution"].get("status")
            time.sleep(0.5)
        except Exception:
            if execution_id:
                save(f"{stage}-last-execution.json", client.get_robot_execution(execution_id))
            raise
        finally:
            sampler.stop()
            record["elapsed_s"] = (time.monotonic_ns() - t_submit_ns) / 1e9
            record["trajectory"] = sampler.compute_metrics(t_submit_ns=t_submit_ns)
            snapshot = client.get_mujoco_snapshot()
            save(f"{stage}-snapshot.json", snapshot)
            record["tote_xyz_m"] = tote_xyz(snapshot)
            checkpoint()
            print("stage", record, flush=True)
        if record["status"] != "completed":
            raise RuntimeError(f"{stage} ended as {record['status']}")
    summary["result"] = "passed"
except Exception as exc:
    summary.update(result="failed", error=str(exc))
    raise
finally:
    checkpoint()
