"""Retire one terminal, isolated fixed-workflow VM after its gateway cannot release the scene."""
from datetime import datetime
import json
import os
from pathlib import Path
import signal
import socket
import sys
import time
from urllib.request import ProxyHandler, Request, build_opener

read=lambda path: json.loads(path.read_text())
now=lambda: datetime.now().astimezone().isoformat()
guest=Path(sys.argv[1]).resolve()
work=Path(__file__).resolve().parent
cfg=read(guest/"continue-run.json")
trial=work.parent/cfg["stage"]
assert cfg["stage"]=="D2-"+guest.name[4:] and trial.name.startswith(("D2-formal-s2-fixed-","D2-qual-s4-fixed-","D2-formal-s4-fixed-","D2-diag-fixed-buffer-","D2-diag-fixed-batch-","D2-diag-fixed-cpu-","D2-diag-fixed-browser-"))
result=read(trial/"fixed-result.json")
assert "archived_at" in result
start=read(trial/"formal-start.json")
owner=read(trial/"private-runtime.json")
boot=read(trial/"exp_a/boot-evidence.json")
ready=read(trial/"exp_a/fault-ready.json")
pid=int((guest/"run/pid").read_text())
assert pid==boot["guest_pid"]==ready["pid"]==start["guest_pid"]
qemu=Path("/proc")/str(pid)
args=qemu.joinpath("cmdline").read_bytes().split(b"\0")
qmp=guest/"run/qmp.sock"
assert (guest/"run/session").read_text().split()[0]=="test" and any(os.fsencode(qmp) in v for v in args)
assert any(b"snapshot=on" in v and os.fsencode(guest/"seed.img") in v for v in args)
physics=Path("/proc")/str(owner["pid"])
assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (physics/"environ").read_bytes().split(b"\0")
assert b"plugin-mujoco" in (physics/"cmdline").read_bytes()
assert owner["port"]==cfg["physics_port"]!=8036
scene=start["scene"]
assert ready["scene_id"]==scene
net=build_opener(ProxyHandler({}))
def request(path,method="GET"):
    url="http://127.0.0.1:"+str(owner["port"])+"/api/v1/"+path
    with net.open(Request(url,method=method),timeout=15) as reply:
        return json.load(reply)
live=request("runtime")
if live.get("active_instance_id")==scene:
    route="scene-instances/"+scene
    info=request(route)
    assert info["instance_id"]==scene and info["layout"]==start["layout"] and info["seed"]==start["seed"]
    receipt=dict(original_scene=scene,retired_scene=scene,project=ready["project_id"],guest_pid=pid,private_physics_pid=owner["pid"],
                 generation=info["generation"],physical_evidence_archived=True,terminal_verified_at=now(),
                 release_method="direct owner-verified private simulator; disposable guest via QMP after gateway failure",
                 guest_buffer_release_acknowledged=read(trial/"background-buffer/end.json").get("released") if (trial/"background-buffer/end.json").exists() else None)
    (trial/"exp_a/final-scene-intent.json").write_text(json.dumps(receipt,indent=2))
    returned=request(route+"/stop","POST")
    assert returned["instance_id"]==scene
else:
    receipt=read(trial/"exp_a/final-scene-intent.json")
    assert live.get("active_instance_id") is None and receipt["private_physics_pid"]==owner["pid"]
    assert receipt["original_scene"]==scene and receipt["guest_pid"]==pid
idle=request("runtime")
assert not idle.get("active_instance_id") and idle["state"] in ("idle","ready")
with socket.socket(socket.AF_UNIX) as c:
    c.settimeout(6)
    c.connect(str(qmp))
    with c.makefile("rwb") as f:
        assert "QMP" in json.loads(f.readline())
        for command in ("qmp_capabilities","quit"):
            f.write((json.dumps({"execute":command,"id":command})+"\n").encode());f.flush()
            while True:
                line=f.readline()
                if not line and command=="quit":break
                reply=json.loads(line)
                if reply.get("id")==command:assert "return" in reply;break
for _ in range(100):
    if not qemu.exists() or (qemu/"stat").read_text().split(") ",1)[1].startswith("Z"):break
    time.sleep(.1)
else:
    assert qemu.joinpath("cmdline").read_bytes().split(b"\0")==args
    assert not request("runtime").get("active_instance_id")
    os.kill(pid,signal.SIGTERM)
    for _ in range(60):
        if not qemu.exists() or (qemu/"stat").read_text().split(") ",1)[1].startswith("Z"):break
        time.sleep(.1)
    else:raise RuntimeError("Owned guest remained present after QMP and SIGTERM")
assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (physics/"environ").read_bytes().split(b"\0")
os.kill(owner["pid"],signal.SIGTERM)
receipt.update(scene_released=True,guest_released=True,ended=now(),idle_state=idle["state"])
(trial/"exp_a/scene-release.json").write_text(json.dumps(receipt,indent=2))
print("Verified private guest retired",pid)
