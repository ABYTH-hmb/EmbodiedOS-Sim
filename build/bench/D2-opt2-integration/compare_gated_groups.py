"""Start the joint-mechanism diagnostic only after its independent control passes."""
from pathlib import Path
import json
import subprocess
import sys
import time

w = Path(__file__).resolve().parent
control = w.parent / "D2-opt2-frame-gate-r2"
number = int(sys.argv[1]) if len(sys.argv)>1 else 1
combined = w.parent / f"D2-opt12-frame-gate-r{number}"
pid = int((w / "frame-gate-r2-controller.pid").read_text())
if combined.exists():
    raise SystemExit("Joint trial already has a directory; inspect its existing controller")
while not (control / "frame-gate-workflow.json").exists():
    proc = Path("/proc", str(pid))
    if not proc.exists() or (proc / "stat").read_text().split(") ", 1)[1][0] == "Z":
        raise SystemExit("Control trial ended before it archived all required evidence")
    if b"run_camera_clock.py" not in (proc / "cmdline").read_bytes():
        raise SystemExit("Control process identity changed")
    time.sleep(5)

def verify(trial):
    artifact = trial / "mechanism-combination.json"
    if not artifact.exists():
        subprocess.run([sys.executable, "scripts/bench/verify_mechanism_trial.py",
                        str(trial), "--out", str(artifact)], check=True)
    return json.loads(artifact.read_text())

result = verify(control)
if not (result["passed"] and result["injected_stale_control"]):
    raise SystemExit("Independent mechanism evidence incomplete")
if not json.loads((control / "exp_a/scene-release.json").read_text())["guest_released"]:
    raise SystemExit("Previous guest still owns the scene")
print("Independent mechanism combination verified; beginning one normal joint trial",flush=True)
subprocess.run([sys.executable, "-Bu", str(w / "run_camera_clock.py"), str(number), "--gate", "--combined"], check=True)
verify(combined)
