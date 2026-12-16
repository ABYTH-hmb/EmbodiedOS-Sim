"""Audit class-3 planning batches, real foreground grants and physical trial evidence."""
import argparse
import errno
import json
import os
import subprocess
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    directory = trial / "background-planning"
    lines = [json.loads(s) for s in (directory/"samples.jsonl").read_text().splitlines()]
    config = read(directory/"input.json")
    releases = read(directory/"end.json")
    states = read(trial/"transport-mechanisms.json")
    record=read(trial/"result.json")
    label=record.get("measured_load")
    if label not in ("S4","class3_batch_planning_only"):raise ValueError("Unexpected foreground load")
    raw=record["loads"][label]["rounds"][0]
    fg = read(trial/"worker-during-transport.json")
    jobs = [event for row in lines for event in row.get("events", [])]
    rejected = [r for sample in lines for r in sample.get("admission_rejections", [])]
    retries_ok = (len(rejected) == releases["last"].get("admission_denied", 0)
                  and all(r.get("admission_errno")==errno.EDQUOT and r.get("task_class")==3
                          and "job" not in r and r.get("paths")==0 and r.get("denied_ns",0)>0
                          and not r.get("cleanup_error") for r in rejected))
    maps = [row for row in lines if row["phase"]=="map"]
    ids = {j.get("job") for j in jobs}
    workers = {(j.get("worker"),j.get("tid")) for j in jobs}
    traces_ok = bool(retries_ok and jobs and len(ids)==len(jobs) and None not in ids and
                     not ids.intersection(j["job"] for j in fg) and len(workers)==2 and
                     all(j.get("task_class")==3 and j.get("terminal")==3 and j.get("reaped")
                         and j.get("cpu_ns",0)>0 and j.get("paths")==config["batch_size"]
                         and j["submitted_ns"]<=j["begin_ns"]<j["end_ns"]<=j["finished_ns"]
                         and j.get("first_grid_cells",0)>=2 and len(j.get("first_route",[]))>=2
                         and len(j.get("path_digest",""))==64 and not j.get("error") and not j.get("cleanup_error")
                         for j in jobs))
    # The lower-priority job must be observed actually queued during the front job's callback.
    # All comparisons below use the guest monotonic domain, including kernel timestamps.
    priority=[]
    for front in fg:
        overtaken=[j["job"] for j in jobs if j.get("first_queued_ns",2**63)<=front["submitted_ns"]
                   and front["callback_start_ns"]<=j.get("last_queued_ns",-1)
                   and j.get("begin_ns",0)>=front["finished_ns"]]
        if overtaken:
            priority.append(dict(front_job=front["job"],task=front["task"],class_id=front["task_class"],
                                 earlier_waiters=overtaken))
    sdk=os.environ.get("EMBODIED_REPLAY_PYTHON","/tmp/eos-linux014-qualified/install/releases/0.1.4/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python")
    replay=json.loads(subprocess.check_output([sdk,str(Path(__file__).with_name("replay_batch_routes.py")),str(directory)]))
    replay_ok=bool(len(maps)==1 and replay["sdk_sha256"]==maps[0].get("sdk_sha256") and
                   replay["grid_digest"]==maps[0]["grid_digest"] and traces_ok and
                   all(j["path_digest"]==replay["batch_digests"][j["worker"]]
                       and j["first_route"]==replay["routes"][j["worker"]]["waypoints"]
                       and j["first_grid_cells"]==replay["routes"][j["worker"]]["cells"] for j in jobs))
    pid_set={r["pid"] for r in lines}
    ordered=(len(pid_set)==1 and all(x["guest_ns"]<y["guest_ns"] and x["host_received_ns"]<y["host_received_ns"]
                                    for x,y in zip(lines,lines[1:])))
    activity=[]
    for step in raw["steps"]:
        a,b=step["submit_monotonic_ns"],step["terminal_observed_monotonic_ns"]
        enclosed=[r for r in lines if a<=r["host_received_ns"]<=b and r["phase"]=="working"]
        events=[j for row in enclosed for j in row.get("events",[])]
        # Requests from this reporter are synchronous. Its second timestamp was taken AFTER
        # the host received the first request inside the step. Its last timestamp precedes
        # receipt on the host. No clock offsets or network-latency assumption are needed.
        enclosed_jobs=[]
        if ordered and len(enclosed)>=3:
            lo,hi=enclosed[1]["guest_ns"],enclosed[-1]["guest_ns"]
            enclosed_jobs=[j for j in jobs if lo<=j.get("begin_ns",-1)<j.get("end_ns",-1)<=hi]
        activity.append(dict(skill=step["skill_name"],execution=step["execution_id"],
                             delivered_batches=len(events), unique_workers=len({j["worker"] for j in events}),
                             computed_inside=len(enclosed_jobs),inside_threads=sorted({j["tid"] for j in enclosed_jobs}),
                             inside_cpu_s=sum(j["cpu_ns"] for j in enclosed_jobs)/1e9,
                             guest_time_bracket_ns=[enclosed[1]["guest_ns"],enclosed[-1]["guest_ns"]] if len(enclosed)>=3 else None))
    deltas={k:states["after"][k]-states["before"][k]
            for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal","accel_used_slots")}
    counts_ok = all(deltas[k]==len(fg)+len(jobs) for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal"))
    map_ok = len(maps)==1 and maps[0]["generation"]==config["generation"]==raw["generation"] and maps[0]["scene"]==config["scene"] and maps[0]["occupied"]>0
    released = releases["released"] and releases["last"]["jobs"]==len(jobs) and states["after"]["accel_used_slots"]==states["before"]["accel_used_slots"]==0
    comparison=None
    order=read(trial.parent/"D2-opt2-integration"/"batch-control-order.json")
    if order.get("directory")==trial.name:
        baseline_dir=trial.parent/order["baseline"]
        idle_jobs=read(baseline_dir/"worker-during-transport.json")
        idle_raw=read(baseline_dir/"result.json")["loads"]["idle"]["rounds"][0]
        if [j["task"] for j in idle_jobs]==[j["task"] for j in fg] and len(idle_raw["steps"])==len(raw["steps"]):
            def pre_callback_ms(j):
                return (j["callback_start_ns"]-j["submitted_ns"])/1e6
            def elapsed(s):
                return (s["terminal_observed_monotonic_ns"]-s["submit_monotonic_ns"])/1e9
            comparison=dict(baseline=baseline_dir.name,
                            time_difference_s=raw["wct_s"]-idle_raw["wct_s"],
                            baseline_submit_to_callback_ms=sum(pre_callback_ms(j) for j in idle_jobs),
                            loaded_submit_to_callback_ms=sum(pre_callback_ms(j) for j in fg),
                            per_skill_difference_s=[elapsed(b)-elapsed(a) for a,b in zip(idle_raw["steps"],raw["steps"])],
                            observed_background_cpu_s_lower_bound=sum(x["inside_cpu_s"] for x in activity))
    return dict(verified=bool(traces_ok and map_ok and replay_ok and counts_ok and released and priority and len(fg)>=4 and
                              len(activity)==4 and all(len(a["inside_threads"])==2 and a["unique_workers"]==2 for a in activity)),
                strict_s4=False,formal=False,trial=trial.name,background_jobs=len(jobs),background_paths=sum(j.get("paths",0) for j in jobs),
                foreground_jobs=len(fg),producing_threads=sorted(workers),queued_batches=sum("first_queued_ns" in j for j in jobs),
                admission_denied=len(rejected),rejected_submissions_verified=retries_ok,
                kernel_deltas=deltas,accounted=counts_ok,ordered_single_reporter=ordered,healthy_records=traces_ok,matched_scene=map_ok,drained=released,route_replay_verified=replay_ok,route_replay=replay,
                first_map=maps[0] if maps else None,foreground_precedence=priority,steps=activity,matched_timing=comparison)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    data=audit(args.trial)
    if args.save:
        dest=args.trial/"batch-interval-audit.json"
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2)+"\n")
        tmp.replace(dest)
    print(json.dumps(data))
