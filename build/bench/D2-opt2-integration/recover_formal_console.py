"""Retry a confirmed telemetry startup failure only while no business attempt occurred."""
import datetime
from pathlib import Path
import json
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
tag="D2-formal-live-idle-opt2-feedback-r1-a2"
trial=w.parent/tag
pid=int((w/(tag+".pid")).read_text())
proc=Path("/proc",str(pid))
while proc.is_dir() and b"run_camera_clock.py" in (proc/"cmdline").read_bytes():
    if (trial/"transport/round-01/runner.log").exists():raise SystemExit(0)
    time.sleep(4)
if (trial/"transport-runner.log").exists() or (trial/"transport").exists():raise SystemExit(0)
log=(w/(tag+".log")).read_text()
if "No complete checksummed scheduler telemetry" not in log:
    raise SystemExit("A different pre-submission error needs inspection")
guest=Path("/tmp/eos-formal-live-idle-opt2-feedback-r1-a2")
qpid=guest/"run/pid"
if qpid.exists():
    qp=Path("/proc",qpid.read_text().strip(),"cmdline")
    if qp.is_file() and b"qemu-system" in qp.read_bytes():
        raise SystemExit("Previous guest still available for non-restarting recovery")
evidence=trial/"pre-submit-failure.json"
with evidence.open("x") as f:
    json.dump(dict(error="Telemetry baseline read failed before live model submission",controller=str(w/(tag+".log")),
                   physical_attempts=0,deepseek_submitted=False,recorded=datetime.datetime.now().astimezone().isoformat()),f,indent=2)
subprocess.run([sys.executable,"-Bu",str(w/"formal_live_pair.py"),"1"],check=True)
