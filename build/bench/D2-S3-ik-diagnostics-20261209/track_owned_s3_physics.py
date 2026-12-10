import argparse
import datetime as dt
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, "scripts/bench")
from common import SemanticClient, TrajectorySampler, TERMINAL_WORKFLOW_STATUSES

parser = argparse.ArgumentParser(description="Continue read-only physical observation of one privately owned S3 trial")
parser.add_argument("guest", type=Path)
parser.add_argument("run_dir", type=Path)
parser.add_argument("scope_receipt", type=Path)
parser.add_argument("--observer-seconds", type=int, default=2400)
parser.add_argument("--continue-samples", type=Path)
args = parser.parse_args()
guest = args.guest.resolve()
scope = json.loads(args.scope_receipt.read_bytes())
pid = int((guest / "run/pid").read_text())
assert pid == scope["pid"] and str(guest / "run/qmp.sock").encode() in (Path("/proc") / str(pid) / "cmdline").read_bytes()
cfg = json.loads((guest / "continue-run.json").read_bytes())
boot = json.loads((args.run_dir / "boot-evidence.json").read_bytes())
assert cfg["port"] == boot["port"] and pid == boot["guest_pid"]

c = SemanticClient(f"http://127.0.0.1:{cfg['port']}", "http://127.0.0.1:8036", "admin",
                   (guest / "admin-password").read_text().strip(), timeout=20, target="starry")
c.login()
project = c.resolve_project()
assert project == scope["project_id"]
c.instance_id = scope["scene_id"]
assert c.runtime("GET", "/api/v1/runtime")["active_instance_id"] == c.instance_id
wf = scope["workflow"]["id"]
endpoint = f"/api/v1/projects/{project}/workflows/{wf}/view"

def get_view():
    value = c.api("GET", endpoint)["workflow_view"]
    require = value["workflow"]
    assert require["id"] == wf and require["project_id"] == project
    return value

def now():
    return dt.datetime.now().astimezone().isoformat()

def summarize(view):
    return (view["workflow"]["status"],
            [((s.get("spec") or {}).get("skill_name"),s["status"]) for s in view.get("subtasks") or []])

initial_view = get_view()
assert initial_view["workflow"]["status"] not in TERMINAL_WORKFLOW_STATUSES
prefix = "supplemental-followup" if args.continue_samples else "supplemental"
sampler = TrajectorySampler(c, out_jsonl=args.run_dir/f"{prefix}-trajectory.jsonl", hz=5)
first = sampler._capture_once()
assert first
historical = []
if args.continue_samples:
    assert args.continue_samples.resolve().parent == args.run_dir.resolve()
    with args.continue_samples.open() as records:
        historical = [json.loads(line) for line in records if line.endswith("}\n")]
    assert historical and historical[-1]["generation"] == first["generation"]
baseline = historical[0] if historical else first
assert abs(baseline["tote_pos"][2] - 0.319624) < 0.002
assert abs(baseline["tote_pos"][0]) < 0.002 and abs(baseline["tote_pos"][1] - 1.50) < 0.002
sampler.start()
stamp = now()
deadline = time.monotonic() + args.observer_seconds
old = None
view = initial_view
reason = "observation_window_expired"
try:
    while time.monotonic() < deadline:
        if c.runtime("GET", "/api/v1/runtime")["active_instance_id"] != c.instance_id:
            reason = "owned_scene_released"
            break
        try:
            view = get_view()
        except OSError:
            time.sleep(12)
            continue
        sig = summarize(view)
        if sig != old:
            print(now(), sig, flush=True)
            old = sig
        if view["workflow"]["status"] in TERMINAL_WORKFLOW_STATUSES:
            reason = "terminal_workflow"
            break
        time.sleep(12)
finally:
    sampler.stop()
    if historical:
        tail = sampler.samples
        sampler.samples = historical + [sample for sample in tail if sample["t_ns"] > historical[-1]["t_ns"]]
    outcome = {"workflow": wf, "scene": c.instance_id, "guest_pid": pid,
               "start_time": stamp, "end_time": now(), "outcome": reason,
               "first_tote_pos_m": baseline["tote_pos"], "source": "MuJoCo read-only supplemental 5 Hz",
               "metrics": sampler.compute_metrics(), "workflow_status": view["workflow"]["status"],
               "completed_phases": summarize(view)[1], "authoritative_workflow": view["workflow"]}
    with (args.run_dir/f"{prefix}-observation.json").open("x") as file:
        json.dump(outcome, file, indent=2, ensure_ascii=False)
        file.write("\n")
    print(now(), reason, json.dumps(outcome["metrics"]), flush=True)
