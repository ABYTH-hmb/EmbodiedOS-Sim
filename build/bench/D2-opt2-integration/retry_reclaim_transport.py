"""Retest a terminal DeepSeek connection failure with a new private joint guest."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

w = Path(__file__).resolve().parent
base = w.parent
state = w / "reclaim-validation-state.json"
previous = base / "D2-diag-reclaim-opt12-cycles-r1"
trial = base / (previous.name + "-a2")

def read(path):
    return json.loads(path.read_text())

def record(phase, **data):
    tmp = state.with_suffix(".retry.tmp")
    tmp.write_text(json.dumps(dict(phase=phase, updated=datetime.now().astimezone().isoformat(),
                                   previous=previous.name, trial=trial.name, **data), indent=2))
    tmp.replace(state)

def main():
    capacity = read(base / "D2-diag-accounting-opt12-cycles-r2/reclaim-comparison.json")
    raw = read(previous / "transport/round-01/result.json")["s3_live_ai"]
    release = read(previous / "exp_a/scene-release.json")
    assert capacity["verified"] and raw["status"] == "failed" and release["scene_released"] and release["guest_released"]
    assert "unexpected EOF" in raw["tasks"][0]["reason"] and raw["tasks"][0]["subtasks"][-1]["execution_id"] is None
    if trial.exists() or (Path("/tmp") / ("eos-" + trial.name[3:])).exists():
        raise FileExistsError(trial.name)
    with (w / (trial.name + ".log")).open("x") as log:
        proc = subprocess.Popen([sys.executable, "-Bu", str(w / "run_camera_clock.py"), "1", "--combined", "--cycles",
                                 "--gate", "--feedback", "--reclaim-kernel", "--attempt=2", "--reuse=/tmp/eos-opt12-cycles-r1"],
                                stdout=log, stderr=subprocess.STDOUT)
        record("running_transport", attempt=2, pid=proc.pid)
        code = proc.wait()
    if code:
        raise RuntimeError(f"Native runner exited {code}")
    matched = ("seed_inode", "guest_cpu", "guest_mib", "mechanisms", "qemu_accel", "kernel_sha256",
               "solver_wall_budget_s", "userland_staging_sha256")
    original_boot, new_boot = [read(d / "exp_a/boot-evidence.json") for d in (previous, trial)]
    assert all(original_boot[k] == new_boot[k] for k in matched) and new_boot["kernel_sha256"] == capacity["new_sha"]
    first, second = [read(d / "formal-start.json") for d in (previous,trial)]
    assert all(first[k] == second[k] for k in ("seed","layout","scene_key","start_mode","load","gate","model","resources"))
    assert first["scene"] != second["scene"]
    out = trial / "mechanism-combination.json"
    subprocess.run([sys.executable, "scripts/bench/verify_mechanism_trial.py", str(trial), "--out", str(out)], check=True)
    result = read(out)
    release = read(trial / "exp_a/scene-release.json")
    qemu = read(trial / "qemu-identity.json")
    assert release["scene_released"] and release["guest_released"] and result["passed"] and result["physical"]
    assert qemu["kvm_device_open"] and qemu["kvm_vm_open"] and qemu["vcpu_handles"] == ["0"]
    record("verified", attempt=2, capacity="D2-diag-accounting-opt12-cycles-r2", workflow=result["workflow"],
           elapsed_s=result["elapsed_s"], final_xy_mm=result["final_xy_mm"])

with (w / "reclaim-validation.lock").open("a") as owner, (w / "formal-live-series.lock").open("a") as series, (w / "formal-live.lock").open("a") as shared:
    for lock in (owner, series, shared):
        fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        main()
    except Exception as error:
        record("needs_review", attempt=2, reason=f"{type(error).__name__}: {error}"[:250])
        raise
