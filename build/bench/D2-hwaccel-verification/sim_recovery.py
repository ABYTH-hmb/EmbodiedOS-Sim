"""Retire an owned simulated scene after a guard rejects workflow closure, preserving its original result."""
import json
import os
import time
from pathlib import Path
import sys
sys.path.insert(0,"scripts/bench")
import common

def isolate(c, workflow, receipt):
    old=c.resolve_project()
    snap=c.api("GET",f"/api/v1/projects/{old}/simulation/snapshot").get("simulation") or {}
    instance=snap.get("instance") or {}
    try:rt=c.runtime("GET","/api/v1/runtime",timeout=5)
    except common.SemanticError:
        c.api("POST",f"/api/v1/projects/{old}/simulation/runtime/ensure?runtime_profile_id=native-mujoco",{})
        rt=c.runtime("GET","/api/v1/runtime",timeout=10)
    assert rt["engine"]=="mujoco"
    wf=c.api("GET",f"/api/v1/projects/{old}/workflows/{workflow}/view")["workflow_view"]["workflow"]
    assert wf["id"]==workflow and wf.get("project_id",old)==old
    active=rt.get("active_instance_id")
    if active:
        assert active==instance.get("instance_id") and instance["layout"]=="layout_smoke"
        c.api("POST",f"/api/v1/projects/{old}/simulation/instances/{active}/stop",{},timeout=90)
        for _ in range(90):
            if not c.runtime("GET","/api/v1/runtime").get("active_instance_id"):break
            time.sleep(1)
        else:raise RuntimeError("Owned simulation still active")
    name=f"formal-recovery-{time.time_ns()}"
    created=c.api("POST","/api/v1/projects",{"name":name,"runtime_profile_id":"native-mujoco"})
    fresh=(created.get("project") or created)["id"]
    assert fresh!=old
    data=dict(original_project=old,workflow=workflow,prior_status=wf["status"],retired_scene=active,
              request_id=instance.get("request_id"),layout=instance.get("layout"),new_project=fresh,activation_succeeded=False,
              original_approval_preserved=True,reason="separate simulated scene after rejected workflow closure")
    try:
        c.api("POST",f"/api/v1/projects/{fresh}/activate",{})
        c.project_id="";assert c.resolve_project()==fresh
        data["activation_succeeded"]=True
    except common.SemanticError as error:
        data["activation_error"]=str(error)[:400]
        raise
    finally:
        receipt.write_text(json.dumps(data,indent=2))
        if c.target=="starry":
            for current in [*Path("/tmp").glob("eos-kw-*/run/pid"), *Path("/tmp").glob("eos-*-pilot-fault*/run/pid"), *Path("/tmp").glob("eos-fair-isolated-runtime*/run/pid")]:
                guest=current.parent.parent;cfg=json.loads((guest/"continue-run.json").read_text())
                pid=current.read_text().strip();proc=Path("/proc")/pid/"cmdline"
                if proc.exists() and c.studio_url.rstrip("/")==f"http://127.0.0.1:{cfg['port']}" and os.fsencode(guest/"run/qmp.sock") in proc.read_bytes():
                    with (guest/"owned-recoveries.jsonl").open("a") as log:log.write(json.dumps(dict(data,guest_pid=int(pid)))+"\n")
                    break
    return data
