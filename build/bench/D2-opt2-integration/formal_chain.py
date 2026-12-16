"""Run two separately approved official S3 commands without restarting guest, Pilot, scene or simulator."""
from datetime import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0,"scripts/bench")
from current_native_trial import qemu_runtime_identity
from read_chain_box import box_result
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w.parent/"D2-hwaccel-verification"))
from pair_identity import identity, same_platform
def read(p):
    return json.loads(p.read_text())
def save(p,x):
    with p.open("x") as output: json.dump(x,output,ensure_ascii=False,indent=2)
def now():
    return datetime.now().astimezone().isoformat()
guest=Path(sys.argv[1])
cfg=read(guest/"continue-run.json")
trial=w.parent/cfg["stage"]
spec,=[r for r in read(w/"chain-idle-order.json")["runs"] if r["pair"]==cfg["chain_pair"]
       and r["group"]==("Opt1+Opt2" if "ability-scheduler" in cfg["mechanisms"] else "Opt2")]
spec=dict(spec,directory=trial.name,attempt=cfg["chain_attempt"],formal=cfg["chain_attempt"]==1,
          approval_policy="live_scope_and_task_model_v2" if cfg.get("verify_robot_model") else "original")
assert trial.name.startswith("D2-formal-chain-idle-")
start=read(trial/"formal-start.json")
boot=read(trial/"exp_a/boot-evidence.json")
physics=read(trial/"private-runtime.json")
def identity_now():
    q=qemu_runtime_identity(int((guest/"run/pid").read_text()))
    assert q["pid"]==start["guest_pid"]==boot["guest_pid"]
    assert q["seed_drive"]["format"]=="qcow2" and q["seed_drive"]["snapshot"]=="on" and q["vcpu_handles"]==["0"] and q["kvm_vm_open"]
    platform=identity(guest,guest)
    if platform["status"]!="observed":
        raise RuntimeError("Pilot or scene identity missing")
    proc=Path("/proc")/str(physics["pid"])
    assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
    assert platform["scene_id"]==start["scene"]
    from urllib.request import ProxyHandler, build_opener
    url="http://127.0.0.1:"+str(cfg["physics_port"])+"/api/v1/scene-instances/"+start["scene"]
    with build_opener(ProxyHandler({})).open(url,timeout=5) as stream:
        sim=json.load(stream)
    assert sim["state"]=="running" and sim["instance_id"]==start["scene"]
    return dict(sim_generation=sim["generation"],platform=platform,guest_pid=q["pid"],guest_start_ticks=(Path("/proc")/str(q["pid"])/"stat").read_text().rsplit(")",1)[1].split()[19],
                host_boot_id=q["boot_id"],physics_pid=physics["pid"],physics_start_ticks=(proc/"stat").read_text().rsplit(")",1)[1].split()[19],
                seed_inode=(guest/"seed.img").stat().st_ino,drive=q["seed_drive"],kernel=boot["kernel_sha256"])
def same(a,b):
    return same_platform(a["platform"],b["platform"]) and all(a[k]==b[k] for k in a if k not in ("platform","sim_generation"))
def mark(phase,box,**details):
    record=dict(**spec,phase=phase,box_in_chain=box,observed=now(),mechanisms=cfg["mechanisms"],**details)
    for path in (trial/"chain-active.json",w/"chain-live-active.json"):
        tmp=path.with_suffix(".phase.tmp")
        tmp.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n");tmp.replace(path)
def release():
    subprocess.run([sys.executable,str(w.parent/"D2-hwaccel-verification/release.py"),str(guest),"--fault-only"],check=True)
    r=read(trial/"exp_a/scene-release.json")
    assert r["guest_released"] and r["scene_released"]
    proc=Path("/proc")/str(physics["pid"])
    assert b"plugin-mujoco" in (proc/"cmdline").read_bytes()
    assert ("PYTHONPATH="+str(guest/"runtime-overlay")).encode() in (proc/"environ").read_bytes().split(b"\0")
    os.kill(physics["pid"],signal.SIGTERM)
    for _ in range(100):
        if not proc.exists() or (proc/"stat").read_text().rsplit(")",1)[1].split()[0]=="Z":
            return
        time.sleep(.2)
    raise RuntimeError("Owned simulator has not exited")
started=now()
rows=[]
boundaries=[]
issue=None
try:
    for number in (1,2):
        box=trial/f"box-{number:02}"
        box.mkdir()
        mark("checking_identity",number)
        before=identity_now()
        save(box/"identity-before.json",before)
        if boundaries and not same(boundaries[0],before):
            raise RuntimeError("Platform changed between boxes")
        boundaries.append(before)
        # Common immutable startup evidence lives in the parent trial.
        for name in ("verified-camera-artifacts.json","exp_a","private-runtime.json"):
            (box/name).symlink_to(Path("..")/name)
        gen=before["sim_generation"]
        if number==2 and rows[0]["generations"]!=[gen]:
            raise RuntimeError("Scene changed at the boundary before the second reset")
        save(box/"formal-start.json",dict(start,**dict(spec,box_in_chain=number,generation=gen,experiment="B",scenario="S3")))
        mark("running_box",number,box_directory=str(box.relative_to(w.parent)),initial_generation=gen)
        with (box/"box-runner.log").open("x") as log:
            rc=subprocess.run([sys.executable,"-Bu",str(w/"finish_camera_trial.py"),str(guest),"normal-only",str(number)],
                              stdout=log,stderr=subprocess.STDOUT).returncode
        row=box_result(box)
        row.update(box_in_chain=number,return_code=rc,box_directory=str(box.relative_to(w.parent)))
        row.update(uninterrupted=False,scene_reset_verified=False,verified=False)
        rows.append(row)
        after=identity_now()
        save(box/"identity-after.json",after)
        boundaries.append(after)
        row["uninterrupted"]=same(before,after) and same(boundaries[0],after)
        row["scene_reset_verified"]=(row["scene_ids"]==[start["scene"]] and row["generations"]==[gen+1]
                                     and after["sim_generation"]==gen+1)
        row["verified"]=bool(rc==0 and row["physical_success"] and row["live_plan_verified"] and row["mechanisms_verified"] and row["uninterrupted"] and row["scene_reset_verified"])
        if cfg.get("verify_robot_model"):
            submission=box/"transport/round-01"
            checks=[read(f) for f in sorted(submission.glob("scope-check-*.json"))]
            approval=read(submission/"s3-approved.json") if (submission/"s3-approved.json").exists() else {}
            row["approval_checked"]=bool(checks and checks[-1]["model_matches"] and
                all(check["conversation"]==row["conversation"] for check in checks) and
                checks[-1]["proposal"]==approval.get("proposal") and
                checks[-1]["revision"]==approval.get("revision") and approval.get("workflow")==row["workflow"])
            row["first_model_compatible"]=checks[0]["model_matches"] if checks else None
            row["replacement_approved"]=bool(len(checks)==2 and not checks[0]["model_matches"] and
                                            checks[0]["proposal"]!=checks[1]["proposal"] and row["approval_checked"])
            row["verified"]=row["verified"] and row["approval_checked"]
        save(box/"box-result.json",row)
        mark("box_terminal",number,workflow=row["workflow"],physical_success=row["physical_success"],verified=row["verified"])
        if not row["verified"]:
            issue=f"Box {number} requires review"
            break
except Exception as exc:
    issue=type(exc).__name__+": "+str(exc)[:200]
finally:
    try:
        release()
    except Exception as exc:
        issue=(issue+"; " if issue else "")+"Release: "+type(exc).__name__+": "+str(exc)[:130]
# Preserve submitted boxes even when a later identity probe or the driver failed.
for i in (1,2):
    box=trial/f"box-{i:02}"
    if not box.is_dir():
        continue
    by_number=next((r for r in rows if r["box_in_chain"]==i),None)
    if by_number is None and (box/"transport/round-01/s3-submitted.json").is_file():
        by_number=box_result(box)
        by_number.update(box_in_chain=i,return_code=None,box_directory=str(box.relative_to(w.parent)),
                         uninterrupted=False,scene_reset_verified=False,verified=False)
        rows.append(by_number)
    if by_number is not None and not (box/"box-result.json").exists():
        save(box/"box-result.json",by_number)
prefix=0
for row in rows:
    prefix+=row["completed_prefix"]
    if not row["physical_success"]:
        break
ids=[exe for row in rows for exe in row["execution_ids"] if exe]
distinct=len(rows)==2 and len(set(ids))==len(ids)==8 and len({row["workflow"] for row in rows})==2 and len({row["conversation"] for row in rows})==2
passed=not issue and len(rows)==2 and distinct and all(row["verified"] for row in rows)
submitted=any((trial/f"box-{i:02}/transport/round-01/s3-submitted.json").is_file() for i in (1,2))
result=dict(spec,started=started,ended=now(),submitted=submitted,passed=bool(passed),reason=issue,rounds=rows,
            completed_prefix=prefix,goal_completion=sum(r["achieved_subgoals"] for r in rows)/8,distinct_workflows=distinct,box_count=len(rows),
            boxes_measured=sum(row["submitted"] for row in rows),identity_checks=len(boundaries),load="idle")
success=bool(distinct and len(rows)==2 and all(r["physical_success"] and r["scene_reset_verified"] and r["uninterrupted"] for r in rows))
result["physical_chain_success"]=success
metrics_complete=len(rows)==2 and all(r["ideal_route_m"] is not None and r["path_length_m"] is not None for r in rows)
if metrics_complete:
    ideal=sum(r["ideal_route_m"] for r in rows)
    distance=sum(r["path_length_m"] for r in rows)
    result.update(ideal_route_m=ideal,path_length_m=distance,spl=ideal/max(ideal,distance) if success and ideal>0 else 0.)
else:
    result.update(ideal_route_m=None,path_length_m=None,spl=0. if submitted and not success else None)
save(trial/"chain-result.json",result)
mark("verified" if passed else "needs_review",len(rows) or 1,reason=issue,completed_prefix=prefix)
if not passed:
    raise SystemExit(1)
