"""Release the owned private simulation guest and its physics process after measurement."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def acknowledge_retired_measurement(guest, trial):
    """Carry a nested failed S3 recovery into the existing guest release audit."""
    matched = trial.name.startswith("D2-formal-design-chain-s4-")
    pilot=trial.name.startswith("D2-formal-pilotdrop-v1-")
    if not matched and not pilot and not trial.name.startswith(("D2-qual-expiry-", "D2-qual-carry-", "D2-qual-pilotdrop-")):
        return
    boxes=sorted(trial.glob("box-??"))
    if not boxes:
        return
    box=boxes[-1]
    rd=box/"transport/round-01"
    source=rd/"scene-recovery.json"
    if not source.is_file():
        return
    def load(path):
        return json.loads(path.read_text())
    row=load(source)
    if row.get("activation_succeeded") is not False or not row.get("retired_scene"):
        return
    start=load(trial/"formal-start.json")
    identity=load(box/"identity-before.json")
    platform=identity["platform"]
    ready=load(trial/"exp_a/fault-ready.json")
    active=load(rd/"result.json")["s3_live_ai"]
    # A failed formal chain has the same nested retirement as qualification.
    # design-box is durable before shutdown; the chain summary is written afterwards.
    if pilot:
        result=load(box/"design-box.json")
        assert result["protocol"]=="matched-pilot-drop-v1" and result["directory"]==trial.name
        assert result["formal"] and start["formal"] and result["submitted"] and not result["passed"]
        assert start["experiment"]=="F2" and start["load"]==result["load"]=="idle"
        assert result["workflow"]==row["workflow"] and result["model_status"]=="paused_stuck"
        assert box.name=="box-01" and row["request_id"]==ready["request_id"]
    if matched:
        result = load(box / "design-box.json")
        assert result["protocol"] == "matched-s4-carry-v1" and result["directory"] == trial.name
        assert result["formal"] and start["formal"] and result["submitted"] and result["passed"] is False
        assert result["scenario"] == start["scenario"] == "S3" and result["load"] == start["load"] == "S4"
        assert result["workflow"] == row["workflow"] and result["model_status"] == "paused_stuck"
        assert box.name == "box-%02d" % result["box"] and result["box"] in (1, 2)
        assert row["request_id"] and row["request_id"] == ready["request_id"]
    assert guest.name=="eos-"+trial.name[3:] and load(guest/"continue-run.json")["stage"]==trial.name
    assert row["layout"]==start["layout"]=="layout_smoke"
    assert active["status"]=="paused_stuck" and row["prior_status"]=="paused" and row["original_approval_preserved"]
    assert active["workflow_id"]==row["workflow"]==load(rd/"s3-approved.json")["workflow"]
    assert ready["scene_id"]==start["scene"]==platform["scene_id"]==row["retired_scene"]
    assert ready["project_id"]==row["original_project"]==platform["project"]
    pid=int((guest/"run/pid").read_text())
    physics=load(trial/"private-runtime.json")
    assert pid==ready["pid"]==platform["platform_id"]==start["guest_pid"] and physics["pid"]==identity["physics_pid"]
    for proc,ticks in ((pid,"qemu_start"),(physics["pid"],"physics_start")):
        assert Path("/proc",str(proc),"stat").read_text().rsplit(")",1)[1].split()[19]==identity[ticks]
    from urllib.request import build_opener, ProxyHandler
    assert physics["port"]==load(guest/"continue-run.json")["physics_port"]!=8036
    with build_opener(ProxyHandler({})).open("http://127.0.0.1:"+str(physics["port"])+"/api/v1/runtime",timeout=10) as resp:
        runtime=json.load(resp)
    assert not runtime.get("active_instance_id") and runtime["state"] in ("ready","idle")
    receipt={k:row[k] for k in ("original_project","workflow","prior_status","retired_scene","layout","activation_succeeded")}
    receipt.update(guest_pid=pid,source=str(source.relative_to(trial)))
    path=guest/"owned-recoveries.jsonl"
    if path.exists():
        assert any(all(prev.get(k)==receipt[k] for k in ("guest_pid","original_project","retired_scene"))
                   for prev in map(json.loads,path.read_text().splitlines()))
    else:
        with path.open("x") as stream:
            stream.write(json.dumps(receipt)+"\n")


def release_native_trial(work, guest, trial):
    def read(path):
        return json.loads(path.read_text())
    acknowledge_retired_measurement(guest,trial)
    release=subprocess.run([sys.executable,str(work.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"])
    if release.returncode and not (trial/"exp_a/scene-release.json").exists():
        subprocess.run([sys.executable,str(work/"recover_fixed_guest.py"),str(guest)],check=True)
    assert read(trial/"exp_a/scene-release.json")["guest_released"]
    pid=read(trial/"private-runtime.json")["pid"]
    proc=Path("/proc")/str(pid)
    if proc.exists() and (proc/"stat").read_text().split(") ",1)[1][0]!="Z":
        assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
        assert b"plugin-mujoco" in (proc/"cmdline").read_bytes()
        os.kill(pid,signal.SIGTERM)
