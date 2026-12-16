"""Read actual gripper feedback cycles from a native workflow trial."""
from pathlib import Path
import json
import statistics
import sys

trial = Path(sys.argv[1])
read = lambda name: json.loads((trial / name).read_text())
work = read("transport/round-01/result.json")["s3_live_ai"]
bursts = read("feedback-during-transport.json")
events = [json.loads(s) for s in (trial / "ability-invocations.jsonl").read_text().splitlines()]
by_id = {}
for event in events:
    if event["workflow"] == work["workflow_id"]:
        by_id.setdefault(event["invocation_id"], set()).add(event["execution"])
summary = []
cpu, wake = [], []
for burst in bursts:
    rows = burst["samples"]
    owners = by_id.get(burst["invocation"], set())
    execution = next(iter(owners)) if len(owners) == 1 else None
    valid = bool(rows and all(0 < v["start_ns"] <= v["finish_ns"] and v["thread_cpu_ns"] >= 0 for v in rows))
    later = rows[1:]
    valid = valid and rows[0]["release_ns"] is None and all(
        v["release_ns"] is not None and v["start_ns"] >= v["release_ns"] >= prior["finish_ns"]
        for prior, v in zip(rows, later))
    if valid and execution:
        cpu.extend(v["thread_cpu_ns"] for v in rows)
        wake.extend(v["start_ns"] - v["release_ns"] for v in later)
    summary.append(dict(loop=burst["loop"], invocation=burst["invocation"], execution=execution, task=burst["task"],
                        tid=burst["tid"], samples=len(rows), interval_ns=burst["interval_ns"], valid=valid))

def median_ms(values):
    return statistics.median(values) / 1e6 if values else None

record = dict(workflow=work["workflow_id"], success=work["status"]=="completed", bursts=summary,
              joined_samples=len(cpu), raw_samples=sum(len(b["samples"]) for b in bursts),
              observed_wakeups=len(wake), thread_cpu_ms_median=median_ms(cpu), wake_lag_ms_median=median_ms(wake))
record["periods_observed"] = bool(record["success"] and wake and summary and all(b["valid"] for b in summary))
with (trial / "feedback-analysis.json").open("x") as f:
    json.dump(record, f, indent=2)
print({k:v for k,v in record.items() if k!="bursts"})
if not record["periods_observed"]:raise SystemExit("No verified live feedback cycles")