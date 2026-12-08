import json
import os
import sys
import time
from pathlib import Path

d2, guest, output_dir = map(Path, sys.argv[1:])
sys.path.insert(0, str(d2))
from common import SemanticClient

password = (guest / "admin-password").read_text().strip()
secrets = guest.parent / "run/bridge-secrets.json"
fd = os.open(secrets, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as stream:
    json.dump({"SEMANTIC_ADMIN_PASSWORD": password}, stream)
client = SemanticClient("http://127.0.0.1:13107", "http://127.0.0.1:18047", "admin", password, timeout=95)
client.login()
pid = client.resolve_project()
simulation = f"/api/v1/projects/{pid}/simulation"
instance = (client.api("GET", simulation + "/snapshot").get("simulation") or {}).get("instance") or {}
old_instance_id = instance.get("instance_id")
if old_instance_id and instance.get("state") not in ("stopped", "failed"):
    client.api("POST", simulation + f"/instances/{old_instance_id}/stop", {})
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        latest = (client.api("GET", simulation + "/snapshot").get("simulation") or {}).get("instance") or {}
        if latest.get("instance_id") != old_instance_id or latest.get("state") in ("stopped", "failed"):
            break
        time.sleep(2)
    else:
        raise RuntimeError("isolated native scene did not stop")
scene_url = simulation + "/project-scenes"
scenes = client.api("GET", scene_url).get("project_scenes") or []
catalog_scene = next(x for x in scenes if x.get("catalog_scene_id") == "depalletizing-r1pro")
response = client.api("POST", scene_url + "/" + catalog_scene["project_scene_id"] + "/instances", {
    "request_id": f"bridge-retest-{int(time.time())}",
    "variant_id": "layout_smoke",
    "seed": 7,
    "headless": True,
})
created = response.get("instance") or response
client.instance_id = created["instance_id"]
deadline = time.monotonic() + 240
while time.monotonic() < deadline:
    current = (client.api("GET", simulation + "/snapshot").get("simulation") or {}).get("instance") or {}
    if current.get("instance_id") == client.instance_id and current.get("state") == "running":
        client.generation = current["generation"]
        break
    if current.get("state") == "failed":
        raise RuntimeError("Bridge MuJoCo scene failed during restart")
    time.sleep(2)
else:
    raise RuntimeError("Bridge MuJoCo scene did not become ready")
snapshot = client.get_mujoco_snapshot()
(output_dir / "mujoco-fixture.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2))
print(f"Bridge fixture ready: {client.instance_id}, generation {client.generation}", flush=True)
