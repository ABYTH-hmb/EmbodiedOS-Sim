"""Summarize recorded formal trials with explicit denominators, physical thresholds and sampling windows."""
from pathlib import Path
import json,statistics,sys
from fixed_verdict import audit
def med(values):return statistics.median(values) if values else None
def read(p):return json.loads(p.read_text())
def p99(values):
    if not values:return None
    v=sorted(values);x=.99*(len(v)-1);i=int(x)
    return v[i]+(x-i)*(v[min(i+1,len(v)-1)]-v[i])
def verified_background(trial):
    for path in trial.parent.glob(trial.name+"-background*/result.json"):
        bg=read(path)
        if bg.get("returncode")==0 and bg.get("parallel_activity_observed") and bg.get("last_heartbeat_age_s",1e6)<30:
            return True
    return False
for name in sys.argv[1:]:
    base=Path("build/bench")/name
    if not base.is_dir():continue
    summary={}
    for load in ["idle","s4"]:
        data=[]
        for p in sorted((base/"exp_b").glob(load+"-*/result.json")):
            if not p.parent.name.rsplit("-",1)[-1].isdigit():continue
            if load=="s4" and not verified_background(p.parent):continue
            conditions=read(p)["loads"]
            rec=conditions.get(load,conditions.get("idle"))["rounds"][0]
            receipt=audit(p)
            steady=receipt["physical"] if receipt else None
            good=bool(receipt and receipt["strict_pass"])
            data.append(dict(success=good,tasks=rec["gc_stage"],elapsed=rec["wct_s"],xy=rec["place_error_mm"],lift=rec["lift_height_mm"],spl=rec["spl"] if good else 0,stable_s=steady["settled_observed_s"] if steady else None,held_s=steady["lifted_dual_contact_s"] if steady else None,ref=str(p)))
        if data:
            completed=[r for r in data if r["tasks"]==4 and r["xy"] is not None]
            xy=[r["xy"] for r in completed]
            summary.setdefault("B",{})[load]=dict(
                n=len(data), planned=10, strict_success=sum(r["success"] for r in data),
                gc=sum(r["tasks"] for r in data)/(len(data)*4), mean_spl=statistics.mean(r["spl"] for r in data),
                median_wct_s=med([r["elapsed"] for r in data]), n_completed=len(completed),
                completed_median_wct_s=med([r["elapsed"] for r in completed]), median_xy_mm=med(xy),
                max_completed_xy_mm=max(xy,default=None), completed_xy_std_mm=statistics.stdev(xy) if len(xy)>1 else None,
                trials=data)
            times={}
            for trial in data:
                row=read(Path(trial["ref"]))["loads"]["idle"]["rounds"][0]
                for step in row["steps"]:
                    if step["status"]=="completed" and step.get("elapsed_s") is not None:
                        times.setdefault(step["id"],[]).append(step["elapsed_s"])
            summary["B"][load]["completed_step_times"]={stage:dict(n=len(v),p50_s=med(v),p99_s=p99(v)) for stage,v in times.items()}
        for phase in ["source-navigation","carry-navigation"]:
            segments=[]
            for trial in data:
                path=Path(trial["ref"]).with_name("navigation-windows.json")
                if path.exists():
                    segments.extend(z for z in read(path) if z["phase"]==phase and z["status"]=="completed")
            if segments:
                key=summary.setdefault("E_navigation",{}).setdefault(load,{})
                key[phase]=dict(n=len(segments),wall_p50_s=med([z["submit_to_terminal_s"] for z in segments]),
                    endpoint_p50_mm=med([z["endpoint_xy_mm"] for z in segments]),
                    jerk_p50=med([z["rms_jerk_mps3"] for z in segments if z["rms_jerk_mps3"] is not None]),
                    contact_fraction_p50=med([z["two_contact_fraction"] for z in segments]),
                    max_gap_ms=max(z["max_gap_ms"] or 0 for z in segments))
        suffix="" if load=="idle" else "_resident"
        p=base/("exp_a"+suffix)/"result.json"
        if p.is_file() and (load=="idle" or verified_background(p.parent)):
            j=read(p);cases=j["s1_abilities"]["idle"]["cases"];nav=j["s2_skill_nav"]["idle"]
            summary.setdefault("A",{})[load]=dict(abilities={k:dict(ok=v["ok_count"],n=v["iters"],p50_s=v["summary_s"].get("p50"),p99_s=v["summary_s"].get("p99")) for k,v in cases.items()},nav_ok=nav["ok_count"],nav_n=nav["iters"],first_motion_s=nav["ttfm_s"],submit_to_terminal_s=nav["t_local_s"])
        p=base/("exp_a_supplement"+suffix)/"result.json"
        if p.is_file() and (load=="idle" or verified_background(p.parent)):
            rs=read(p)["loads"].get("idle",[]);names=sorted({r["task"] for r in rs})
            summary.setdefault("A_extra",{})[load]={t:dict(n=sum(r["task"]==t for r in rs),ok=sum(r["task"]==t and r["status"] in {"completed","succeeded"} for r in rs),
                 p50_s=med([r["elapsed_s"] for r in rs if r["task"]==t and r["status"] in {"succeeded","completed"}]),
                 p99_s=p99([r["elapsed_s"] for r in rs if r["task"]==t and r["status"] in {"succeeded","completed"}])) for t in names}
        p=base/("exp_e"+suffix)/"result.json"
        if p.is_file() and (load=="idle" or verified_background(p.parent)):
            v=read(p)["loads"]["idle"];r=v["rounds"];summary.setdefault("E",{})[load]=dict(n=len(r),ok=sum(t["nav_ok"] and t["set_opening_ok"] and t["move_posture_ok"] for t in r),nav_xy_mm=v["nav_error_mm"].get("p50"),rms_jerk_mps3=v["rms_jerk_mps3"].get("p50"))
        p=base/"exp_d/result.json"
        if p.is_file():
            d=read(p)["platform"][load];summary.setdefault("D",{})[load]=dict(n=d["total_calls"],ok=d["ok_calls"],on_time=sum(row["ok"] and not row["deadline_miss"] for row in d["samples"]),p99_ms=d["t_ability_ms"].get("p99"))
    for folder in ["exp_c","exp_c_resident_load"]:
        p=base/folder/"result.json"
        if not p.is_file():continue
        v=read(p);res={}
        for gate,m in v["freshness_gate"].items():
            rr=[r for r in m.get("samples",[]) if r.get("capture_status") in {"completed","succeeded"} and r.get("stale_drift_mm") is not None]
            res[gate]=dict(n=len(rr),aborted=m.get("aborted_count"),observed_stale_motion=sum(bool(r.get("execution_id")) and r["stale_drift_mm"]>1 for r in rr))
        bg_file=base/"exp_c_load_counters/result.json"
        bg=read(bg_file) if folder=="exp_c_resident_load" and bg_file.is_file() else {}
        load_verified=folder=="exp_c" or (bg.get("returncode")==0 and bg.get("parallel_activity_observed") and bg.get("last_heartbeat_age_s",1e6)<30)
        summary[folder]=dict(load_verified=bool(load_verified),vision_ok=v["vision_pipeline"]["ok_count"],vision_n=v["vision_pipeline"]["iters"],p2a=v["vision_pipeline"]["p2a_s"],gates=res)
    rs=[read(p) for p in sorted((base/"exp_f").glob("round-*/result.json"))]
    if rs:summary["F"]=dict(n=len(rs),motion_started=sum(bool(r["f1_safe_stop"].get("motion_started_before_stop")) for r in rs),slip_under_5=sum(bool(r["f1_safe_stop"].get("motion_started_before_stop")) and r["f1_safe_stop"].get("stopping_distance_mm",1e9)<5 for r in rs),
       duplicate_violations=sum(r["f2_idempotency"]["duplicate_violations"] for r in rs),illegal_rejected=sum(r["f3_invalid_contract"]["passed"] for r in rs))
    p=base/"exp_f/loaded-stop/hold-metrics.json"
    if p.exists():
        hits=read(p)
        source=read(base/"exp_f/loaded-stop/result.json")["rounds"]
        drifts=[r["first_sampled_hold_to_settle_xy_mm"] for r in hits if r["first_sampled_hold_to_settle_xy_mm"] is not None and r["hold_confirmed_by_skill"]]
        physical_drifts=[r["first_sampled_hold_to_settle_xy_mm"] for r in hits if r.get("first_sampled_hold_to_settle_xy_mm") is not None]
        physical_requests=[r["request_to_settle_mm"] for r in hits if r.get("request_to_settle_mm") is not None]
        summary["F_loaded"]=dict(n=len(source),measured=len(hits),injected=sum(bool(r.get("clock",{}).get("request_ns") and r.get("motion_started_before_stop")) for r in source),
            halt_confirmed=sum(r["hold_confirmed_by_skill"] for r in hits),strict=sum(r["strict_request_to_settle_pass"] for r in hits),
            median_request_slip_mm=med([r["request_to_settle_mm"] for r in hits if r["request_to_settle_mm"] is not None]),
            physical_drift_n=len(physical_drifts),physical_drift_max_mm=max(physical_drifts,default=None),
            physical_requests_n=len(physical_requests),physical_requests_under5=sum(x<5 for x in physical_requests),
            intervention_required=sum(any(o.get("requires_intervention") for o in r.get("stop_outcomes",[])) for r in source),
            hold_drift_n=len(drifts),posthold_under_5=sum(mm<5 for mm in drifts),max_sampled_hold_slip_mm=max(drifts,default=None))
    (base/"summary.json").write_text(json.dumps(summary,indent=2))
    print(name,list(summary))
