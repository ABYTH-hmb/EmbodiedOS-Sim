"""Serially verify the reclamation kernel on the same slot workload and a full native single-box workflow."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

w=Path(__file__).resolve().parent
base=w.parent
old=base/"D2-diag-accounting-opt12-cycles-r1"
new=base/"D2-diag-accounting-opt12-cycles-r2"
transport=base/"D2-diag-reclaim-opt12-cycles-r1"
build=w/"accounting-reclaim-kernel-r1"
state=w/"reclaim-validation-state.json"
def read(f):return json.loads(f.read_text())
def mark(phase,**details):
    tmp=state.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(phase=phase,updated=datetime.now().astimezone().isoformat(),**details),indent=2))
    tmp.replace(state)
def run(trial,n,extra):
    if trial.exists():
        raise RuntimeError("Existing output requires review: "+trial.name)
    with (w/(trial.name+".log")).open("x") as log:
        child=subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),str(n),"--gate","--feedback",
                               "--combined","--cycles","--reclaim-kernel","--reuse=/tmp/eos-opt12-cycles-r1",*extra],
                               stdout=log,stderr=subprocess.STDOUT)
        mark("running_"+("capacity" if extra else "transport"),trial=trial.name,pid=child.pid)
        rc=child.wait()
        if rc:raise RuntimeError(f"{trial.name}: runner exit {rc}")
def release(trial):
    receipt=read(trial/"exp_a/scene-release.json")
    return receipt["guest_released"] and receipt["scene_released"]
def validate_capacity():
    a,b=[read(t/"thread-capacity/result.json") for t in (old,new)]
    left,right=[read(t/"exp_a/boot-evidence.json") for t in (old,new)]
    equal_keys=("seed_inode","mechanisms","solver_wall_budget_s","guest_cpu","guest_mib","qemu_accel","userland_staging_sha256")
    matched=all(left[k]==right[k] for k in equal_keys)
    safe=read(new/"qemu-identity.json")
    kernels=read(build/"kernel.json")
    # Every trial has its own guest/scene and invocation identifiers.
    proof=dict(original=old.name,retest=new.name,old_sha=left["kernel_sha256"],new_sha=right["kernel_sha256"],
               matched_boot=matched,old_distinct=len(a["distinct_feedback_threads"]),new_distinct=len(b["distinct_feedback_threads"]),
               old_admitted=a["distinct_admitted"],new_admitted=b["distinct_admitted"],old_begin_errors=a["begin_errors"],
               new_begin_errors=b["begin_errors"],old_jobs=a["jobs_completed_delta"],new_jobs=b["jobs_completed_delta"],
               matched_ends=b["matched_period_ends"],sample_count=b["samples"],base_motion_mm=b["max_base_mm"],
               host_motion=b["host_commands"],old_scene=a["scene"],new_scene=b["scene"])
    verified=(matched and left["kernel_sha256"]==kernels["control_sha256"] and right["kernel_sha256"]==kernels["sha256"]
              and safe["kvm_device_open"] and safe["kvm_vm_open"] and safe["vcpu_handles"]==["0"]
              and a["verdict"]=="capacity_exhaustion_observed" and b["verdict"]=="all_distinct_threads_accounted"
              and not b["begin_errors"] and a["distinct_admitted"]==64 and proof["new_admitted"]>=65
              and proof["new_distinct"]>=65 and proof["old_scene"]!=proof["new_scene"] and b["all_begun_jobs_ended"]
              and b["jobs_completed_delta"]==b["matched_period_ends"] and b["max_base_mm"]<=1 and not b["host_commands"]
              and release(old) and release(new))
    proof["verified"]=verified
    with (new/"reclaim-comparison.json").open("x") as f:json.dump(proof,f,indent=2)
    if not verified:raise RuntimeError("Matched real-thread comparison did not pass")
    return proof
own=(w/"reclaim-validation.lock").open("a")
fcntl.flock(own,fcntl.LOCK_EX | fcntl.LOCK_NB)
try:
    mark("waiting_for_build",build=build.name,control=old.name)
    with (w/"formal-live-series.lock").open("a") as series,(w/"formal-live.lock").open("a") as shared:
        fcntl.flock(series,fcntl.LOCK_EX)
        fcntl.flock(shared,fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not read(build/"host-restored.json")["swap_removed"] or not (build/"kernel.json").is_file():
            raise RuntimeError("No finished kernel and host restoration")
        run(new,2,["--job-slot-control"])
        proof=validate_capacity()
        mark("capacity_verified",receipt=str(new/"reclaim-comparison.json"))
        run(transport,1,[])
        path=transport/"mechanism-combination.json"
        subprocess.run([sys.executable,"scripts/bench/verify_mechanism_trial.py",str(transport),"--out",str(path)],check=True)
        v=read(path)
        if not (v["passed"] and v["physical"] and v["group"]=="Opt1+Opt2" and v["scheduler_condition"]
                and read(transport/"exp_a/boot-evidence.json")["kernel_sha256"]==proof["new_sha"] and release(transport)):
            raise RuntimeError("Patched-kernel transport did not verify")
        mark("verified",capacity=new.name,transport=transport.name,workflow=v["workflow"],elapsed_s=v["elapsed_s"],
             final_xy_mm=v["final_xy_mm"])
except Exception as error:
    mark("needs_review",error_type=type(error).__name__,reason=str(error)[:250],
         capacity_directory=new.name,transport_directory=transport.name)
    raise
