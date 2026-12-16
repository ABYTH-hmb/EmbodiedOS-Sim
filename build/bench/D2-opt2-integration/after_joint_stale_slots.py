"""Run the native accounting-capacity diagnostic after verified joint stale recovery."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent
trial = work.parent / "D2-diag-accounting-opt12-cycles-r1"
state = work / "after-joint-stale-slots.json"

def mark(phase, **fields):
    stage=state.with_suffix(".tmp")
    stage.write_text(json.dumps(dict(phase=phase, trial=trial.name,
                                    updated=datetime.now().astimezone().isoformat(), **fields),indent=2)+"\n")
    stage.replace(state)

own=(work/"after-joint-stale-slots.lock").open("a")
fcntl.flock(own,fcntl.LOCK_EX | fcntl.LOCK_NB)
if trial.exists():
    raise SystemExit("Existing capacity trial requires review")
mark("queued_after_joint_stale_recovery")
with (work/"after-idle-joint-stale.lock").open("a") as prerequisite:
    fcntl.flock(prerequisite,fcntl.LOCK_EX)
    if json.loads((work/"after-idle-joint-stale.json").read_text())["phase"]!="verified":
        mark("waiting_for_prerequisite_review")
        raise SystemExit(1)
    with (work/"formal-live-series.lock").open("a") as series, (work/"formal-live.lock").open("a") as pair:
        fcntl.flock(series,fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(pair,fcntl.LOCK_EX | fcntl.LOCK_NB)
        mark("running_real_feedback_capacity")
        with (work/(trial.name+".log")).open("x") as log:
            run=subprocess.run([sys.executable,"-Bu",str(work/"run_camera_clock.py"),"1","--gate",
                                "--feedback","--combined","--cycles","--job-slot-control",
                                "--reuse=/tmp/eos-opt12-cycles-r1"],stdout=log,stderr=subprocess.STDOUT)
        result=trial/"thread-capacity/result.json"
        if run.returncode or not result.exists():
            mark("needs_review",runner_exit=run.returncode)
            raise SystemExit(1)
        proof=json.loads(result.read_text())
        release=json.loads((trial/"exp_a/scene-release.json").read_text())
        if not (release["scene_released"] and release["guest_released"]):
            raise SystemExit("Capacity guest release was not confirmed")
        mark(proof["verdict"],distinct_threads=len(proof["distinct_feedback_threads"]),
             begin_errors=proof["begin_errors"],evidence=str(result.relative_to(work.parent)))
