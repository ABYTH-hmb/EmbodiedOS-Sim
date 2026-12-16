"""Run the two-box original-prompt S4 chain with one guest, Pilot, scene and set of pressure producers."""
from contextlib import ExitStack
from datetime import datetime
import json
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from audit_native_s4_live import lines, workflow_load_windows
from common import SemanticClient
from formal_design_s3_idle import approval_audit, complete_executions, motion_audit, same_guest, snapshot
from native_design_prompt_idle import measure_box, read, save
from release_native_trial import release_native_trial
from s4_buffer_host import BatchPlanning, BufferPressure, CpuContention
from s4_studio_browser import StudioBrowser


def pressure_streams(root):
    result={}
    for name, phase in (("buffer","holding"),("planning","working"),("cpu","working"),("browser",None)):
        src=root/("background-"+name)/"samples.jsonl"
        rows=[]
        with src.open("rb") as stream:
            for line in stream:
                if not line.endswith(b"\n"):  # The live logger may still be writing its last sample.
                    continue
                item=json.loads(line)
                if phase is None or item.get("phase")==phase:
                    rows.append(item)
        result[name]=rows
    return result


def map_check(root, endpoint, generation):
    bg=root/"background-planning"
    with (bg/"samples.jsonl").open() as stream:
        source=next(r for r in map(json.loads,stream) if r.get("phase")=="map")
    sdk=Path.home()/".local/share/semantic/releases/0.1.0-musl.3/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python"
    observed=json.loads(subprocess.check_output([str(sdk),"scripts/bench/read_s4_planner_map.py",endpoint,str(bg/"input.json"),str(generation)]))
    ok=all(source[k]==observed[k] for k in ("grid_digest","origin","width","height","resolution_m","occupied"))
    return dict(generation=generation,background_map_generation=source["generation"],observed=observed,
                verified=ok and observed["sdk_sha256"]==source["sdk_sha256"]["RuntimeSceneNavigationMapSource"])


def audit_box(root,box,result,generation):
    rd=box/"transport/round-01"
    raw=read(rd/"result.json").get("s3_live_ai",{})
    steps=[s for t in raw.get("tasks",[]) for s in t.get("subtasks",[]) if s.get("execution_id")]
    polls=lines(rd/"active-observations.jsonl") if (rd/"active-observations.jsonl").is_file() else []
    windows=workflow_load_windows(steps,polls,result.get("workflow"),pressure_streams(root))
    motion=motion_audit(root,box,result)
    gates=read(box/"gate-window.json")
    jobs=read(box/"accel-window.json")
    commits=lines(root/"clearance-commit-receipts.jsonl") if (root/"clearance-commit-receipts.jsonl").is_file() else []
    dispatches=[r for r in read(box/"grasp-dispatch-window.json") if r.get("allowed")]
    allowed={r["reference"] for r in gates if r.get("boundary")=="motion" and r.get("allowed") and r.get("runtime_ack")}
    arm_ok=bool(dispatches) and all(
        r.get("revalidated") and r.get("recovery_hold_confirmed") and
        all(0<=r[k]<=1_500_000_000 for k in ("new_final_age_upper_ns","safety_final_age_upper_ns")) and
        len([x for x in commits if x.get("accepted") and x.get("scene") in result["scene_ids"] and x["generation"]==generation and
             x["command"]==r["command"] and x["reused_tcp"] and all(0<=x["arrival_ns"]-a<=1_500_000_000 for a in x["capture_ns"])])==1
        for r in dispatches)
    gate_ok=bool(gates) and all((not r.get("buffer_handle") or r.get("buffer_released")) and
        (r["allowed"] and r["age_upper_ns"]<=1_500_000_000 or not r["allowed"] and r.get("hold_confirmed") and r["reference"] not in allowed)
        for r in gates)
    submitted=read(rd/"s3-submitted.json").get("monotonic_ns",0)
    ready=[read(root/("background-"+name)/"start.json")["first_qualified"]["host_received_ns"] for name in ("buffer","planning","cpu")]
    ready.append(read(root/"background-browser/start.json")["host_received_ns"])
    checks=dict(qualification=result["passed"],model_approval=approval_audit(box,result),all_pressure_before_input=max(ready)<=submitted,
                motion=motion["verified"] and set(motion["commands"])==allowed,gate=gate_ok,clearance=arm_ok,
                foreground_tasks={r["task"] for r in jobs}=={"PlanRoute","GenerateCandidates","MoveToPosture"} and
                                 all(r["callback_cpu_ns"]>0 and r["reaped"] for r in jobs),
                loads_in_each_action=len(windows)==4 and all(v["verified"] for v in windows),route_metric=result.get("spl") is not None)
    return dict(checks=checks,verified=all(checks.values()),windows=windows,motion=motion)


def audit_rejection(root,rows):
    commits=lines(root/"clearance-commit-receipts.jsonl") if (root/"clearance-commit-receipts.jsonl").exists() else []
    host=lines(root/"host-command-receipts.jsonl") if (root/"host-command-receipts.jsonl").exists() else []
    rejected=[c for c in commits if not c.get("accepted")]
    reviews=[]
    for c in rejected:
        box=next((root/f"box-{i:02}" for i,row in enumerate(rows,1) if c["generation"] in row["generations"]),None)
        if not box:
            reviews.append(dict(command=c["command"],verified=False))
            continue
        decisions=[e for e in read(box/"gate-window.json") if e.get("reference")==c["command"] and e.get("boundary")=="motion"]
        events=lines(box/"ability-invocations.jsonl")
        actions=[r for r in events if r.get("invocation_id")+":command"==c["command"] and r["event"]=="action.terminal"]
        decision=decisions[0] if len(decisions)==1 else {}
        action=actions[0] if len(actions)==1 else {}
        later=[v for v in events if action and v["execution"]==action["execution"] and v["sequence"]>action["sequence"]]
        follow=[v for v in later if v["ability_task"]=="MoveEndEffector" and v.get("status")=="succeeded"]
        checks=dict(before_submit=(c.get("reason")=="expired_before_submit" and c.get("submitted") is False
                             and any(c["checked_ns"]-t>1_500_000_000 for t in c["capture_ns"])),
                    unexecuted=not any(x["command"]==c["command"] for x in host),
                    negative_receipt=bool(decision.get("runtime_rejected") and decision.get("guest_allowed")
                        and decision.get("submitted") is False and decision.get("hold_confirmed")
                        and decision.get("host_checked_ns")==c.get("checked_ns")),
                    terminal=action.get("status")=="failed" and action.get("error_code")=="VISION_REJECTED",
                    recovered=bool(follow and any(v["ability_task"]=="LocateObject" and v.get("status")=="succeeded"
                                                  and v["sequence"]<follow[0]["sequence"] for v in later)))
        reviews.append(dict(verified=all(checks.values()),command=c["command"],checks=checks,
                            action=action,following=follow[0] if follow else None))
    return dict(verified=all(r["verified"] for r in reviews),injected=sum(x.get("injected_ms")==1600 for x in commits),rejected=reviews)


def run(work,guest):
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    cfg=read(guest/"continue-run.json")
    root=work.parent/cfg["stage"]
    formal_carry=root.name.startswith("D2-formal-design-chain-s4-") and (work/"matched-s4-carry-v1.json").is_file()
    measurement=formal_carry or root.name.startswith(("D2-qual-expiry-","D2-qual-carry-"))
    if measurement:
        item=read(work/"ce-validation/jobs"/(root.name+".json"))
        assert item["formal"]==formal_carry and item["directory"]==root.name and item["kind"] in ("expiry","carry")
        if formal_carry:
            from run_matched_s4_carry import check
            assert check(work,item)
        assert item["boxes"]==(1 if item["kind"]=="expiry" else 2)
    else:
        item,=[r for r in read(work/"design-s4-chain-order.json")["runs"] if r["directory"]==root.name]
    diagnostic=item.get("kind")=="expiry"
    start=read(root/"formal-start.json")
    result=dict(item,passed=False,submitted=False,rounds=[])
    try:
        assert item["seed_image"]==read(root/"seed-storage.json")["top_sha256"] and start["kernel"]==item["kernel"]
        assert start["resources"]==item["resources"] and start["load"]=="S4" and cfg["clearance_revision"]=="placement-worker"
        assert ("periodic-control-accounting" in cfg["mechanisms"])==(item["group"]=="Opt1+Opt2")
        assert all(read(work.parent/n).get("passed") for n in item["prerequisites"])
        base=work.parent/item["matched_s4"]
        assert read(base/"s4-overlap.json")["strict_s4_verified"]
        parent_hash=read(base/"seed-storage.json")["top_sha256"]
        if measurement:
            storage=read(root/"seed-storage.json")
            assert storage["reconcile"] and storage["parent_sha256"]==parent_hash==item["baseline_seed"]
            assert read(root/"runtime-clearance-version.json")["reconcile_expiry"]==storage["runtime_patch_sha"]
            assert storage["original_solver_sha256"]==read(base/"seed-storage.json")["original_solver_sha256"]
            assert storage.get("reobserve")==item.get("reobserve")
            assert bool(storage.get("release_depth"))==bool(item.get("release_depth"))
            if item.get("release_depth"):
                assert storage["release_depth_patch_sha"]==item["release_depth_patch_sha"]
            assert bool(storage.get("close_depth"))==bool(item.get("close_depth"))
            if item.get("close_depth"):
                assert storage["close_depth_patch_sha"]==item["close_depth_patch_sha"]
                assert "managed_gate" in storage["measurement_modules"]
        else:
            assert parent_hash==item["seed_image"]
        endpoint="http://127.0.0.1:"+str(cfg["physics_port"])
        client=SemanticClient("http://127.0.0.1:"+str(cfg["port"]),endpoint,"admin",(guest/"admin-password").read_text().strip(),target="starry")
        client.login()
        client.instance_id=start["scene"]
        first=snapshot(guest,root,start)
        before=client.get_embodied_status()["counters"]
        assert before["accel_used_slots"]==before["registered"]==0
        save(root/"chain-before.json",dict(identity=first,counters=before))
        generation=client.reset_scene()
        assert generation==first["platform"]["generation"]+1
        snap=client.get_mujoco_snapshot()
        assert snap["generation"]==generation
        activation=threading.Event()
        owners=[BufferPressure(guest,root,reuse_pending=True),
                BatchPlanning(guest,root,snap,start["scene"],client.robot_id,read(base/"fixed-result.json"),24),
                CpuContention(guest,root)]
        with ExitStack() as loads:
            for owner in owners:
                owner.activation=activation
                loads.enter_context(owner)
            loads.enter_context(StudioBrowser(client,cfg["port"],root,start["scene"]))
            begin=time.monotonic_ns()
            save(root/"pressure-activation.json",dict(activated_host_ns=begin,scene=start["scene"],generation=generation))
            activation.set()
            for owner in owners:
                owner.wait_ready(begin/1e9+60)
            for index in range(1,item["boxes"]+1):
                box=root/f"box-{index:02}"
                box.mkdir()
                if index==2:
                    assert client.get_mujoco_snapshot()["generation"]==generation and not client.get_device().get("current_execution_id")
                    previous=generation
                    generation=client.reset_scene()
                    assert generation==previous+1
                current=snapshot(guest,root,start)
                save(box/"identity-before.json",current)
                assert same_guest(first,current) and current["platform"]["generation"]==generation
                grid=map_check(root,endpoint,generation)
                save(box/"background-map-check.json",grid)
                assert grid["verified"]
                row=measure_box(work,guest,root,box,dict(item,box=index),prepared_generation=generation)
                result["submitted"] |= row.get("submitted",False)
                result["rounds"].append(row)
                recovery=read(box/"transport/round-01/scene-recovery.json") if (box/"transport/round-01/scene-recovery.json").is_file() else {}
                if measurement and recovery.get("retired_scene")==start["scene"]:
                    row.update(uninterrupted=False,scene_retired=True,
                               workflow_observation=read(box/"transport/round-01/result.json")["s3_live_ai"]["status"])
                else:
                    after=snapshot(guest,root,start)
                    save(box/"identity-after.json",after)
                    row["uninterrupted"]=same_guest(first,after) and after["platform"]["generation"]==generation
                evidence=audit_box(root,box,row,generation)
                if item.get("close_depth"):
                    # Match each accepted jaw to its own post-request frame and actual submission.
                    jaws=[r for r in read(box/"gate-window.json") if r["task"]=="CloseUntilContact" and r["boundary"]=="motion"]
                    host=lines(root/"host-command-receipts.jsonl") if (root/"host-command-receipts.jsonl").exists() else []
                    def matched(r):
                        return [j for j in host if j["scene"]==r["scene"] and j["generation"]==generation and j["command"]==r["reference"]]
                    def audit_jaws(jaws):
                        return bool(jaws and any(r["allowed"] for r in jaws) and all(
                            r.get("post_request_motion") and r.get("buffer_released") and r["generation"]==generation
                        and 0<r["host_request_ns"]<=r["host_capture_ns"]<=r["host_serve_ns"] and
                        ((r["allowed"] and r.get("runtime_ack") and 0<=r["age_upper_ns"]<=1_500_000_000 and
                          len(matched(r))==1 and 0<=matched(r)[0]["received_ns"]-r["host_capture_ns"]<=1_500_000_000)
                         or (not r["allowed"] and r.get("hold_confirmed") and not matched(r))) for r in jaws))
                    evidence["checks"]["fresh_closure"]=audit_jaws(jaws)
                    if item.get("release_depth"):
                        opening=[r for r in read(box/"gate-window.json") if r["task"]=="Release" and r["boundary"]=="motion"]
                        evidence["checks"]["fresh_release"]=audit_jaws(opening)
                    evidence["verified"]=all(evidence["checks"].values())
                save(box/"s4-box-audit.json",evidence)
                row["verified"]=row["uninterrupted"] and evidence["verified"]
                if not row["verified"]:
                    break
        counters=client.get_embodied_status()["counters"]
        save(root/"chain-after.json",counters)
        rows=result["rounds"]
        end={n:read(root/("background-"+n)/"end.json") for n in ("buffer","cpu","planning","browser")}
        bg=end["planning"]["last"]["jobs"]
        fg=sum(r.get("counts",{}).get("workers",0) for r in rows)
        counts={k:counters[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
        held=end["buffer"]["last"]
        browser=end["browser"]
        begin_browser=read(root/"background-browser/start.json")
        observations=[begin_browser,*pressure_streams(root)["browser"],browser]
        power=read(root/"background-browser/host-power-event.json")
        ident=read(root/"background-browser/identity.json")["identity"]
        native_browser=(ident["edgePid"]>0 and "Edg/" in ident["userAgent"] and ident["targetId"] and ident["scripts"]>0
                        and ident["origin"].startswith("http://127.0.0.1:"))
        browser_ok=(native_browser and power["verified"] and power["uninterrupted"] and browser["closed"] and browser["process_exit"]==0
                  and browser["sample"]["glb"]-begin_browser["sample"]["glb"]>=2
                  and not browser.get("sampling_error") and not browser["sample"]["errors"] and all(
                      prev["host_received_ns"]<nxt["host_request_ns"] and prev["sample"]["pageMs"]<nxt["sample"]["pageMs"] and
                      0<(nxt["host_received_ns"]-prev["host_received_ns"])/1e9<=25.4 for prev,nxt in zip(observations,observations[1:])))
        frame_imports=sum(len(read(root/f"box-{i:02}"/"vision-window.json"))+
                      sum(bool(r.get("buffer_handle")) for r in read(root/f"box-{i:02}"/"gate-window.json")) for i in range(1,len(rows)+1))
        rejects=sum(counters[k]-before[k] for k in ("buffer_reject_owner","buffer_quota_rejects","buffer_reject_capacity"))
        checks=dict(two_verified_boxes=len(rows)==2 and all(r.get("verified") for r in rows),
                    separate_inputs=len({r.get("conversation") for r in rows})==len({r.get("workflow") for r in rows})==2,
                    eight_executions=complete_executions(rows,2),
                    drained=all(end[n]["released"] for n in ("planning","cpu","buffer")),
                    continuous_browser=browser_ok,accel=bg>0 and all(v==fg+bg for v in counts.values()) and counters["accel_used_slots"]==0,
                    buffer=held["acquired"]==held["released"]==len(set(held["closed"]))
                           and set(held["handles"])==set(held["closed"]) and held["held_bytes"]==0 and held["edquot"]==rejects>0
                           and counters["buffer_imported_objects"]-before["buffer_imported_objects"]==frame_imports+held["acquired"]
                           and all(counters[k]==before[k] for k in ("buffer_objects","buffer_closing_objects","buffer_used_background")))
        if measurement:
            evidence=audit_rejection(root,rows)
            save(root/"rejection-proof.json",evidence)
            checks["host_reconciliation"]=evidence["verified"]
            if diagnostic:
                # One injected diagnostic is not a two-box qualification.
                checks={k:v for k,v in checks.items() if k not in ("two_verified_boxes","separate_inputs","eight_executions")}
                checks.update(recovery_box=len(rows)==1 and rows[0].get("verified") and complete_executions(rows,1),
                              injected_once=evidence["injected"]==1)
            else:
                checks["no_injection"]=not evidence["injected"]
        result.update(checks=checks,passed=all(checks.values()),foreground=fg,background=bg,kernel_counts=counts,
                      consecutive_subgoals=sum(r.get("completed_prefix",0) for r in rows),browser_totals=browser["sample"])
    except Exception as error:
        result.update(error=type(error).__name__,frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(error.__traceback__)])
    finally:
        rows=result["rounds"]
        result["completed_workflows"]=sum(r.get("terminal")=="completed" for r in rows)
        result["physical_successes"]=sum(bool(r.get("physical_success")) for r in rows)
        result["achieved_subgoals"]=sum(r.get("achieved_subgoals",0) for r in rows)
        result["consecutive_subgoals"]=sum(r.get("completed_prefix",0) for r in rows)
        result["goal_completion"]=result["achieved_subgoals"]/(4*item["boxes"]) if result["submitted"] else None
        if result["submitted"]:
            full_paths=len(rows)==2 and all((r.get("ideal_route_m") or 0)>0 and (r.get("path_length_m") or 0)>0 for r in rows)
            result["chain_spl"]=0.0 if not result["passed"] else None
            if full_paths and result["passed"]:
                ideal=sum(r["ideal_route_m"] for r in rows)
                result["chain_spl"]=ideal/max(ideal,sum(r["path_length_m"] for r in rows))
        try:
            release_native_trial(work,guest,root)
        finally:
            save(root/"design-s4-chain.json",result)
            if measurement:
                save(root/"measurement.json",result)
            if result["formal"] and result["submitted"]:
                from dispatch_s4_design_chain import register
                register(work,root)
    return result["passed"]


if __name__=="__main__":
    w,g=map(Path,sys.argv[1:])
    raise SystemExit(0 if run(w.resolve(),g.resolve()) else 1)
