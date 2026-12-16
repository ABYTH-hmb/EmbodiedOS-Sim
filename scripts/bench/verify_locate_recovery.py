"""Verify a real single-box run that held on a naturally stale LocateObject and recovered."""
import argparse
import json
import math
from pathlib import Path
from verify_mechanism_trial import analyze

def read(p):
    return json.loads(p.read_text())

def rows(p):
    with p.open() as stream:
        return [json.loads(line) for line in stream]

def audit(trial):
    base = analyze(trial)
    gate = read(trial / "frame-gate-workflow.json")
    if gate["normal_gate_verified"] or not base["physical"]:
        raise ValueError("This audit requires a physical success with a nonuniform gate outcome")
    events = gate["events"]
    rejected, = [r for r in events if not r["allowed"]]
    index = events.index(rejected)
    fresh = events[index+1]
    workflow = base["workflow"]
    starts = {r["invocation_id"]:r for r in rows(trial/"ability-invocations.jsonl")
              if r["event"]=="action.started" and r["workflow"]==workflow}
    initial, retry = (starts[r["invocation"]] for r in (rejected,fresh))
    lineage = [r for r in rows(trial/"observation-lineage.jsonl") if r["workflow"]==workflow
               and r["execution"]==retry["execution"] and r["event"]=="observation.recorded"]
    recovered = [r for r in lineage if r["sequence"]==retry["sequence"]+1 and
                 ["revision",fresh["reference"]] in r["refs"] and ["object_ref","tote-large-smoke"] in r["refs"]]
    holds = (rejected["task"]==fresh["task"]=="LocateObject" and rejected["boundary"]==fresh["boundary"]=="locate"
             and rejected["error_type"]=="FrameRejected" and rejected["age_lower_ns"]>1_500_000_000
             and rejected["hold_confirmed"] and rejected["check_ns"]<=rejected["hold_begin_ns"]<=rejected["hold_end_ns"]
             and fresh["allowed"] and fresh["age_upper_ns"]<=1_500_000_000 and fresh["sequence"]>rejected["sequence"]
             and initial["execution"]==retry["execution"] and initial["skill"]==retry["skill"]=="grasp-object"
             and initial["action_key"].startswith("grasp:transport-object:") and retry["action_key"].startswith("grasp:transport-object:")
             and initial["sequence"]<retry["sequence"] and len(recovered)==1)
    # Bound the first host sample after the completed hold using the conservative clock interval.
    lo = rejected["host_capture_ns"]+rejected["age_upper_ns"]+rejected["hold_end_ns"]-rejected["check_ns"]
    hi = fresh["host_capture_ns"]
    window = [r for r in rows(trial/"transport/round-01/s3-trajectory.jsonl") if lo<=r["t_ns"]<=hi]
    host = rows(trial/"host-command-receipts.jsonl")
    posts = [r for r in host if rejected["host_capture_ns"]<=r["received_ns"]<=hi]
    motion = [r for r in events if r["boundary"]=="motion"]
    accepted = [r for r in events if r["allowed"]]
    physics = (len(window)>1 and all(r["in_hold"] for r in window)
               and max(b["t_ns"]-a["t_ns"] for a,b in zip(window,window[1:]))<=500_000_000)
    drift = max((math.dist(window[0]["base_pos"],r["base_pos"])*1000 for r in window),default=None)
    tracked = (all(r["mode"]=="kernel" and not r.get("injected_ms") and r.get("execution") in base["executions"]
                   and r["scene"]==rejected["scene"] and r["generation"]==rejected["generation"]
                   and r["robot"]==rejected["robot"] for r in events)
               and all(r["age_upper_ns"]<=1_500_000_000 for r in accepted)
               and len(accepted)==gate["deltas"]["vision_frame_accepts"] and gate["deltas"]["vision_frame_rejects"]==1
               and gate["unique_host_commands"] and len(host)==gate["host_motion_matches"]==len(motion)
               and motion and all(r.get("runtime_ack") and r["allowed"] for r in motion))
    ok = bool(base["group"]=="Opt1+Opt2" and base["buffer"] and base["queue"] and base["scheduler_condition"]
              and len(base["executions"])==4 and base["task_statuses"]==["completed"]*4 and holds and physics
              and drift is not None and drift<=1 and not posts and tracked)
    return dict(verified=ok,group=base["group"],workflow=workflow,physical=base["physical"],elapsed_s=base["elapsed_s"],
                final_xy_mm=base["final_xy_mm"],strict_all_fresh=gate["normal_gate_verified"],accepted=len(accepted),
                rejected=1,execution=initial["execution"],rejected_invocation=rejected["invocation"],
                fresh_invocation=fresh["invocation"],rejected_age_s=[rejected[k]/1e9 for k in ("age_lower_ns","age_upper_ns")],
                fresh_age_max_s=fresh["age_upper_ns"]/1e9,hold_samples=len(window),hold_base_drift_mm=drift,
                commands_while_held=len(posts),motion_commands=len(motion),physical_hold_verified=physics,
                buffer=base["buffer"],queue=base["queue"],periodic=base["scheduler_condition"])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    result=audit(args.trial)
    if args.out:
        with args.out.open("x") as stream:
            json.dump(result,stream,indent=2)
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
