"""Submit five independent pairs of back-to-back original design S3 tasks in one platform lifetime."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from advance import prompt,cred
from settling import calculate
from pair_identity import identity, same_platform
p=argparse.ArgumentParser()
p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path);p.add_argument("--tag",required=True)
p.add_argument("--load",choices=["idle","s4"],required=True);p.add_argument("--pairs",type=int,default=5)
a=p.parse_args()
assert bool(a.guest)!=bool(a.linux)
work=Path(__file__).parent;opt,directory=("--guest",a.guest) if a.guest else ("--linux",a.linux)
dest=Path("build/bench")/a.tag;dest.mkdir(exist_ok=True,parents=True);pairs=[]
formal_tags={"D2-fair-formal-pairs-idle":"D2-fair-formal","D2-opt1-formal-pairs-idle":"D2-opt1-formal","L0-S3-pairs-idle":"L0-formal"}
if a.tag=="D2-opt1-formal-pairs-idle" and a.load=="idle":
    missing=[Path("build/bench/D2-opt1-formal/exp_b")/f"s4-{i:02}" for i in range(1,11)]
    if any((trial/"driver-1.log").exists() and not (trial/"result.json").exists() for trial in missing):
        from matrix import run_log
        run_log("Opt1-fixed-strong-recovery",work/"recover_fixed_s4.py",a.guest)
if a.load=="idle" and a.tag in formal_tags:
    out=Path("build/bench")/formal_tags[a.tag]/"exp_d_resident_direct"
    if not out.exists():
        command=([sys.executable,"-Bu",str(work/"guest_framework.py"),str(directory),str(out),"--resident"]
                 if a.guest else [sys.executable,"-Bu",str(work/"resident_direct.py"),"--linux",str(directory),"--out",str(out)])
        run=subprocess.run(command)
        print("Mixed workload with the full resident interference returned",run.returncode,flush=True)
if a.load=="idle" and a.tag=="D2-opt1-formal-pairs-idle":
    ablations=Path("build/bench/D2-Opt1-real-ablation-probe-r2")
    first=ablations.with_name("D2-Opt1-real-ablation-probe")/"result.json"
    if first.is_file() and not json.loads(first.read_text()).get("cases") and not ablations.exists():
        from matrix import run_log, phase
        try:
            run_log("Opt1-control-ablation-retry", work/"ablation_probe.py", a.guest, ablations)
        except (RuntimeError,subprocess.SubprocessError):
            phase("Opt1-control-ablation-retry-needs-review")
        sys.path.insert(0,"scripts/bench")
        import common
        cfg=json.loads((directory/"continue-run.json").read_text())
        client=common.SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:8036","admin",
                                     (directory/"admin-password").read_text().strip(),target="starry")
        client.login()
        status=client.get_embodied_status()
        if not status.get("available") or status["counters"]["ablation"]!=0:
            raise RuntimeError("Default firmware policy was not verified after the isolated ablation repeat")
if a.load=="idle" and a.tag in {"D2-opt1-formal-pairs-idle","L0-S3-pairs-idle"}:
    from single_wrist import run as run_single_wrist
    run_single_wrist(a.guest,directory,formal_tags[a.tag])
for pair in range(1,a.pairs+1):
    name=f"{a.tag}/pair-{pair:02}"
    out=Path("build/bench")/name
    cmd=[sys.executable,"-Bu",str(work/"chain.py"),opt,str(directory),"--tag",name,"--prompt",prompt,"--rounds","2","--credential-file",str(cred)]
    if a.load=="s4":
        load_dir=dest/f"background-{pair:02}"
        cmd=[sys.executable,"-Bu",str(work/"with_load.py"),opt,str(directory),"--out",str(load_dir),"--",*cmd]
    if a.linux:
        from native_memory_boundary import recycle
        from stock_boundary import apply_pending
        if apply_pending(directory):
            import common
            c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(directory/"admin-password").read_text().strip(),target="linux")
            c.ensure_ready()
        recycle(directory,f"{a.tag}-before-pair-{pair:02}")
    before=identity(a.guest,directory)
    rc=subprocess.run(cmd).returncode
    first_boundary_after = None
    second_boundary_before = None
    continuation_load = None
    continued_after_guard = False
    marker=directory/"pending-benchmark-boundary.json"
    if a.linux and rc and marker.is_file() and (out/"round-01/result.json").is_file() and not (out/"round-02").exists():
        # Close the scheduled pair with a genuine second submission. Its interruption
        # remains a failure of the same-platform paired criterion.
        first_boundary_after=identity(None,directory)
        from stock_boundary import apply_pending
        apply_pending(directory)
        import common
        fresh=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(directory/"admin-password").read_text().strip(),target="linux")
        fresh.ensure_ready()
        second_boundary_before=identity(None,directory)
        continuation=[sys.executable,"-Bu",str(work/"chain.py"),"--linux",str(directory),"--tag",name,
                      "--prompt",prompt,"--start-round","2","--rounds","1","--credential-file",str(cred)]
        if a.load=="s4":
            continuation_load=dest/f"background-{pair:02}-second-platform"
            continuation=[sys.executable,"-Bu",str(work/"with_load.py"),"--linux",str(directory),"--out",str(continuation_load),"--",*continuation]
        continued_after_guard=True
        rc=subprocess.run(continuation).returncode
    after=identity(a.guest,directory)
    rows=[]
    for f in sorted(out.glob("round-*/result.json")):
        s=json.loads(f.read_text())["s3_live_ai"];physical=s.get("physical") or {}
        steps=[v["status"] for task in s.get("tasks",[]) for v in task.get("subtasks",[])]
        xy=physical.get("end_place_err_xy_mm");lift=physical.get("max_tote_lift_m")
        good=(s["status"]=="completed" and steps==["completed"]*4 and xy is not None and xy<=5 and lift is not None and lift>=.08 and physical.get("end_grippers_released"))
        trace=f.parent/"s3-trajectory.jsonl"
        steady=calculate(trace) if trace.is_file() else None
        good=good and steady and steady["released_for_at_least_1s"] and steady["lifted_dual_contact_at_least_1s"]
        rows.append(dict(submitted=s.get("prompt_submitted",bool(s.get("conversation_id"))),held_s=steady["lifted_dual_contact_s"] if steady else None,settled_s=steady["settled_observed_s"] if steady else None,status=s["status"],workflow_id=s.get("workflow_id"),steps=steps,strict_success=bool(good),xy_mm=xy,lift_m=lift,e2e_s=s.get("e2e_wct_s")))
    prefix=0
    for row in rows:
        for st in row["steps"]:
            if st!="completed":break
            prefix+=1
        if not row["strict_success"]:
            if row["steps"]==["completed"]*4:prefix-=1
            break
    background={}
    if a.load=="s4" and (load_dir/"result.json").is_file():
        background=json.loads((load_dir/"result.json").read_text())
    terminal_files=[out/f"round-{i:02}/platform-at-terminal.json" for i in (1,2)]
    terminal_ids=[json.loads(f.read_text()) for f in terminal_files if f.is_file()]
    same_until_last_measurement=(len(terminal_ids)==2 and all(same_platform(before,observed) for observed in terminal_ids)
                                 and not (out/"round-01/scene-recovery.json").exists())
    after_cleanup=same_platform(before,after) and not any(out.glob("round-*/scene-recovery.json"))
    uninterrupted=same_until_last_measurement or after_cleanup
    valid_load=a.load=="idle" or (background.get("parallel_activity_observed") and background.get("last_heartbeat_age_s",1e6)<30)
    if continuation_load is not None:
        second_evidence=continuation_load/"result.json"
        second=json.loads(second_evidence.read_text()) if second_evidence.is_file() else {}
        valid_load=valid_load and second.get("parallel_activity_observed") and second.get("last_heartbeat_age_s",1e6)<30
    pairs.append(dict(pair=pair,identity_before=before,identity_after=after,rounds=rows,completed_prefix=prefix,
                      uninterrupted=uninterrupted and not continued_after_guard,load_verified=bool(valid_load),returncode=rc,
                      continued_on_new_platform=continued_after_guard,identity_after_guard=first_boundary_after,
                      identities_at_measured_end=terminal_ids,continuity_before_cleanup=same_until_last_measurement,
                      identity_before_second_platform=second_boundary_before,
                      second_platform_load_receipt=str(continuation_load/"result.json") if continuation_load else None))
    (dest/"result.json").write_text(json.dumps(dict(planned_pairs=a.pairs,load=a.load,pairs=pairs),indent=2))
    if a.tag.startswith(("L0-S3-pairs-","D2-fair-formal-pairs-","D2-opt1-formal-pairs-")):
        refresh=subprocess.run([sys.executable,str(work/"formal_report.py")])
        if refresh.returncode:print("Report refresh requires review",flush=True)
    if rc and not (a.linux and (directory/"pending-benchmark-boundary.json").is_file()):
        break
