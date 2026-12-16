import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, "scripts/bench")
from common import SemanticClient

p = argparse.ArgumentParser()
p.add_argument("guest", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--preheat-log", type=Path)
args = p.parse_args()
g, out = args.guest.resolve(), args.out
cfg = json.loads((g / "continue-run.json").read_text())
boot = json.loads((out / "boot-evidence.json").read_text())
raw = json.loads((out / "result.json").read_text())["s3_live_ai"]
proc_id = int((g / "run/pid").read_text())
assert boot["guest_pid"] == proc_id
proc = Path("/proc") / str(proc_id)
assert str(g / "run/qmp.sock").encode() in (proc / "cmdline").read_bytes()
key = (g / "admin-password").read_text().strip()
studio = f"http://127.0.0.1:{cfg['port']}"
c = SemanticClient(studio, "http://127.0.0.1:8036", "admin", key, timeout=22, target="starry")
c.login()
project = c.resolve_project()
scene = re.findall(r"PREHEAT_OK instance_id=([-a-f0-9]+)", (args.preheat_log or (out / "runner.log")).read_text())[-1]
s = c.api("GET", f"/api/v1/projects/{project}/simulation/snapshot").get("simulation") or {}
assert (s.get("instance") or {}).get("instance_id") == scene
assert c.runtime("GET", "/api/v1/runtime")["active_instance_id"] == scene
wf = raw.get("workflow_id")
terminal = {"completed", "stopped", "failed", "cancelled", "canceled", "interrupted"}
def stamp(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def save(name, doc):
    with (out / name).open("x") as f:
        json.dump(dict(time=stamp(), **doc), f, indent=2)
        f.write("\n")

if wf:
    path = f"/api/v1/projects/{project}/workflows/{wf}"
    def get_workflow():
        w = c.api("GET", path + "/view")["workflow_view"]["workflow"]
        assert w["id"] == wf and w["project_id"] == project
        return w
    v = get_workflow()
    if v["status"] not in terminal and v["status"] != "stopping":
        d = c.get_device()
        ids = [s.get("execution_id") for t in raw.get("tasks", []) for s in t.get("subtasks", [])]
        assert not d.get("current_execution_id") or d["current_execution_id"] in ids
        save("workflow-stop-intent.json", dict(workflow=wf, scene=scene, revision=v["revision"]))
        try:
            c.api("POST", path + "/stop", {"expected_revision": v["revision"]}, timeout=80)
        except OSError as e:
            print("workflow stop observation", type(e).__name__, flush=True)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        v = get_workflow()
        if v["status"] in terminal:
            break
        time.sleep(8)
    else:
        raise RuntimeError("Workflow stop did not reach terminal state")
d = c.get_device()
assert d["status"] in ("idle", "ready", "interrupted") and not d.get("current_execution_id")
c.api("DELETE", "/api/v1/settings/keys/deepseek", expected=(200, 204, 404))
save("scene-stop-intent.json", dict(scene=scene, workflow=wf, guest_pid=proc_id, robot=d["status"]))
try:
    c.api("POST", f"/api/v1/projects/{project}/simulation/instances/{scene}/stop", {}, timeout=80)
    print("Owned scene stop API returned", flush=True)
except Exception as e:
    print("Scene stop request observed", type(e).__name__, flush=True)
deadline = time.monotonic() + 900
while time.monotonic() < deadline:
    rr = c.runtime("GET", "/api/v1/runtime", timeout=12)
    if rr.get("state") in ("ready", "idle") and not rr.get("active_instance_id"):
        break
    assert rr["active_instance_id"] == scene
    time.sleep(10)
else:
    raise RuntimeError("Scene was not released")
subprocess.run(["bash", "scripts/democtl.sh", "stop"], check=True, timeout=320,
               env=dict(os.environ, EMBODIED_GUEST_DIR=str(g), EMBODIED_STUDIO_PORT=str(cfg["port"])))
for _ in range(30):
    if not proc.exists():
        break
    time.sleep(1)
else:
    raise RuntimeError("Guest process has not exited after normal shutdown")
save("scene-release.json", dict(guest_pid=proc_id, scene=scene, workflow=wf, scene_released=True, guest_released=True))
print("Released only the recorded scene and guest.", flush=True)
