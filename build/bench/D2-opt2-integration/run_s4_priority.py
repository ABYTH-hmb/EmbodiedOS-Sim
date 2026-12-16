"""Run a preregistered priority trial before a queued controller boots its guest."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime

work=Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_text())
def atomic(p,data):
    tmp=p.with_suffix(".priority.tmp")
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
    tmp.replace(p)
def stamp():
    return datetime.now().astimezone().isoformat()
def inherited_slot():
    pid=os.getpid()
    ancestors=set()
    while pid>1:
        ancestors.add(pid)
        pid=int(Path("/proc",str(pid),"stat").read_text().split(") ",1)[1].split()[1])
    owners={}
    for line in Path("/proc/locks").read_text().splitlines():
        parts=line.split()
        if len(parts)>=6 and parts[1:4]==["FLOCK","ADVISORY","WRITE"]:
            owners[parts[5]]=int(parts[4])
    ids=[]
    for name in ("formal-live-series.lock","formal-live.lock"):
        st=(work/name).stat()
        ids.append(owners.get("%02x:%02x:%d"%(os.major(st.st_dev),os.minor(st.st_dev),st.st_ino)))
    return ids[0] if ids[0]==ids[1] and ids[0] in ancestors else None
AUDITS={
    "audit_s2_inode":"s2-inode-audit.json",
    "audit_grasp_stream":"grasp-stream-audit.json",
    "audit_route_commit":"route-commit-audit.json",
    "audit_s2_locate_depth":"locate-depth-audit.json",
    "audit_retained_buffers":"buffer-interval-audit.json","audit_cpu_contention":"cpu-interval-audit.json",
    "audit_batch_planning":"batch-interval-audit.json","audit_studio_browser":"browser-interval-audit.json",
    "audit_fixed_dispatch":"fixed-dispatch-audit.json","audit_placement_timeline":"placement-timeline.json",
    "audit_full_s4":"s4-overlap.json","audit_hold_first":"hold-first-audit.json","audit_direct_frame":"direct-frame-audit.json","audit_paired_depth":"paired-depth-audit.json","audit_staged_clearance":"staged-clearance-audit.json","audit_post_request_motion":"post-request-motion-audit.json","audit_split_observation":"split-observation-audit.json","audit_placement_feedback":"placement-feedback-audit.json","audit_single_frame_commit":"single-frame-commit-audit.json",
}
def result_name(spec):
    if spec["option"]=="--s4-candidates-block":return "candidates-only-result.json"
    if spec["option"]=="--s4-capture-block":return "capture-only-result.json"
    if spec["option"]=="--s4-locate-block":return "locate-only-result.json"
    if spec["option"]=="--s4-state-block":return "state-only-result.json"
    if spec["option"]=="--s4-route-block":
        return "route-only-result.json"
    return "natural-result.json" if spec["option"]=="--s4-natural" else "fixed-result.json"

def register_formal(target,spec,state,tested):
    if not spec.get("formal") or not tested.get("submitted"):return
    if spec["option"] in ("--s4-route-block","--s4-state-block","--s4-locate-block","--s4-capture-block","--s4-candidates-block"):
        sys.path.insert(0,str(work.parents[2]/"scripts/bench"))
        from register_s4_route import register
        register(work,target,spec,state,tested)
        return
    row=dict(tested,passed=state["passed"],strict_s4_verified=state["passed"],
             physical_pass=tested["physical_pass"],audits=state["audits"],review_file="priority-verdict.json")
    natural=spec["option"]=="--s4-natural"
    receipt=target/"s4-formal-terminal.json"
    if receipt.is_file():assert read(receipt)==row
    else:atomic(receipt,row)
    if spec.get("report_series")=="design-supplement":
        assert natural and spec["input_condition"]=="design-verbatim"
        return
    matrix_path=work/"formal-matrix.json";matrix=read(matrix_path)
    cell,=[c for c in matrix["formal_cells"] if c["group"]==spec["group"] and c["case"]==("DeepSeek Flash 单箱" if natural else "固定四步")
           and c["experiment"]==("A" if natural else "A/B") and c["load"]=="S4"]
    prior=[r for r in cell["trials"] if r["group_round"]==spec["group_round"]]
    if prior:
        assert prior==[row]
        return
    cell["trials"].append(row)
    cell["attempted"]=len(cell["trials"])
    cell["passed"]=sum(r["passed"] for r in cell["trials"])
    cell["failed"]=cell["attempted"]-cell["passed"]
    cell["missing"]=cell["target"]-cell["attempted"]
    matrix["updated"]=stamp();atomic(matrix_path,matrix)

def run():
    order=work/"s4-priority-order.json"
    if not order.is_file():return
    with (work/"s4-priority.lock").open("a") as local:
        fcntl.flock(local,fcntl.LOCK_EX|fcntl.LOCK_NB)
        owner=inherited_slot()
        if not owner:return
        registered=read(order)["runs"]
        superseded={s["retry_of"] for s in registered if s.get("retry_of")}
        for spec in registered:
            target=work.parent/spec["directory"]
            if target.exists():
                verdict=target/"priority-verdict.json"
                if not verdict.is_file():return
                archived=read(verdict)
                name=result_name(spec)
                if spec.get("formal") and (target/name).is_file():
                    register_formal(target,spec,archived,read(target/name))
                if not archived["passed"] and target.name not in superseded:
                    sys.path.insert(0,str(work.parents[2]/"scripts/bench"))
                    from review_s4_pressure_gaps import reviewed
                    if not reviewed(work,spec):return
                continue
            for rel,key,expected in spec["prerequisites"]:
                p=work.parent/rel
                if (not p.is_file() and spec.get("clearance_repair") in ("paired-depth","staged-command","fresh-motion","split-observation","placement-feedback","placement-pose","single-frame-commit","compact-worker","placement-commit","placement-worker")
                        and p.name == "seal.json" and p.parent.parent == work/(spec["clearance_repair"]+"-repair")):
                    group = "joint" if spec["group"] == "Opt1+Opt2" else "independent"
                    assert p.parent.name == group
                    sys.path.insert(0,str(work.parent/"D2-hwaccel-verification"))
                    from run_live import qemu_pids
                    if list(qemu_pids()) or p.parent.exists():return
                    with (p.parent.parent / (group+"-stage.log")).open("x") as output:
                        stage = subprocess.run([sys.executable,"-Bu","scripts/bench/stage_hold_first_seed.py",group,
                                                "--revision",spec["clearance_repair"]],stdout=output,stderr=subprocess.STDOUT)
                    if stage.returncode:
                        atomic(p.parent.parent/(group+"-stage-failure.json"),dict(returncode=stage.returncode,observed=stamp()))
                        return
                if not p.is_file() or read(p).get(key)!=expected:return
            match=read(work/"matched-storage-state.json")
            pair=read(work.parent/match["trial"]/"paired-geometry-storage.json")
            assert pair["matched"] and spec["group"] in ("Opt2","Opt1+Opt2")
            joint=spec["group"]=="Opt1+Opt2"
            donor=Path("/tmp")/("eos-"+pair["joint" if joint else "independent"][3:])
            cmd=[sys.executable,"-Bu",str(work/"run_camera_clock.py"),str(spec["pair"]),spec["option"],
                 "--gate","--feedback","--reuse="+str(donor),"--attempt="+str(spec["attempt"])]
            if spec.get("formal") and spec["option"]=="--s4-full":cmd.append("--formal-s4-round")
            if spec.get("formal") and spec["option"]=="--s4-route-block":cmd.append("--formal-s4-route")
            if spec.get("formal") and spec["option"]=="--s4-state-block":cmd.append("--formal-s4-state")
            if spec.get("formal") and spec["option"]=="--s4-candidates-block":cmd.append("--formal-s4-candidates")
            if spec.get("formal") and spec["option"]=="--s4-capture-block":cmd.append("--formal-s4-capture")
            if spec.get("formal") and spec["option"]=="--s4-locate-block":cmd.append("--formal-s4-locate")
            if spec["option"]=="--s4-natural" and not spec["formal"]:cmd.append("--qualification-natural")
            if joint:cmd+=["--combined","--cycles"]
            state=dict(group=spec["group"],directory=target.name,registered=spec["registered"],started=stamp(),
                       shared_lock_owner=owner,phase="launching")
            path=work/"s4-priority-state.json"
            atomic(path,state)
            log=work/(target.name+".priority.log")
            if log.exists():return
            with log.open("x") as out:
                proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
                state.update(pid=proc.pid,phase="running");atomic(path,state)
                rc=proc.wait()
            name=result_name(spec)
            tested=read(target/name) if (target/name).is_file() else {}
            rel=read(target/"exp_a/scene-release.json") if (target/"exp_a/scene-release.json").is_file() else {}
            checks={}
            if spec["option"] in ("--s4-route-block","--s4-state-block","--s4-locate-block","--s4-capture-block","--s4-candidates-block") and tested.get("passed"):
                kind={"--s4-state-block":"state","--s4-route-block":"route","--s4-locate-block":"locate","--s4-capture-block":"capture","--s4-candidates-block":"candidates"}[spec["option"]]
                block=read(work.parent/tested["block_directory"]/(kind+"-block.json"))
                checks[kind+"_block"]=bool(block["passed"] and block["queue_balanced"] and block["common_block_overlap"]["verified"] and block["stable_physical_trace"])
            if tested.get("physical_pass"):
                for audit in spec["audits"]:
                    if audit=="audit_native_s4_live":
                        evidence=target/"natural-s4-evidence.json"
                        checks[audit]=evidence.is_file() and bool(read(evidence)["verified"])
                        continue
                    with (target/(audit+".review.log")).open("x") as out:
                        x=subprocess.run([sys.executable,"scripts/bench/"+audit+".py",str(target),"--save"],stdout=out,stderr=subprocess.STDOUT)
                    receipt=target/AUDITS[audit]
                    checks[audit]=bool(x.returncode==0 and receipt.is_file() and read(receipt).get("verified"))
            passed=bool(rc==0 and tested.get("passed") and rel.get("guest_released") and rel.get("scene_released")
                        and len(checks)==len(spec["audits"]) and all(checks.values()))
            state.update(phase="verified" if passed else "needs_review",passed=passed,returncode=rc,
                         physical=tested.get("physical_pass"),elapsed_s=tested.get("elapsed_s"),
                         xy_mm=tested.get("final_xy_mm") if tested.get("physical_pass") else None,scene_released=rel.get("scene_released"),audits=checks,ended=stamp())
            if target.is_dir():atomic(target/"priority-verdict.json",state)
            atomic(path,state)
            register_formal(target,spec,state,tested)
            if not passed or spec.get("formal"):return
            if spec.get("option")=="--studio-browser" and not (work/"s4-fixed-order.json").is_file():
                try:
                    subprocess.run([sys.executable,str(work/"activate_s4_after_studio.py"),target.name],check=True)
                    names={i["directory"] for i in registered}
                    registered.extend(s for s in read(order)["runs"] if s["directory"] not in names)
                except (OSError,subprocess.CalledProcessError) as problem:
                    atomic(work/"s4-integration-blocker.json",dict(phase="activation_needs_review",
                           prerequisite=target.name,error=type(problem).__name__,observed=stamp()))
                    return
if __name__=="__main__":
    run()
