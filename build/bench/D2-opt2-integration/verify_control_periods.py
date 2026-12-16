"""Reconcile each original safety-loop sample with one native job and its thread reservation."""
from collections import Counter
from pathlib import Path
import json
import sys

trial = Path(sys.argv[1])
read = lambda name: json.loads((trial / name).read_text())
fixed="--fixed" in sys.argv[2:]
if fixed:
    record=read("result.json")
    direct=record["loads"][record.get("measured_load","idle")]["rounds"][0]
    executions={step["execution_id"] for step in direct["steps"] if step.get("execution_id")}
    workflow_id=None
else:
    workflow=read("transport/round-01/result.json")["s3_live_ai"]
    executions={s["execution_id"] for task in workflow["tasks"] for s in task["subtasks"] if s.get("execution_id")}
    workflow_id=workflow["workflow_id"]
st = read("transport-mechanisms.json")
rows = read("scheduler-during-transport.json")
feedback = read("feedback-during-transport.json")
events = [json.loads(line) for line in (trial / "ability-invocations.jsonl").read_text().splitlines()]
owned = {(e["invocation_id"],e["ability_task"]):e["execution"] for e in events
         if (fixed or e["workflow"] == workflow_id) and e["execution"] in executions}
callbacks = [r for r in rows if r["scope"] == "reservation"]
jobs = [r for r in rows if r["scope"] == "control_period"]
samples = [(b,s) for b in feedback for s in b["samples"]]
matches = []
used = set()
for burst, sample in samples:
    found = [i for i,j in enumerate(jobs) if j["tid"] == burst["tid"] and j["invocation"] == burst["invocation"]
             and j["start_ns"] <= sample["start_ns"] <= sample["finish_ns"] <= j["end_ns"]]
    if len(found) != 1 or found[0] in used:
        continue
    idx = found[0]
    j = jobs[idx]
    rs = [r for r in callbacks if r["tid"] == j["tid"] and r["task_class"] == 0 and
          r["start_ns"] <= j["start_ns"] <= j["end_ns"] <= r["end_ns"] and r["registered"] and r["unregistered"]]
    if len(rs) != 1 or not j["begun"] or not j["ended"] or j["period_ns"] != 20_000_000:
        continue
    if (j["invocation"],j["task"]) not in owned or j["release_ns"] != sample["release_ns"]:
        continue
    if not all(k in j for k in ("before_cpu_ns","after_cpu_ns","before_cbs_exhaustions","after_cbs_exhaustions")):
        continue
    used.add(idx)
    matches.append(dict(invocation=j["invocation"],task=j["task"],tid=j["tid"],execution=owned[j["invocation"],j["task"]],
                        release_ns=j["release_ns"],start_ns=sample["start_ns"],finish_ns=sample["finish_ns"],
                        cpu_ns=sample["thread_cpu_ns"],exhaustions=j["after_cbs_exhaustions"]-j["before_cbs_exhaustions"]))
deltas = {k:st["after"][k]-st["before"][k] for k in ("jobs_completed","jobs_over_budget","jobs_cpu_caliber",
          "registration_rejects","mode_switches","registered","accel_worker_grants","accel_worker_finishes")}
classes = dict(Counter(str(r["task_class"]) for r in callbacks))
balanced = all(r["registered"] and r["unregistered"] and r["after_cpu_ns"] >= r["before_cpu_ns"]
               and (r["invocation"],r["task"]) in owned for r in callbacks)
ok = bool(callbacks and jobs and set(classes)=={"0","1"} and balanced and len(matches)==len(samples)==len(jobs)
          and deltas["jobs_completed"]==len(matches) and deltas["registered"]==deltas["registration_rejects"]==0
          and st["after"]["registered"]==0 and all(r["exhaustions"]>=0 for r in matches))
if fixed:
    physical_pass = read("physical-outcome.json")["strict_pass"]
elif "--s4-natural" in sys.argv[2:]:
    box = read("natural-box.json")
    slots = [s.get("execution_id") for task in workflow["tasks"] for s in task.get("subtasks", [])
             if s.get("skill_name") or s.get("execution_id")]
    # Preserve the failed workflow's original positions. A missing dispatch is
    # never an execution and must never qualify a partial chain as complete.
    assert box["workflow"] == workflow_id and box["execution_ids"] == slots
    incomplete = [i for i, eid in enumerate(slots, 1) if not eid]
    assert not incomplete or (workflow.get("status") != "completed" and not box["physical_success"])
    physical_pass = box["physical_success"]
else:
    physical_pass = read("clock-workflow-validation.json")["physical_pass"]
data = dict(workflow=workflow_id,verified=ok,scope="periodic control",physical=physical_pass,
            raw_feedback_cycles=len(samples),native_jobs=len(jobs),matched=len(matches),reservations=len(callbacks),
            classes=classes,balanced=balanced,counters=deltas,initial_mode=st["before"]["mode"],final_mode=st["after"]["mode"],
            data=matches)
if not fixed and "--s4-natural" in sys.argv[2:]:
    data.update(executed_periods_verified=ok, missing_execution_steps=incomplete)
    data["verified"] = ok and not incomplete
with (trial/"control-period-verification.json").open("x") as f:
    json.dump(data,f,indent=2)
print({k:v for k,v in data.items() if k!="data"},flush=True)
