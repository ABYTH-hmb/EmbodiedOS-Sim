"""Correlate real S3 model, guest kernel, host physics and four load streams without advancing the scene."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from audit_full_s4 import common_activity


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def workflow_load_windows(steps,polls,workflow,streams):
    overlap=[]
    for step in steps:
        eid=step["execution_id"]
        running=[p for p in polls if p["workflow"]==workflow and any(
            s["execution_id"]==eid and s["status"]=="running" for s in p["subtasks"])]
        if len(running)<2:
            overlap.append(dict(execution=eid,verified=False,active_polls=len(running)))
            continue
        # Both host endpoints are deliberately inside the observed running interval.
        lower,upper=running[0]["receive_ns"],running[-1]["request_ns"]
        record=common_activity(dict(execution_id=eid,skill_name=step["skill_name"],submit_monotonic_ns=lower,
                               terminal_observed_monotonic_ns=upper),streams)
        record["active_polls"]=len(running)
        record["window_definition"]="after first running response, before last running request"
        overlap.append(record)
    return overlap


def evaluate(trial,work,raw,steps,receipts,events,box,spec,start,generation):
    rr=trial/"transport/round-01"
    polls=lines(rr/"active-observations.jsonl") if (rr/"active-observations.jsonl").exists() else []
    streams={}
    for name,phase in (("cpu","working"),("buffer","holding"),("planning","working"),("browser",None)):
        rows=lines(trial/("background-"+name)/"samples.jsonl")
        streams[name]=[r for r in rows if phase is None or r.get("phase")==phase]
    overlap=workflow_load_windows(steps,polls,box["workflow"],streams)
    bdir=trial/"background-browser"
    ident=read(bdir/"identity.json")["identity"]
    first,last=read(bdir/"start.json"),read(bdir/"end.json")
    chain=[first,*streams["browser"],last]
    totals=last.get("sample") or {}
    power=read(bdir/"host-power-event.json")
    submitted=read(rr/"s3-submitted.json") if (rr/"s3-submitted.json").exists() else {}
    threshold=read(trial/"pressure-activation.json")
    samples_ready=[read(trial/name/"start.json")["first_qualified"]["host_received_ns"] for name in threshold["armed_host_ns"]]
    ready=bool(samples_ready and min(samples_ready)>=threshold["activated_host_ns"] and max(samples_ready)<=
               submitted.get("monotonic_ns",-1) and first["host_received_ns"]<=submitted.get("monotonic_ns",-1)
               and threshold["generation"]==generation and threshold["scene"]==start["scene"])
    browser=bool(ident["edgePid"]>0 and "Edg/" in ident["userAgent"] and ident["targetId"] and ident["scripts"]>0
                 and ident["origin"].startswith("http://127.0.0.1:") and last.get("closed") and last.get("process_exit")==0
                 and not last.get("sampling_error") and not totals.get("errors") and totals["glb"]-first["sample"]["glb"]>=2
                 and power["verified"] and power["uninterrupted"] and all(0<=(b["host_received_ns"]-a["host_received_ns"])/1e9<=25.4
                 and a["host_received_ns"]<b["host_request_ns"] and a["sample"]["pageMs"]<b["sample"]["pageMs"]
                 for a,b in zip(chain,chain[1:])))
    stats=read(trial/"transport-mechanisms.json")
    before,after=stats["before"],stats["after"]
    owned={(e["invocation_id"],e["ability_task"]) for e in events}
    scene=start["scene"]
    actual=lines(trial/"host-command-receipts.jsonl") if (trial/"host-command-receipts.jsonl").exists() else []
    host=[r for r in actual if r["scene"]==scene and r["generation"]==generation]
    ids=[r["command"] for r in host]
    gates=receipts["gate"]
    motion=[r for r in gates if r["boundary"]=="motion"]
    admitted={r["reference"] for r in motion if r.get("runtime_ack") and r["allowed"]}
    gate_ok=bool(motion and len(ids)==len(set(ids)) and set(ids)==admitted and all(
        (r["invocation"],r["task"]) in owned and (not r.get("buffer_handle") or r.get("buffer_released"))
        and (r["allowed"] and r["age_upper_ns"]<=1_500_000_000 or not r["allowed"] and r.get("hold_confirmed") and
             r["reference"] not in admitted) for r in gates))
    vision=receipts["vision"]
    bg=read(trial/"background-buffer/end.json")
    imports=after["buffer_imported_objects"]-before["buffer_imported_objects"]
    # EDQUOT can be charged at three distinct limits in the native buffer ABI.
    rejection_deltas={k:after[k]-before[k] for k in
                      ("buffer_reject_owner","buffer_quota_rejects","buffer_reject_capacity")}
    release=bg["last"]
    all_closed=(release["acquired"]==release["released"]==len(set(release["closed"])) and
                set(release["handles"])==set(release["closed"]) and release["held_bytes"]==0)
    matched_rejections=(release["edquot"]>0 and all(v>=0 for v in rejection_deltas.values()) and
                        sum(rejection_deltas.values())==release["edquot"])
    img_ok=bool(vision and all(r["size"]>0 and r["scene"]==scene and r["generation"]==generation for r in vision)
                and {r["invocation"] for r in vision}=={i for i,t in owned if t=="CaptureRGBD"} and bg["released"]
                and imports==len(vision)+sum(bool(r.get("buffer_handle")) for r in gates)+bg["last"]["acquired"]
                and after["buffer_used_background"]==before["buffer_used_background"]
                and all(after[k]==before[k] for k in ("buffer_objects","buffer_closing_objects"))
                and matched_rejections and all_closed)
    jobs=receipts["accel"]
    tasks={"PlanRoute","GenerateCandidates","MoveToPosture"}
    background_jobs=read(trial/"background-planning/end.json")["last"]["jobs"]
    grants={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
    owned_queue={(i,t) for i,t in owned if t in tasks}
    seen_queue={(j["invocation"],j["task"]) for j in jobs}
    queue_ok=bool(all(v==len(jobs)+background_jobs for v in grants.values()) and seen_queue==owned_queue
                  and {j["task"] for j in jobs}==tasks and len({j["job"] for j in jobs})==len(jobs)
                  and all(j["terminal"]==3 and j["reaped"] and j["callback_cpu_ns"]>0 for j in jobs)
                  and any(j["task"]=="MoveToPosture" and j.get("command_id") in admitted for j in jobs)
                  and after["accel_used_slots"]==before["accel_used_slots"]==0)
    if spec["group"]=="Opt1+Opt2":
        proc=subprocess.run([sys.executable,str(work/"verify_control_periods.py"),str(trial),"--s4-natural"],capture_output=True)
        scheduler=proc.returncode==0 and read(trial/"control-period-verification.json")["verified"]
    else:
        scheduler=not receipts["scheduler"] and before["registered"]==after["registered"]==0
    arms=receipts["grasp-dispatch"]
    commits=lines(trial/"clearance-commit-receipts.jsonl") if (trial/"clearance-commit-receipts.jsonl").exists() else []
    pairs=[]
    for row in arms:
        if not row.get("allowed"):continue
        cmd=row["command"]
        accepted=[r for r in commits if r["command"]==cmd and r["accepted"] and r["scene"]==scene and r["generation"]==generation]
        g=[r for r in motion if r["reference"]==cmd and r.get("paired_depth") and r.get("runtime_ack")]
        ok=bool(cmd in admitted and len(accepted)==len(g)==1 and accepted[0]["reused_tcp"] and
                all(0<=accepted[0]["arrival_ns"]-t<=1_500_000_000 for t in accepted[0]["capture_ns"])
                and row.get("revalidated") and row.get("recovery_hold_confirmed") and
                all(0<=row[k]<=1_500_000_000 for k in ("new_final_age_upper_ns","safety_final_age_upper_ns")))
        pairs.append(dict(command=cmd,verified=ok))
    solver=receipts["ik-stop"]
    checks=dict(online_model=box["live_plan_verified"] and (box.get("model_calls") or 0)>0 and (box.get("tokens") or 0)>0,
                pinned_scene=box["scene_ids"]==[scene] and box["generations"]==[generation],
                loads_active_before_prompt=ready,continuous_native_studio=browser,overlap_each_skill=len(overlap)==4 and all(s["verified"] for s in overlap),
                camera_imports=img_ok,gate_and_real_motions=gate_ok,foreground_arbitration=queue_ok,group_scheduler=scheduler,
                clearance=bool(pairs and all(r["verified"] for r in pairs)),original_ik_budget=bool(solver and all(r["budget_s"]==3 for r in solver)),
                background_processes_drained=all(read(trial/("background-"+n)/"end.json")["released"] for n in ("buffer","planning","cpu")))
    return dict(verified=all(checks.values()),checks=checks,steps=overlap,clearances=pairs,physical_commands=len(ids),
                buffer_imports=imports,buffer_accounting=dict(rejections=rejection_deltas,
                observed_edquot=release["edquot"],closed=all_closed,vision_count=len(vision),gate_count=sum(bool(r.get("buffer_handle")) for r in gates),
                background_imports=release["acquired"]),queue_accounting=dict(kernel=grants,background_jobs=background_jobs,
                issued_foreground=len(owned_queue),jobs_foreground=len(jobs),all_issued_matched=seen_queue==owned_queue,
                required_tasks_missing=sorted(tasks-{j["task"] for j in jobs})),work_by_task=dict(Counter(j["task"] for j in jobs)),browser_totals=totals,
                solver_calls=len(solver),solver_stops=dict(Counter(r["stop_cause"] for r in solver)))
