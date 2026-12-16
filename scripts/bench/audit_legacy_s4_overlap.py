"""Measure only observed foreground-window overlap in archived resident-load runs."""
import argparse
import json
from pathlib import Path

def audit(folder):
    result=json.loads((folder/"result.json").read_text())
    start,end=result["foreground_started_s"],result["foreground_finished_s"]
    rows=[json.loads(l) for l in (folder/"background.jsonl").read_text().splitlines() if l.strip()]
    samples=[r for r in rows if start<=r.get("elapsed_s",-1)<=end]
    metrics=("cpu_worker_ticks","plan_ok","snapshots","glb_stream_bytes","glb_ok")
    def difference(key):
        if len(samples)<2 or any(key not in r for r in samples):
            return None
        counts=[r[key] for r in samples]
        return counts[-1]-counts[0] if all(b>=a for a,b in zip(counts,counts[1:])) else None
    windows=[]
    for a,b in zip(samples,samples[1:]):
        both_resident=all(r.get("alive_cpu_workers")==4 and r.get("alive_memory_workers")==1 for r in (a,b))
        if both_resident and all(k in a and k in b and b[k]>a[k] for k in metrics[:-1]):
            windows.append((a["elapsed_s"],b["elapsed_s"]))
    rss=[r["memory_worker_rss_kib"] for r in samples if "memory_worker_rss_kib" in r]
    return dict(source=str(folder),legacy=True,foreground_start_s=start,foreground_end_s=end,foreground_s=end-start,
                samples_inside=len(samples),observed_span_s=samples[-1]["elapsed_s"]-samples[0]["elapsed_s"] if samples else None,
                cpu_and_memory_processes_present=sum(r.get("alive_cpu_workers")==4 and r.get("alive_memory_workers")==1 for r in samples),
                deltas={k:difference(k) for k in metrics},memory_rss_kib_range=[min(rss),max(rss)] if rss else None,
                observation_windows_with_all_advancing=len(windows),total_window_span_s=sum(b-a for a,b in windows),
                legacy_chunk_mib=result.get("mem_chunk_mib"),legacy_limit_mib=result.get("mem_limit_mib"),
                per_cpu_thread_time_measured=False,held_class3_buffers_measured=False,class3_granted_compute_measured=False,
                target=result["target"],formal_new_s4=False)

def audit_fixed_group(base):
    rows=[]
    for number in range(1,11):
        trial=base/"exp_b"/f"s4-{number:02d}"
        physics=json.loads((trial/"physical-outcome.json").read_text())
        raw=json.loads((trial/"result.json").read_text())
        measured,=next(iter(raw["loads"].values()))["rounds"]
        executions=[step.get("execution_id") for step in measured["steps"]]
        attempts=[]
        for folder in sorted(trial.parent.glob(trial.name+"-background*")):
            receipt=json.loads((folder/"result.json").read_text())
            observed="foreground_started_s" in receipt and "foreground_finished_s" in receipt
            record=dict(directory=folder.name,foreground_observed=observed,original_returncode=receipt.get("returncode"),
                        aggregate_parallel_flags=receipt.get("parallel_activity_observed"))
            if observed:
                record.update(audit(folder))
            attempts.append(record)
        # Report all attempts. A missing or ambiguous timed receipt cannot establish this comparison.
        timed=[a for a in attempts if a["foreground_observed"] and a["original_returncode"]==0]
        rows.append(dict(round=number,source=str(trial),physical_pass=bool(physics["strict_pass"] and len(set(executions))==4
                             and all(executions)),executions=executions,elapsed_s=physics["elapsed_s"],
                         attempts=attempts,timed_attempt_count=len(timed),
                         all_advancing_windows=timed[0]["observation_windows_with_all_advancing"] if len(timed)==1 else None))
    return dict(group=base.name,scope="entire foreground driver window",rounds=rows,summary=dict(
        physical_pass=sum(r["physical_pass"] for r in rows),timed_legacy_load=sum(r["timed_attempt_count"]==1 for r in rows),
        startup_attempts_without_timed_foreground=sum(not a["foreground_observed"] for r in rows for a in r["attempts"]),
        rounds_with_all_advancing=sum(bool(r["all_advancing_windows"]) for r in rows),
        strict_new_s4=False))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--save",action="store_true")
    p.add_argument("--fixed",action="store_true",help="Inspect all fixed four-step Exp-B trials and earlier start attempts")
    args=p.parse_args()
    groups=("L0-formal","D2-fair-formal","D2-opt1-formal")
    results=([audit_fixed_group(args.work.parent/g) for g in groups] if args.fixed else
             [audit(args.work.parent/g/"exp_a_resident-background") for g in groups])
    if args.save:
        target=args.work/("historical-s4-fixed-overlap.json" if args.fixed else "historical-s4-overlap.json")
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps(results,indent=2)+"\n");tmp.replace(target)
    if args.fixed:
        print(json.dumps([(r["group"],r["summary"]) for r in results]))
    else:
        print(json.dumps([{k:r[k] for k in ["source","samples_inside","observation_windows_with_all_advancing","deltas"]} for r in results]))
