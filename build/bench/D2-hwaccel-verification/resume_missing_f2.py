"""Run the outstanding F2 injections after the original serial matrix releases the simulator."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

from cohort_coverage import reconnect_batches, injected_executions
from matrix import phase, run_log
from run_live import host_idle, qemu_pids

WORK = Path(__file__).resolve().parent
BENCH = WORK.parent


def run_missing(group):
    tag = f"D2-{group}-fault-only-F2"
    batches = reconnect_batches(BENCH, tag)
    if not batches:
        raise RuntimeError(f"No archived original F2 result for {group}")
    rows = [r for batch in batches for r in json.loads(batch.read_text())["rows"]]
    remaining = 10 - injected_executions(rows)
    if remaining <= 0:
        return
    last = batches[-1]
    suffix = last.parent.name[len(tag):]
    release = BENCH / f"D2-{group}-fault-only-warmup{suffix}" / "exp_a/scene-release.json"
    receipt = json.loads(release.read_text())
    if not (receipt.get("scene_released") and receipt.get("guest_released")):
        raise RuntimeError(f"Missing verified {group} teardown")
    # A workflow may end at the model request before grasp execution exists.
    # Keep this attempt; replace only a missing exposure to the injected fault.
    last_row = json.loads(last.read_text())["rows"][-1]
    if last_row.get("disconnected") or last_row.get("workflow_status") != "failed":
        raise RuntimeError(f"Inspect last {group} workflow before resuming")
    raw = BENCH / last_row["workflow_result"]
    log = raw.with_name("runner.log").read_text()
    provider_timeout = "api.deepseek.com" in log and any(term in log for term in ("context deadline exceeded", "unexpected EOF"))
    workflow = json.loads(raw.read_text())["s3_live_ai"]
    tasks = workflow.get("tasks") or []
    invalid_plan = (workflow.get("workflow_id") == last_row.get("observed_workflow_id")
                    and workflow.get("status") == "failed" and tasks
                    and all(task.get("subtasks") == [] for task in tasks)
                    and any("Task Planning Run 返回非法 JSON" in (task.get("reason") or "") for task in tasks))
    if not (provider_timeout or invalid_plan):
        raise RuntimeError(f"Inspect {group} failure before resuming")
    host_idle()
    if list(qemu_pids()):
        raise RuntimeError("Another guest owns the simulator")
    run_id = 1 + (int(suffix[2:]) if suffix else 1)
    run_log(f"{group}-isolated-Pilot-reconnect-r{run_id}", WORK / "reconnect_starry.py",
            group, "--run-id", str(run_id), "--rounds", str(remaining))


if __name__ == "__main__":
    os.umask(0o077)
    with (WORK / "f2-continuation.lock").open("a") as own, (WORK / "isolated-guest-recovery.lock").open("a") as shared:
        fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(shared, fcntl.LOCK_EX)
        # The previous runner logs this only after both groups return.
        events = [json.loads(line) for line in (WORK / "matrix-events.jsonl").read_text().splitlines()]
        if not any(e["phase"] == "isolated-guest-recovery-sequence-ended" for e in events):
            raise RuntimeError("Previous runner ended without handoff")
        for group in ("opt1", "fair"):
            try:
                run_missing(group)
            except (RuntimeError, OSError, subprocess.SubprocessError) as error:
                print(group, str(error), flush=True)
                phase(f"{group}-F2-continuation-needs-review")
            finally:
                subprocess.run([sys.executable, str(WORK / "formal_report.py")], check=True)
        phase("F2-continuation-ended")
