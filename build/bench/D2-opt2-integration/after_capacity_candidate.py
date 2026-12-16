"""Start the independent candidate admission test after the current shared-scene queue."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

work=Path(__file__).resolve().parent
trial=work.parent/"D2-diag-candidate-opt2-feedback-r1"
state=work/"after-capacity-candidate.json"

def mark(phase,**extra):
    temp=state.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(phase=phase,trial=trial.name,updated=datetime.now().astimezone().isoformat(),
                                    **extra),indent=2)+"\n")
    temp.replace(state)

own=(work/"after-capacity-candidate.lock").open("a")
fcntl.flock(own,fcntl.LOCK_EX | fcntl.LOCK_NB)
if trial.exists():
    raise SystemExit("Existing candidate test requires review")
mark("queued_after_capacity")
with (work/"after-joint-stale-slots.lock").open("a") as prior:
    fcntl.flock(prior,fcntl.LOCK_EX)
    status=json.loads((work/"after-joint-stale-slots.json").read_text())
    if status["phase"] not in ("capacity_exhaustion_observed","all_distinct_threads_accounted"):
        mark("waiting_for_capacity_review")
        raise SystemExit(1)
    with (work/"formal-live-series.lock").open("a") as series, (work/"formal-live.lock").open("a") as pair:
        fcntl.flock(series,fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(pair,fcntl.LOCK_EX | fcntl.LOCK_NB)
        mark("running")
        with (work/(trial.name+".log")).open("x") as log:
            rc=subprocess.run([sys.executable,"-Bu",str(work/"run_camera_clock.py"),"1","--gate","--feedback",
                               "--candidate-source-control","--reuse=/tmp/eos-opt2-feedback-r1"],
                              stdout=log,stderr=subprocess.STDOUT).returncode
        proof=trial/"candidate-control-result.json"
        result=json.loads(proof.read_text()) if proof.exists() else {}
        mark("verified" if rc==0 and result.get("passed") else "needs_review",
             runner_exit=rc,cases=result.get("cases",[]))
        if rc or not result.get("passed"):
            raise SystemExit(1)
