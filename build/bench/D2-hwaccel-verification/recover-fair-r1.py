"""Recover the owned post-S3 scene after its volatile guest was lost; verify both endpoints and workflow."""
from pathlib import Path
import json, re, time, datetime
from urllib.request import urlopen, Request
g=Path("/tmp/eos-kw-fair-3-r1");d=Path("build/bench/D2-fair-KVM-waypoint3-r1/exp_a");b=json.loads((d/"boot-evidence.json").read_text())
w=json.loads((d/"workflow-terminal.json").read_text());assert w["workflow"]["status"]=="completed" and b["guest_pid"]==w["pid"]
assert not (Path("/proc")/str(w["pid"])).exists() and not (g/"run/pid").exists()
records=[];raw=(g/"run/serial.log").read_bytes().splitlines();mixed=0
for i,line in enumerate(raw):
    if not line.startswith(b'{"version":'):continue
    try:r=json.loads(line)
    except ValueError:
        before,tag,log=line.partition(b'{"time":')
        assert tag and json.loads(tag+log)["msg"].startswith("HTTP")
        r=json.loads(before+raw[i+1]);mixed+=1
    records.append(r)
assert len({(r["pid"],r["begin_ns"]) for r in records})==len(records)
assert any(l.startswith(b["diagnostic_sha256"].encode()+b" ") for l in raw) and b"MARKER_PRESENT" in raw
(d/"ik-terminal.json").write_text(json.dumps(dict(guest_pid=w["pid"],records=records,module_matches=True,marker_present=True,source=str(g/"run/serial.log"),interleaved_log_records=mixed),indent=2))
url="http://127.0.0.1:8036/api/v1"
def get(p):return json.load(urlopen(url+p,timeout=20))
sid=w["scene_id"];own=get("/scene-instances/"+sid);assert get("/runtime")["active_instance_id"]==own["instance_id"]==sid and own["layout"]=="layout_smoke" and re.fullmatch(r"preheat-\d+",own["request_id"])
snapshot=get("/scene-instances/"+sid+"/snapshot");robot=snapshot["robots"][0]
assert robot["in_hold"] and json.loads((d/"audit.json").read_text())["released"]
req=Request(url+"/scene-instances/"+sid+"/stop",data=b"{}",headers={"Content-Type":"application/json"},method="POST")
with urlopen(req,timeout=60) as res:assert res.status in (200,202,204)
for _ in range(50):
    info=get("/runtime")
    if not info.get("active_instance_id") and info["state"] in {"idle","ready"}:break
    assert info["active_instance_id"]==sid;time.sleep(1)
else:raise RuntimeError("private scene did not stop")
(d/"scene-release.json").write_text(json.dumps(dict(scene_released=True,guest_released=True,volatile_disk_discarded=True,reason="outer WSL session ended after trace parsing failure",scene_id=sid,ended=datetime.datetime.now().astimezone().isoformat()),indent=2))
print("Recovered exact solver records",len(records),"and released completed scene",sid)
