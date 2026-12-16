"""Follow the verified idle series with the joint stale-motion and recovery diagnostic."""
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent
name = "D2-diag-stale-opt12-cycles-r1"
retry = sys.argv[1:] == ["--scope-retest"]
if sys.argv[1:] and not retry:
    raise ValueError("Unknown arguments")
original = work.parent/name
if retry:
    name += "-a2"
trial = work.parent / name
status = work / "after-idle-joint-stale.json"


def record(phase, **fields):
    temp = status.with_suffix(".tmp")
    with temp.open("w") as stream:
        json.dump(dict(phase=phase, trial=name, observed=datetime.now().astimezone().isoformat(),
                       **fields), stream, indent=2)
    temp.replace(status)


def load(path):
    return json.loads(path.read_text())


own = (work / "after-idle-joint-stale.lock").open("a")
fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
if retry:
    state = load(status)
    evidence = load(original/"approved-scope-resource-wait.json")
    snapshot = load(original/"transport/round-01/result.json")["s3_live_ai"]
    release = load(original/"exp_a/scene-release.json")
    if not (state["phase"]=="needs_review" and state["trial"]==original.name and
            snapshot["workflow_id"]==evidence["workflow"] and snapshot["status"]!="completed" and
            evidence["exact_model_eligible"] is False and not evidence["subtasks"] and
            release["scene_released"] and release["guest_released"]):
        raise ValueError("Prior incompatible scope has no verified terminal and release evidence")
    with (original/"scope-retest-provenance.json").open("x") as history:
        json.dump(dict(original=original.name,retest=name,reason="incompatible_approved_model",
                       original_controller=state,observed_workflow_state=snapshot["status"],
                       original_timing=snapshot.get("e2e_wct_s"),in_formal_denominator=False),history,indent=2)
if trial.exists():
    raise SystemExit("Review existing diagnostic; preserve its evidence")
record("queued_after_idle_series")
with (work / "formal-live-series.lock").open("a") as series:
    fcntl.flock(series, fcntl.LOCK_EX)
    if load(work / "formal-live-series.json")["phase"] != "idle_series_complete":
        record("waiting_for_idle_failure_review")
        raise SystemExit(1)
    with (work / "formal-live.lock").open("a") as pair:
        fcntl.flock(pair, fcntl.LOCK_EX | fcntl.LOCK_NB)
        record("starting_joint_diagnostic")
        with (work / (name + ".log")).open("x") as log:
            run = subprocess.run([sys.executable, "-Bu", str(work / "run_camera_clock.py"), "1",
                                  "--gate", "--feedback", "--combined", "--cycles",
                                  "--joint-stale-control", "--reuse=/tmp/eos-opt12-cycles-r1",
                                  *(["--attempt=2","--verify-robot-model"] if retry else [])],
                                 stdout=log, stderr=subprocess.STDOUT)
        if run.returncode:
            record("needs_review", returncode=run.returncode)
            raise SystemExit(run.returncode)
        verify = subprocess.run([sys.executable, "scripts/bench/verify_mechanism_trial.py", str(trial),
                                 "--out", str(trial / "mechanism-combination.json")])
        stale = load(trial / "stale-motion/verification.json")
        normal = load(trial / "mechanism-combination.json")
        ok = (verify.returncode == 0 and stale["passed"] and stale["kernel_reject_delta"] == 1
              and stale["host_matching_motion_commands"] == 0 and stale["hold_confirmed"]
              and normal["group"] == "Opt1+Opt2" and normal["passed"] and normal["injected_stale_control"])
        if retry:
            proof = trial/"transport/round-01"
            files = sorted(proof.glob("scope-check-*.json"))
            checked = [load(f) for f in files]
            transport = load(proof/"result.json")["s3_live_ai"]
            ok = ok and bool(checked and checked[-1]["model_matches"]
                             and checked[-1]["conversation"]==transport["conversation_id"]
                             and checked[-1]["proposal"]==transport["proposal_id"])
        record("verified" if ok else "needs_review", stale=stale, recovery_workflow=normal["workflow"],
               recovered=normal["physical"], source="diagnostic, independent from formal Exp-C")
        if not ok:
            raise SystemExit(1)
