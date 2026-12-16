#!/usr/bin/env python3
import sys
import time
from pathlib import Path

REPO = Path("/home/oslab/core_race/EmbodiedOS-Sim")
sys.path.insert(0, str(REPO / "scripts/bench"))
import common


def main() -> int:
    pw = (REPO / "build/guest/admin-password").read_text(encoding="utf-8").strip()
    client = common.SemanticClient(
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8036",
        "admin",
        pw,
        timeout=180.0,
        target="starry",
        ready_timeout=3600.0,
        ability_timeout=120.0,
        exec_timeout=600.0,
    )
    t0 = time.monotonic()
    client.login()
    pid = client.resolve_project()

    try:
        pref = client.api("GET", f"/api/v1/projects/{pid}/simulation/runtime-preference")
        if not pref.get("runtime_profile_id"):
            client.api("PUT", f"/api/v1/projects/{pid}/simulation/runtime-preference", {"runtime_profile_id": "native-mujoco"})
    except common.SemanticError:
        pass

    client.api("POST", f"/api/v1/projects/{pid}/simulation/runtime/ensure?runtime_profile_id=native-mujoco", {})

    snap = client.api("GET", f"/api/v1/projects/{pid}/simulation/snapshot").get("simulation") or {}
    inst = snap.get("instance") or {}
    if inst.get("instance_id"):
        try:
            client.api("POST", f"/api/v1/projects/{pid}/simulation/instances/{inst['instance_id']}/stop", {})
        except common.SemanticError:
            pass
        try:
            client.api("POST", f"/api/v1/projects/{pid}/simulation/runtime/recover-interrupted", {"instance_id": inst["instance_id"]})
        except common.SemanticError:
            pass

    ps_list = client.api("GET", f"/api/v1/projects/{pid}/simulation/project-scenes").get("project_scenes") or []
    ps = next((x for x in ps_list if x.get("catalog_scene_id") == "depalletizing-r1pro"), None)
    if not ps:
        added = client.api(
            "POST",
            f"/api/v1/projects/{pid}/simulation/project-scenes",
            {"catalog_scene_id": "depalletizing-r1pro", "scene_version": "1.0.0", "default_variant_id": "layout_smoke"},
        )
        ps = added.get("project_scene") or added
    started = client.api(
        "POST",
        f"/api/v1/projects/{pid}/simulation/project-scenes/{ps['project_scene_id']}/instances",
        {"request_id": f"preheat-{int(time.time()*1000)}", "variant_id": "layout_smoke", "seed": 7, "headless": True},
        timeout=300.0,
    )
    s_inst = started.get("instance") or started
    client.instance_id = str(s_inst["instance_id"])
    client.generation = int(s_inst.get("generation") or 1)
    print(f"Started simulation instance {client.instance_id} (gen={client.generation}), polling every 15s...", flush=True)

    deadline = time.monotonic() + 3600.0
    last_summary = ""
    while time.monotonic() < deadline:
        ds = client.api("GET", "/api/v1/devices/snapshot").get("snapshot") or {}
        rob = {r["robot_id"]: r for r in ds.get("robots") or []}.get(client.robot_id) or {}
        pilot_st = (rob.get("pilot") or {}).get("status")
        af_st = (rob.get("ability_framework") or {}).get("status")
        healthy = sum(1 for a in (rob.get("abilities") or []) if a.get("healthy") and a.get("selected"))
        rob_st = str(rob.get("status") or "").lower()
        dev_full = {}
        if rob:
            try:
                dev_full = client.get_device()
            except common.SemanticError:
                dev_full = {}
        installed = {
            str(s.get("name")): str(s.get("version"))
            for s in (dev_full.get("installed_skills") or [])
            if s.get("enabled") and s.get("status") == "installed" and s.get("name") and s.get("version")
        }
        skills_ok = all(name in installed for name in common.SKILL_VERSIONS)
        summary = f"pilot={pilot_st} af={af_st} healthy={healthy}/7 status={rob_st} skills={sorted(installed.items())}"
        if summary != last_summary:
            print(f"[{time.monotonic() - t0:6.1f}s] {summary}", flush=True)
            last_summary = summary
        if pilot_st == "online" and af_st == "ready" and healthy >= 7 and rob_st in ("idle", "ready", "") and skills_ok:
            live = client.runtime("GET", f"/api/v1/scene-instances/{client.instance_id}")
            if live.get("state") == "running":
                dt = time.monotonic() - t0
                print(f"PREHEAT_OK instance_id={client.instance_id} generation={live.get('generation')} elapsed_s={dt:.1f} skills={installed}", flush=True)
                return 0
        time.sleep(15.0)

    print(f"PREHEAT_TIMEOUT after 3600s: {last_summary}", file=sys.stderr, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
