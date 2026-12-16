"""Run the real single-box workflow with original-frame rejection and fresh geometry recovery."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
bench=w.parent
n=int(sys.argv[1])
attempt=int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2].isdigit() else 1
fixed="--fixed-kernel" in sys.argv[2:]
joint="--combined" in sys.argv[2:]
storage_control="--storage-control" in sys.argv[2:]
assert not storage_control or (fixed and not joint)
assert not joint or fixed
group="Opt1+Opt2" if joint else "Opt2"
cohort="opt12-cycles" if joint else "opt2-feedback"
prefix="D2-diag-reobserve-fixed-" if fixed else "D2-diag-reobserve-"
trial=bench/(prefix+f"{cohort}-r{n}"+(f"-a{attempt}" if attempt>1 else ""))
state=w/("joint-geometry-state.json" if joint else ("fixed-geometry-state.json" if fixed else "grasp-reobservation-state.json"))
if storage_control: state=w/"matched-storage-state.json"
def read(p):return json.loads(p.read_text())
def mark(phase,**detail):
    temp=state.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(phase=phase,updated=datetime.now().astimezone().isoformat(),trial=trial.name,group=group,
                                   diagnostic_round=n,attempt=attempt,formal=False,box_in_chain=1,**detail),indent=2))
    temp.replace(state)
lock_path=state.with_suffix(".lock") if fixed else w/"grasp-reobservation.lock"
with lock_path.open("a") as owner:
    fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert not trial.exists()
    if fixed:
        prerequisite=w/("fixed-geometry-state.json" if joint else "grasp-reobservation-state.json")
        if storage_control: prerequisite=w/"joint-geometry-state.json"
        mark("waiting_for_verified_predecessor",predecessor=prerequisite.name)
        while not prerequisite.is_file() or read(prerequisite)["phase"]!="verified":
            time.sleep(5)
    mark("waiting_for_scene")
    try:
        with (w/"formal-live-series.lock").open("a") as series,(w/"formal-live.lock").open("a") as lock:
            fcntl.flock(series,fcntl.LOCK_EX)
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            assert read(w/"dispatch-validation-state.json")["phase"]=="verified"
            control=bench/"D2-diag-dispatch-opt2-feedback-r1"
            assert read(control/"dispatch-result.json")["passed"] and read(control/"exp_a/scene-release.json")["guest_released"]
            donor="/tmp/eos-opt12-cycles-r1" if joint else "/tmp/eos-opt2-feedback-r1"
            flags=(["--reclaim-kernel"] if fixed else [])+(["--combined","--cycles"] if joint else [])
            with (w/(trial.name+".log")).open("x") as log:
                proc=subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(n),f"--attempt={attempt}",
                                       "--grasp-reobserve","--feedback","--gate","--reuse="+donor,*flags],
                                      stdout=log,stderr=subprocess.STDOUT)
                mark("running_transport",pid=proc.pid)
                rc=proc.wait()
            if rc: raise RuntimeError(f"Private runner exited {rc}")
            result=read(trial/"grasp-reobservation-verification.json")
            release=read(trial/"exp_a/scene-release.json")
            original,actual=[read(d/"exp_a/boot-evidence.json") for d in (control,trial)]
            assert all(original[k]==actual[k] for k in ("guest_cpu","guest_mib","qemu_accel","solver_wall_budget_s"))
            expected=read(w/"accounting-reclaim-kernel-r1/kernel.json")["sha256"] if fixed else original["kernel_sha256"]
            assert actual["kernel_sha256"]==expected and result["group"]==group
            if joint:
                left=bench/read(w/"fixed-geometry-state.json")["trial"]
                match=read(left/"exp_a/boot-evidence.json")
                assert all(match[k]==actual[k] for k in ("guest_cpu","guest_mib","qemu_accel","solver_wall_budget_s","kernel_sha256"))
                assert set(actual["mechanisms"])-set(match["mechanisms"])=={"ability-scheduler","periodic-control-accounting"}
                assert set(match["mechanisms"])<=set(actual["mechanisms"])
                sa,sb=[read(d/"formal-start.json") for d in (left,trial)]
                assert all(sa[k]==sb[k] for k in ("seed","model","load","layout","scene_key","resources")) and sa["scene"]!=sb["scene"]
                with (trial/"paired-geometry-builds.json").open("x") as f:
                    json.dump(dict(matched=True,independent=left.name,joint=trial.name,kernel=expected,seed=sb["seed"],
                                   mechanisms=actual["mechanisms"],resource=sb["resources"]),f,indent=2)
            q=read(trial/"qemu-identity.json")
            assert q["kvm_device_open"] and q["kvm_vm_open"] and q["vcpu_handles"]==["0"]
            assert release["scene_released"] and release["guest_released"] and result["verified"]
            if storage_control:
                other=bench/read(w/"joint-geometry-state.json")["trial"]
                boot_b=read(other/"exp_a/boot-evidence.json")
                assert all(actual[k]==boot_b[k] for k in ("seed_storage","guest_cpu","guest_mib","qemu_accel","solver_wall_budget_s","kernel_sha256"))
                assert set(boot_b["mechanisms"])-set(actual["mechanisms"])=={"ability-scheduler","periodic-control-accounting"}
                assert set(actual["mechanisms"])<=set(boot_b["mechanisms"])
                a,b=[read(x/"formal-start.json") for x in (trial,other)]
                assert all(a[k]==b[k] for k in ("seed","model","load","layout","scene_key","resources"))
                for td in (trial,other):
                    disk=read(td/"seed-storage.json")
                    live=read(td/"qemu-identity.json")
                    assert disk["raw_equivalent"] and disk["format"]==live["seed_drive"]["format"]=="qcow2"
                    assert live["seed_drive"]["snapshot"]=="on" and len(disk["chain"])==2
                    assert read(td/"grasp-reobservation-verification.json")["verified"]
                with (trial/"paired-geometry-storage.json").open("x") as f:
                    json.dump(dict(matched=True,independent=trial.name,joint=other.name,kernel=expected,seed=a["seed"],
                                   disk_format="qcow2",backing_format="raw",resources=a["resources"]),f,indent=2)
            mark("verified",workflow=result["workflow"],elapsed_s=result["elapsed_s"],final_xy_mm=result["final_xy_mm"])
    except Exception as error:
        mark("needs_review",reason=f"{type(error).__name__}: {error}"[:240])
        raise
