"""Resume predeclared S3 idle pairs after reviewing each physical and mechanism verdict."""
from formal_review import failure_reviewed
import fcntl
import json
import re
from datetime import datetime
from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent

if __name__ == "__main__" and json.loads((work/"formal-matrix.json").read_text()).get("profile")=="matched-cohort-v1":
    print("Retired detailed-prompt series. Use scripts/bench/dispatch_design_s3_idle.py with the registered order.")
    raise SystemExit(0)

ledger = work / "formal-matrix.json"
state = work / "formal-live-series.json"
lock = (work / "formal-live-series.lock").open("a")
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

def mark(pair, phase, **fields):
    staging = state.with_suffix(".tmp")
    with staging.open("w") as stream:
        json.dump(dict(pair=pair, phase=phase, updated=datetime.now().astimezone().isoformat(),
                       **fields), stream, indent=2)
    staging.replace(state)

def results(pair):
    data = json.loads(ledger.read_text())
    result = {}
    for cell in data["formal_cells"]:
        if (cell["experiment"], cell["scenario"], cell["load"]) != ("A", "S3", "idle"):
            continue
        matches = [r for r in cell["trials"] if r["pair"] == pair]
        if len(matches) > 1:
            raise ValueError("Duplicate pair in cohort; review evidence")
        if matches:
            result[cell["group"]] = matches[0]
    return result

def check_retests(rows):
    for group, row in rows.items():
        if row["mechanism_verified"] and row["physical"]:
            continue
        source = work.parent / row["directory"]
        review = json.loads((source / "failure-review.json").read_text())
        name = review.get("retest")
        if not name:
            continue
        # The diagnostic uses a fresh private guest and stays outside the paired sample.
        trial = work.parent / name
        receipt = source / "retest-result.json"
        if receipt.exists():
            if json.loads(receipt.read_text())["verified"]:
                continue
            raise SystemExit("Review failed recovery before repeating a submitted trial")
        variant, donor, switches = {
            "Opt2": ("opt2-feedback", "/tmp/eos-opt2-feedback-r1", ["--gate", "--feedback"]),
            "Opt1+Opt2": ("opt12-cycles", "/tmp/eos-opt12-cycles-r1",
                          ["--gate", "--feedback", "--combined", "--cycles"]),
        }[group]
        match = re.fullmatch(rf"D2-formal-live-idle-{variant}-r{row['pair']}-a([2-9][0-9]*)", name)
        if not match:
            raise ValueError("Recovery identity differs from the failed cohort or round")
        with (work / "formal-live.lock").open("a") as exclusive:
            fcntl.flock(exclusive, fcntl.LOCK_EX | fcntl.LOCK_NB)
            mark(row["pair"], "diagnostic_retest", group=group, directory=name, original=source.name)
            active_path=work / "formal-live-active.json"
            active=dict(pair=row["pair"],group=group,group_round=row["pair"],attempt=int(match[1]),
                        box_in_chain=1,scenario="S3",load="idle",directory=name,source=source.name,
                        phase="diagnostic_retest",formal=False,
                        observed_at=datetime.now().astimezone().isoformat())
            tmp=active_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(active,indent=2)+"\n")
            tmp.replace(active_path)
            if not trial.exists():
                with (work / (name + ".log")).open("x") as log:
                    args = [sys.executable, "-Bu", str(work / "run_camera_clock.py"), str(row["pair"]),
                            *switches, "--formal-live", "--reuse="+donor, "--attempt="+match[1]]
                    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT)
                    (work / (name + ".pid")).write_text(str(proc.pid))
                    proc.wait()
            required = ["formal-start.json", "formal-end-scene.json", "transport/round-01/result.json",
                        "frame-gate-workflow.json", "exp_a/scene-release.json"]
            if any(not (trial / path).exists() for path in required):
                raise SystemExit("Missing recovery evidence; preserve directory before further trials")
            verdict = trial / "mechanism-combination.json"
            if not verdict.exists():
                subprocess.run([sys.executable, "scripts/bench/verify_mechanism_trial.py", str(trial),
                                "--out", str(verdict)], check=False)
            result = json.loads(verdict.read_text())
            original = json.loads((source / "formal-start.json").read_text())
            start = json.loads((trial / "formal-start.json").read_text())
            end = json.loads((trial / "formal-end-scene.json").read_text())
            scene_release = json.loads((trial / "exp_a/scene-release.json").read_text())
            with (trial / "transport/round-01/s3-trajectory.jsonl").open() as stream:
                scenes = {(v["instance_id"], v["generation"]) for v in map(json.loads, stream)}
            matched = (all(start[k] == original[k] for k in
                           ("seed","layout","scene_key","load","gate","delay_ms","model","kernel","resources","mechanisms"))
                       and end["instance_id"] == start["scene"] and end["generation"] > start["generation"]
                       and scenes == {(end["instance_id"], end["generation"])} and scene_release["guest_released"]
                       and result["workflow"] != row["workflow"] and result["group"] == group)
            verified = bool(matched and result["passed"] and result["physical"])
            with receipt.open("x") as stream:
                json.dump(dict(directory=name, group=group, workflow=result["workflow"], original=row["workflow"],
                               verified=verified, matched=matched, elapsed_s=result["elapsed_s"],
                               final_xy_mm=result["final_xy_mm"] if result["physical"] else None,
                               in_formal_denominator=False), stream, indent=2)
            if not verified:
                raise SystemExit("Diagnostic retest needs review")

for pair in range(1, 11):
    prior = results(pair)
    if any(not failure_reviewed(work.parent,r) for r in prior.values()):
        mark(pair, "failed_trial_needs_review")
        sys.exit(1)
    if set(prior) == {"Opt2", "Opt1+Opt2"}:
        check_retests(prior)
        continue
    mark(pair, "running")
    rc = subprocess.run([sys.executable, "-u", str(work / "formal_live_pair.py"), str(pair)]).returncode
    done = results(pair)
    if rc or set(done) != {"Opt2", "Opt1+Opt2"} or any(
            not failure_reviewed(work.parent,r) for r in done.values()):
        mark(pair, "needs_review", runner_exit=rc, registered=list(done))
        sys.exit(1)
    check_retests(done)
    mark(pair, "pair_reviewed", workflows={group: row["workflow"] for group, row in done.items()})
mark(10, "idle_series_complete")
