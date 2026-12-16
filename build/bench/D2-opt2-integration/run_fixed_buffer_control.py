"""Compare an idle four-step workflow to the identical workflow with a retained BE buffer owner."""
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime

w=Path(__file__).resolve().parent
retry=sys.argv[1:]==["--attempt","2"]
batch=sys.argv[1:]==["--batch-planning"]
cpu=sys.argv[1:]==["--cpu-workers"]
browser=sys.argv[1:]==["--studio-browser"]
if sys.argv[1:] and not (retry or batch or cpu or browser): raise ValueError("Unknown diagnostic mode")
prefix="cpu-control" if cpu else "batch-control" if batch else "buffer-control"
if browser: prefix="browser-control"
run_prefix="buffer-control-retest" if retry else prefix
guest_option="--four-guest-cpu" if cpu else "--be-batch-planning" if batch else "--held-be-buffer"
mechanism_key="cpu_pressure_verified" if cpu else "batch_planning_verified" if batch else "buffer_pressure_verified"
if browser:
    guest_option="--studio-browser"
    mechanism_key="browser_pressure_verified"
def read(p): return json.loads(p.read_text())
def state(phase,**fields):
    p=w/(run_prefix+"-state.json")
    t=p.with_suffix(".tmp")
    t.write_text(json.dumps(dict(phase=phase,observed=datetime.now().astimezone().isoformat(),**fields),indent=2)+"\n")
    t.replace(p)

with (w/(prefix+".lock")).open("a") as local:
    fcntl.flock(local,fcntl.LOCK_EX|fcntl.LOCK_NB)
    spec=read(w/(run_prefix+"-order.json"))
    if browser:
        prior=w.parent/"D2-diag-fixed-cpu-opt2-feedback-r1"
        assert read(prior/"cpu-interval-audit.json")["verified"] and read(prior/"fixed-result.json")["passed"]
        assert read(prior/"exp_a/scene-release.json")["guest_released"]
    if cpu:
        prior=w.parent/"D2-diag-fixed-batch-opt2-feedback-r1"
        assert read(prior/"batch-interval-audit.json")["verified"] and read(prior/"fixed-result.json")["passed"]
        assert read(prior/"exp_a/scene-release.json")["guest_released"]
    if batch:
        prior=w.parent/"D2-diag-fixed-buffer-opt2-feedback-r1-a2"
        assert read(prior/"buffer-interval-audit.json")["verified"] and read(prior/"fixed-result.json")["passed"]
        assert read(prior/"exp_a/scene-release.json")["guest_released"]
    if retry:
        prior=w.parent/spec["retry_of"]
        assert (prior/"fixed-result.json").is_file() and not read(prior/"fixed-result.json")["passed"]
        assert read(prior/"exp_a/scene-release.json")["guest_released"]
    baseline=w.parent/spec["baseline"]
    state("waiting_for_measured_idle_comparison",**spec)
    while not (baseline/"fixed-result.json").exists() or not (baseline/"exp_a/scene-release.json").exists():time.sleep(5)
    idle=read(baseline/"fixed-result.json")
    if not idle["passed"] or not read(baseline/"exp_a/scene-release.json")["guest_released"]:
        state("idle_comparison_needs_review",**spec)
        raise SystemExit(1)
    state("waiting_for_scene",**spec)
    with (w/"formal-live-series.lock").open("a") as outer,(w/"formal-live.lock").open("a") as inner:
        fcntl.flock(outer,fcntl.LOCK_EX)
        fcntl.flock(inner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        trial=w.parent/spec["directory"]
        matched=read(w/"matched-storage-state.json")
        pair=read(w.parent/matched["trial"]/"paired-geometry-storage.json")
        assert matched["phase"]=="verified" and pair["matched"]
        donor=Path("/tmp")/("eos-"+pair["independent"][3:])
        if not trial.exists():
            with (w/(trial.name+".log")).open("x") as out:
                cmd=[sys.executable,"-Bu",str(w/"run_camera_clock.py"),"1",guest_option,"--gate","--feedback",
                     "--reuse="+str(donor)]
                if retry:cmd.append("--attempt=2")
                proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
                state("running",pid=proc.pid,**spec)
                rc=proc.wait()
        else:
            rc=None
        terminal=trial/"fixed-result.json"
        if not terminal.exists():
            state("needs_review",reason="No foreground terminal",return_code=rc,**spec)
            raise SystemExit(1)
        tested=read(terminal)
        start=read(trial/"formal-start.json")
        original=read(baseline/"formal-start.json")
        boot=read(trial/"fixed-virtualization.json");before=read(baseline/"fixed-virtualization.json")
        def disk(tag):
            p=Path("/tmp")/("eos-"+tag[3:])
            return (p/"seed.img").resolve(strict=True),(p/"seed.img").stat().st_ino
        same=all(start[k]==original[k] for k in ("kernel","resources","seed","layout","scene_key","gate","delay_ms",
                   "mechanisms","start_mode","ablation")) and disk(trial.name)==disk(baseline.name) and all(
                      boot["seed_drive"].get(k)==before["seed_drive"].get(k) for k in ("format","snapshot"))
        ok=bool(rc in (0,None) and same and tested["passed"] and tested.get(mechanism_key,False))
        comparison=dict(verified=ok,formal=False,full_S4=False,group=spec["group"],baseline=baseline.name,run=trial.name,
                        matched=same,idle_elapsed_s=idle.get("elapsed_s"),pressure_elapsed_s=tested.get("elapsed_s"),
                        idle_xy_mm=idle.get("final_xy_mm"),pressure_xy_mm=tested.get("final_xy_mm"),
                        foreground_samples=tested.get("foreground_pressure_samples"),held_bytes=tested.get("held_bytes"),
                        timed_rejections=tested.get("timed_rejections"))
        if browser:
            comparison["browser_counts"]=tested.get("browser_counts")
        if batch or cpu or browser:
            for field in ("foreground_samples","held_bytes","timed_rejections"):
                comparison.pop(field)
        if cpu:
            comparison.update(cpu_threads=tested.get("cpu_threads"),cpu_seconds_inside_skills=tested.get("cpu_seconds_inside_skills"))
        if batch:
            comparison.update(background_jobs=tested.get("background_jobs"),background_paths=tested.get("background_paths"),
                              observed_precedence=tested.get("front_observed_precedence"))
        path=trial/"pressure-comparison.json"
        if not path.exists():
            with path.open("x") as f:json.dump(comparison,f,indent=2)
        state("verified" if ok else "needs_review",return_code=rc,**spec)
        if not ok:raise SystemExit(1)
