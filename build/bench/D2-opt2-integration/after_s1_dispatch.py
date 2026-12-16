"""Queue the paired clearance diagnostic after the first route pair and inspect its raw result."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

w=Path(__file__).resolve().parent
state=w/"dispatch-validation-state.json"
trial=w.parent/"D2-diag-dispatch-opt2-feedback-r1"
def read(p): return json.loads(p.read_text())
def record(phase,**details):
    tmp=state.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(phase=phase,updated=datetime.now().astimezone().isoformat(),trial=trial.name,**details),indent=2))
    tmp.replace(state)

with (w/"dispatch-validation.lock").open("a") as own:
    fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
    record("waiting_for_s1_pair",group="Opt2")
    try:
        while read(w/"s1-route-series.json")["phase"] not in ("selected_pairs_verified","needs_review"):
            time.sleep(3)
        with (w/"formal-live-series.lock").open("a") as series,(w/"formal-live.lock").open("a") as shared:
            fcntl.flock(series,fcntl.LOCK_EX)
            fcntl.flock(shared,fcntl.LOCK_EX|fcntl.LOCK_NB)
            assert read(w/"reclaim-validation-state.json")["phase"]=="verified", "Prior mechanism regression requires review"
            if trial.exists(): raise FileExistsError(trial.name)
            with (w/(trial.name+".log")).open("x") as log:
                proc=subprocess.Popen([sys.executable,"-Bu",str(w/"run_camera_clock.py"),"1","--gate","--feedback",
                                       "--grasp-dispatch-control","--reuse=/tmp/eos-opt2-feedback-r1"],stdout=log,stderr=subprocess.STDOUT)
                record("running_dispatch",group="Opt2",pid=proc.pid,diagnostic_round=1,attempt=1,box_in_chain=None)
                code=proc.wait()
            if code: raise RuntimeError(f"Dispatch runner exit {code}")
            result=read(trial/"dispatch-result.json")
            release=read(trial/"exp_a/scene-release.json")
            assert result["passed"] and release["scene_released"] and release["guest_released"]
            record("verified",group="Opt2",navigation=result["navigation_execution"],cases=result["cases"])
    except Exception as error:
        record("needs_review",group="Opt2",reason=f"{type(error).__name__}: {error}"[:250])
        raise
