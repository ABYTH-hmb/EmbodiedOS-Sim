"""Verify workflow-level mechanism evidence in an archived StarryOS trial."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def analyze(trial):
    boot = read(trial / "exp_a" / "boot-evidence.json")
    work = read(trial / "transport" / "round-01" / "result.json")["s3_live_ai"]
    stats = read(trial / "transport-mechanisms.json")
    before, after = stats["before"], stats["after"]
    clock = read(trial / "clock-workflow-validation.json")
    gate = read(trial / "frame-gate-workflow.json")
    jobs = read(trial / "worker-during-transport.json")
    cohort = "ability-scheduler" in boot["mechanisms"]
    actions = [s for task in work["tasks"] for s in task["subtasks"]]
    executions = {s["execution_id"] for s in actions if s.get("execution_id")}
    events = [json.loads(line) for line in (trial / "ability-invocations.jsonl").read_text().splitlines()]
    mapping = {}
    for e in events:
        if e["execution"] in executions and e["workflow"] == work["workflow_id"]:
            mapping.setdefault(e["invocation_id"], set()).add((e["ability_task"], e["execution"]))
    targets = {"PlanRoute", "GenerateCandidates", "MoveToPosture"}
    expected = {i for i, owners in mapping.items() if any(t in targets for t, _ in owners)}
    verified_jobs = []
    for r in jobs:
        matches = mapping.get(r["invocation"], set())
        valid = (len(matches) == 1 and any(t == r["task"] for t, _ in matches)
                 and r.get("terminal") == 3 and r.get("reaped") and r.get("callback_cpu_ns", 0) > 0
                 and 0 < r.get("submitted_ns", 0) <= r.get("callback_start_ns", 0)
                 <= r.get("callback_end_ns", 0) <= r.get("finished_ns", 0))
        verified_jobs.append({"invocation": r["invocation"], "task": r["task"],
                              "executions": sorted(x for _, x in matches), "job": r.get("job"), "verified": bool(valid)})
    queue = (len(jobs) > 0 and {r["task"] for r in jobs} == targets
             and {r["invocation"] for r in jobs} == expected and len(expected) == len(jobs)
             and len(set(r.get("job") for r in jobs)) == len(jobs)
             and all(j["verified"] for j in verified_jobs)
             and all(after[k] - before[k] == len(jobs) for k in ("accel_worker_grants", "accel_worker_finishes"))
             and before["accel_used_slots"] == after["accel_used_slots"] == 0)
    periodic = "periodic-control-accounting" in boot["mechanisms"]
    if periodic:
        schedule = read(trial / "control-period-verification.json")
        scheduler = schedule["workflow"] == work["workflow_id"] and schedule["verified"]
    elif cohort:
        sched = read(trial / "scheduler-workflow-validation.json")
        scheduler = (sched["workflow_id"] == work["workflow_id"] and sched["receipt_count"] > 0
                     and sched["joined_count"] == sched["balanced_count"] == sched["receipt_count"]
                     and set(sched["joined_by_class"]) == {"0", "1"} and sched["all_jobs_accounted"]
                     and after["registered"] == before["registered"] == 0)
    else:
        scheduler = (before["registered"] == after["registered"] == 0
                     and after["jobs_completed"] == before["jobs_completed"])
    fresh = [v for v in gate["events"] if v["boundary"] in {"locate", "motion"}]
    leases = bool(fresh and clock["frames"] and all(v.get("buffer_released") and v.get("buffer_handle") for v in fresh)
                  and all(before[k] == after[k] == 0 for k in ("buffer_job_leases", "buffer_used_sensor"))
                  and clock["clock_verified"] and all(v.get("business_execution") in executions for v in clock["frames"]))
    allowed = gate.get("normal_gate_verified", gate["gate_verified"])
    identity = (clock["workflow"] == gate["workflow"] == work["workflow_id"] and
                {"vision-frame-gate", "sensor-buffer-import", "worker-accel", "camera-source-clock"}.issubset(boot["mechanisms"]))
    passed = bool(identity and clock["physical_pass"] and allowed and leases and queue and scheduler)
    return dict(group="Opt1+Opt2" if cohort else "Opt2", diagnostic="normal single-box",
                passed=passed, workflow=work["workflow_id"], executions=sorted(executions),
                task_statuses=[s.get("status") for s in actions], started=stats["started"], ended=stats["ended"],
                normal_gate=allowed, injected_stale_control=gate["stale_positive_control"],
                buffer=leases, queue=queue, worker_jobs=verified_jobs, scheduler_condition=scheduler,
                scope="periodic control" if periodic else ("ability callback" if cohort else "dedicated scheduling disabled"),
                physical=clock["physical_pass"], elapsed_s=clock["elapsed_s"],
                final_xy_mm=clock["settling"]["final_xy_mm"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = analyze(args.trial)
    if args.out:
        with args.out.open("x") as f:
            json.dump(result, f, indent=2)
    print(json.dumps({k:v for k,v in result.items() if k not in ("worker_jobs", "executions")}, ensure_ascii=False))
    raise SystemExit(0 if result["passed"] else 1)
