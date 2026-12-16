"""Resume an unsubmitted native route after its first RGB readiness timeout."""
from contextlib import ExitStack
from pathlib import Path
import fcntl
import json
import os
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
trial=w.parent/sys.argv[1]
guest=Path("/tmp")/("eos-"+trial.name[3:])
read=lambda p:json.loads(p.read_text())
assert trial.parent==w.parent and trial.name.startswith("D2-formal-s1-route-")
assert read(guest/"continue-run.json")["stage"]==trial.name
with ExitStack() as owners:
    for name in ("s1-route-series.lock","formal-live-series.lock","formal-live.lock"):
        file=owners.enter_context((w/name).open("a"))
        fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert not (trial/"formal-start.json").exists() and not (trial/"s1-api.json").exists()
    review=read(trial/"camera-startup-review.json")
    assert review["ability_submitted"] is False and all(row["status"]==200 for row in review["late_readback"])
    pid=read(trial/"exp_a/boot-evidence.json")["guest_pid"]
    assert int((guest/"run/pid").read_text())==pid
    assert os.fsencode(guest/"run/qmp.sock") in Path("/proc",str(pid),"cmdline").read_bytes()
    retry=trial/"sensor-series"/"preheat-recovery-02"
    retry.mkdir(parents=True)
    def run(name,*args):
        subprocess.run([sys.executable,"-Bu",str(w/name),*map(str,args)],check=True)
    run("capture_smoke.py",guest,retry)
    run("verify_sensor_receipts.py",guest,retry)
    sys.path.insert(0,"scripts/bench")
    from scheduler_receipts import read_receipts
    proof=read(retry/"verified-camera-artifacts.json")
    inv=read(retry/"capture-result.json")["capture"]["debug"]["invocation_id"]
    rows=[r for r in read_receipts(guest,"vision") if r["invocation"]==inv]
    assert len(rows)==2 and all(0<r["host_capture_ns"]<=r["host_serve_ns"]
        and 0<r["capture_earliest_ns"]<=r["capture_latest_ns"]<=r["guest_receive_ns"]
        and r["capture_latest_ns"]-r["capture_earliest_ns"]==r["guest_receive_ns"]-r["guest_request_ns"]
        and r["scene"]==proof["scene"]==review["scene"] and r["sha256"]==proof["published_sha256"][Path(r["artifact"]).name] for r in rows)
    with (retry/"clock-smoke.json").open("x") as f:json.dump(rows,f,indent=2)
    run("prepare_formal_live.py",guest,"--s1-route")
    run("formal_s1_route.py",guest)
    released=read(trial/"exp_a/scene-release.json")
    assert released["guest_released"] and released["scene_released"]
    physics=read(trial/"private-runtime.json")["pid"]
    for _ in range(80):
        stat=Path("/proc",str(physics),"stat")
        if not stat.exists() or stat.read_text().split(") ",1)[1][0]=="Z":break
        time.sleep(.25)
    else:raise RuntimeError("Owned simulator did not exit")
    run("run_s4_priority.py")
