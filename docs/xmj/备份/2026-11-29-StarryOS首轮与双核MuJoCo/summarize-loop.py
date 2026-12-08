from pathlib import Path
import json
import statistics

out=Path(__file__).resolve().parent

def rank(values,n):
    return sorted(values)[(len(values)*n+99)//100-1]

def timing(rows):
    response=[(r["finish_ns"]-r["release_ns"])/1e6 for r in rows]
    start=[(r["start_ns"]-r["release_ns"])/1e6 for r in rows]
    work=[(r["finish_ns"]-r["start_ns"])/1e6 for r in rows]
    return dict(samples=len(rows),misses=sum(x>10 for x in response),p50_ms=rank(response,50),
                p95_ms=rank(response,95),p99_ms=rank(response,99),max_ms=max(response),
                wake_p95_ms=rank(start,95),work_p95_ms=rank(work,95))

modes={}
for path in sorted((out/"fair").glob("*/evidence.json")):
    trial=json.loads(path.read_text())
    modes.setdefault(trial["mode"],[]).append(trial)
results={}
for mode,trials in modes.items():
    passed=[t for t in trials if t["status"]=="passed"]
    result=results[mode]=dict(passed=len(passed),runs=len(trials),
                              failures=[t.get("error") for t in trials if t["status"]!="passed"])
    if not passed:
        continue
    groups=[]
    rows=[]
    for t in passed:
        rows.extend(t["samples"])
        running=[r for r in t["samples"] if r["camera_running"]]
        expired=[r for r in running if r["vision_source"]==t["seed"]["vision_source"] and r["vision_age_ms"]>1500]
        groups.append(dict(block=t["block"],warmup_wall_ms=round(t["warmup_ms"],2),host_schedstat=t["host_schedstat"],
            all=timing(t["samples"]),stall=timing(running),observed_stall_ms=t["camera_stall"]["duration_ms"],
            max_stall_finish_gap_ms=max((b["finish_ns"]-a["finish_ns"])/1e6 for a,b in zip(running,running[1:])),
            expired=len(expired),kernel_denied=sum(r["kernel_allowed"]==0 for r in expired),
            stale_turn_decisions=sum(r["turn_mrad"]!=0 for r in expired),
            stale_motion_mrad=t["stall_physics"]["actual_mrad"],recovery_motion_mrad=t["recovery_physics"]["actual_mrad"]))
    result.update(all=timing(rows),stall=timing([r for r in rows if r["camera_running"]]),
        groups=groups,expired=sum(g["expired"] for g in groups),
        kernel_denied=sum(g["kernel_denied"] for g in groups),
        stale_turn_decisions=sum(g["stale_turn_decisions"] for g in groups))
(out/"loop-summary.json").write_text(json.dumps(results,indent=2)+"\n")
for label,r in results.items():
    print(label, r["passed"],r["runs"],r.get("all"),r.get("stall"),
          r.get("expired"),r.get("kernel_denied"),r.get("stale_turn_decisions"),r["failures"])
    for g in r.get("groups",[]):
        print(" block",g["block"],g["all"]["misses"],g["all"]["p95_ms"],g["stall"]["misses"],
              g["stall"]["samples"],round(g["max_stall_finish_gap_ms"],2),
              g["expired"],g["stale_motion_mrad"],g["recovery_motion_mrad"])
