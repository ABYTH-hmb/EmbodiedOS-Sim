import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parent
D=10_000_000

def distribution(values):
    if not values:
        return None
    values=sorted(values)
    return {f"p{p}":round(values[(len(values)*p+99)//100-1]/1e6,5) for p in (50,95,99,100)}

def aggregate(rows):
    timed=[
        (r["finish_ns"]-r["release_ns"],r["start_ns"]-r["release_ns"],
         r["compute_end_ns"]-r["compute_start_ns"],r["compute_end_ns"]-r["release_ns"],
         r["finish_ns"]-r["compute_end_ns"],r["ioctl_ns"]) for r in rows
    ]
    stalled=[r for r in rows if r["camera_running"]]
    late=lambda r:r["finish_ns"]-r["release_ns"]>D
    expired=[r for r in stalled if r["vision_source"]!=0 and r["vision_age_ms"]>1500]
    return dict(samples=len(rows),late=sum(t[0]>D for t in timed),late_when_compute_ended=sum(t[3]>D for t in timed),
                ioctl_only_crossings=sum(t[0]>D>=t[0]-t[5] for t in timed),
                response_ms=distribution([t[0] for t in timed]),wake_ms=distribution([t[1] for t in timed]),
                compute_wall_ms=distribution([t[2] for t in timed]),
                compute_cpu_ms=distribution([r["cpu_work_ns"] for r in rows if "cpu_work_ns" in r]),
                decision_ms=distribution([t[4] for t in timed]),
                snapshot_ms=distribution([r["snapshot_ns"] for r in rows]),
                ioctl_ms=distribution([r["ioctl_ns"] for r in rows if r["ioctl_called"]]),
                ioctl_before_check_ms=distribution([r["ioctl_before_check_ns"] for r in rows if r["ioctl_before_check_ns"]]),
                ioctl_after_check_ms=distribution([r["ioctl_after_check_ns"] for r in rows if r["ioctl_after_check_ns"]]),
                calls=sum(r["ioctl_called"] for r in rows),cached=sum(r.get("cached_denial",False) for r in rows),
                stall_n=len(stalled),stall_late=sum(map(late,stalled)),stale_n=len(expired),
                stale_decision_ms=distribution([r["finish_ns"]-r["compute_end_ns"] for r in expired]),
                stale_ioctl_ms=distribution([r["ioctl_ns"] for r in expired if r["ioctl_called"]]),
                cached_decision_ms=distribution([r["finish_ns"]-r["compute_end_ns"] for r in rows if r.get("cached_denial")]),
                stale_denied=sum(r["kernel_allowed"]==0 and r["turn_mrad"]==0 for r in expired))

result={}
for stage in ("fair","tuned","tuned-smoke"):
    modes={}
    for path in sorted((root/stage).glob("*/evidence.json")):
        trial=json.loads(path.read_text())
        modes.setdefault(trial["mode"],[]).append(trial)
    if not modes:
        continue
    result[stage]={}
    for mode,trials in modes.items():
        good=[x for x in trials if x["status"]=="passed"]
        rows=[r for t in good for r in t["samples"]]
        m=dict(passed=len(good),trials=len(trials),failed=[t["error"] for t in trials if t["status"]!="passed"])
        if rows:
            m.update(aggregate(rows))
            m["blocks"]=[dict(block=t["block"],late=sum(r["finish_ns"]-r["release_ns"]>D for r in t["samples"]),
                              motion=t["stall_physics"]["actual_mrad"],recovery=t["recovery_physics"]["actual_mrad"])
                         for t in good]
        result[stage][mode]=m
        print(stage,mode,json.dumps(m,ensure_ascii=False))
(root/"timing-summary.json").write_text(json.dumps(result,indent=2)+"\n")
