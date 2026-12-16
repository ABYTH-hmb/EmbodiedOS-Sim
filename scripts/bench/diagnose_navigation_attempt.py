"""Explain a navigation attempt from completed receipts, even after a failed pick."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def bounds(values):
    return [min(values)/1e6, max(values)/1e6] if values else []


def diagnose(trial):
    fixed=read(trial/"fixed-result.json")
    assert fixed["directory"]==trial.name and fixed["kind"]=="navigation"
    motion=read(trial/"motion-terminals.json")
    status=read(trial/"transport-mechanisms.json")
    prev, end=status["before"], status["after"]
    kernel=read(trial/"scheduler-during-transport.json")
    workers=read(trial/"worker-during-transport.json")
    denied=[]
    for r in workers:
        if "admission_errno" not in r:
            continue
        matches=[a for a in motion["actions"] if a["invocation"]==r["invocation"] and a["task"]==r["task"]]
        denied.append(dict(invocation=r["invocation"],task=r["task"],tid=r["tid"],
                           errno=r["admission_errno"],job=r.get("job"),
                           executions=[a["execution"] for a in matches],errors=[a.get("error_code") for a in matches]))
    legs=[]
    for loop in read(trial/"feedback-during-transport.json"):
        if loop["loop"]!="navigation_feedback":
            continue
        ident=loop["invocation"]
        actions=[a for a in motion["actions"] if a["invocation"]==ident and a["task"]=="FollowRoute"]
        commands=[c for c in motion["host_commands"] if c["command"]==loop["command"]]
        jobs=[j for j in kernel if j["scope"]=="control_period" and j["invocation"]==ident
              and j["tid"]==loop["tid"] and j["pid"]==loop["pid"]]
        s=loop["samples"]
        interval=loop["interval_ns"]
        paired=sum(len([j for j in jobs if j["begun"] and j["ended"] and j["release_ns"]==r["release_ns"]
                        and j["start_ns"]<=r["start_ns"]<=r["finish_ns"]<=j["end_ns"]])==1 for r in s)
        skipped=sum(r.get("skipped",0) for r in s)
        late=sum(r["finish_ns"]>r["release_ns"]+interval for r in s)
        legs.append(dict(invocation=ident,command=loop["command"],tid=loop["tid"],carried=loop["carried"],
                         executions=[a["execution"] for a in actions],host_status=[c["status"] for c in commands],
                         matched_kernel_jobs=paired,recorded_jobs=len(jobs),actual_samples=len(s),
                         interval_ms=interval/1e6,missed_deadlines=late,skipped_between_updates=skipped,
                         elapsed_ms=bounds([r["finish_ns"]-r["start_ns"] for r in s]),
                         control_cpu_ms=bounds([r["thread_cpu_ns"] for r in s]),
                         sdk_read_cpu_ms=bounds([sum(j["cpu_ns"] for j in r["io"]) for r in s if "io" in r]),
                         combined_cpu_ms=bounds([r["thread_cpu_ns"]+sum(j["cpu_ns"] for j in r["io"]) for r in s if "io" in r]),
                         load_checks=sum(bool(r.get("load_check")) for r in s),
                         first_job_end_ns=jobs[0]["end_ns"] if jobs else None))
    delta={k:end[k]-prev[k] for k in ("jobs_completed","jobs_over_budget","mode_switches",
           "accel_worker_grants","accel_worker_finishes","accel_terminal")}
    return dict(trial=trial.name, group=fixed["group"], revision=fixed["revision"], diagnostic_only=True,
                fixed_passed=fixed["passed"],physical_pass=fixed["physical_pass"],
                measurement_passed=read(trial/"measurement.json").get("passed") if (trial/"measurement.json").exists() else None,
                mode_before=prev["mode"],mode_after=end["mode"],last_switch_ns=end["last_switch_ns"],
                counters=delta,end_slots=end["accel_used_slots"],denied=denied,navigation=legs)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    report=diagnose(args.trial)
    body=json.dumps(report,ensure_ascii=False,indent=2)
    if args.save:
        dest=args.trial.parent/"D2-opt2-integration"/"ce-validation"/"reviews"
        dest.mkdir(exist_ok=True)
        with (dest/(args.trial.name+".json")).open("x") as out:
            out.write(body+"\n")
    print(body)
