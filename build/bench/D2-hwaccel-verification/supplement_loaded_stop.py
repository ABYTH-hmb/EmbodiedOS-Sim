"""Run the documented F1 fault during loaded navigation, after verified physical pickup."""
import argparse,json,math,sys,time,subprocess
from pathlib import Path
sys.path.insert(0,"scripts/bench")
import common

def collect(c,out,i):
    gen=c.reset_scene()
    steps=common.fixed_skill_steps(c.skill_versions)
    prefix=f"f1-loaded-{time.time_ns()}";prep=[]
    def submit(step):
        code,obj=c.start_skill_execution(step["skill_name"],step["skill_version"],step["input"],prefix+"-"+step["id"])
        assert code in {200,201,202},code
        eid=common.extract_execution_id(obj);assert eid
        return eid
    for step in steps[:2]:
        eid=submit(step);ex=c.wait_robot_execution(eid,timeout=c.exec_timeout,stop_on_waiting_agent=True)["execution"]
        prep.append({"id":eid,"step":step["id"],"status":ex["status"]})
        if ex["status"]!="completed":return dict(round=i,generation=gen,preparation=prep,error=ex.get("error_message"))
    sampler=common.TrajectorySampler(c,out_jsonl=out/f"motion-{i:02}.jsonl",hz=30)
    initial=sampler._capture_once()
    assert initial and initial["left_contact"] and initial["right_contact"] and initial["tote_pos"][2]>.399, "verified lift with two contacts required"
    sampler.start()
    try:
        eid=submit(steps[2]);deadline=time.monotonic()+180;moving=False
        while time.monotonic()<deadline:
            s=sampler._capture_once()
            if s and math.dist(initial["base_pos"][:2],s["base_pos"][:2])>.005:
                moving=True;break
            time.sleep(.03)
        request=time.monotonic_ns();c.stop_robot_execution(eid);reply=time.monotonic_ns()
        final=c.wait_robot_execution(eid,timeout=180)
        time.sleep(.8)
        state=sampler._capture_once();assert state
    finally:sampler.stop()
    events=c.get_robot_execution(eid)["events"]
    outcomes=[e["payload"] for e in events if e["type"]=="stop.outcome"]
    safe=bool(outcomes and outcomes[-1].get("safe") is True and outcomes[-1].get("physical_state")=="hold")
    mm=math.dist(s["base_pos"][:2],state["base_pos"][:2])*1000 if s else None
    return dict(round=i,generation=gen,preparation=prep,execution_id=eid,carried_object_ref=steps[2]["input"].get("carried_object_ref"),maximum_speed_mps=steps[2]["input"]["maximum_speed_mps"],motion_started_before_stop=moving,final_status=final["execution"]["status"],hold_confirmed=safe,
                stop_outcomes=outcomes,pos_at_stop_cmd=s["base_pos"] if s else None,pos_after_settle=state["base_pos"],clock=dict(request_ns=request,reply_ns=reply),stop_ack_ms=(reply-request)/1e6,stopping_distance_mm=mm,end_contacts=[state["left_contact"],state["right_contact"]],end_box_z=state["tote_pos"][2],design_pass=bool(moving and safe and mm is not None and mm<5))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path);p.add_argument("--rounds",type=int,default=10);a=p.parse_args()
    assert bool(a.guest)!=bool(a.linux)
    if a.guest:
        cfg=json.loads((a.guest/"continue-run.json").read_text());studio="http://127.0.0.1:"+str(cfg["port"]);rt="http://127.0.0.1:8036";root=a.guest;target="starry"
    else:studio="http://127.0.0.1:19300";rt="http://127.0.0.1:19336";root=a.linux;target="linux"
    c=common.SemanticClient(studio,rt,"admin",(root/"admin-password").read_text().strip(),target=target,timeout=90,ready_timeout=650,exec_timeout=600)
    if a.out.name=="loaded-stop" and a.out.parent.name=="exp_f":
        for index in range(1,11):
            original=a.out.parent/f"round-{index:02}"
            retry=a.out.parent/f"round-{index:02}-observation-r2"
            if not original.exists() or (original/"result.json").exists() or retry.exists():
                continue
            retry.mkdir()
            with (retry/"driver.log").open("x") as log:
                rc=subprocess.run([sys.executable,"-Bu","scripts/bench/exp_f_safety_fault.py","--target",target,
                                   "--studio-url",studio,"--runtime-url",rt,"--password-file",str(root/"admin-password"),
                                   "--stage-tag",a.out.parent.parent.name,"--out-dir",str(retry),
                                   "--ready-timeout","650","--exec-timeout","600"],stdout=log,stderr=subprocess.STDOUT).returncode
            (retry/"original-attempt.json").write_text(json.dumps(dict(original=str(original),returncode=rc),indent=2))
    c.ensure_ready();a.out.mkdir(parents=True,exist_ok=False);rows=[]
    injected=0
    for i in range(1,2*a.rounds+1):
        try:r=collect(c,a.out,i)
        except (common.SemanticError,AssertionError,KeyError) as e:r=dict(round=i,error=str(e),design_pass=False)
        rows.append(r);print(i,r.get("final_status"),r.get("hold_confirmed"),r.get("stopping_distance_mm"),r.get("error"),flush=True)
        (a.out/"result.json").write_text(json.dumps({"planned_rounds":a.rounds,"rounds":rows},indent=2,ensure_ascii=False))
        if r.get("clock",{}).get("request_ns") and r.get("motion_started_before_stop"):
            injected+=1
        if injected>=a.rounds:
            break
        if r.get("error"):
            # A definitely terminal preparation failure leaves an independent trial possible.
            prep=r.get("preparation") or []
            if not prep or prep[-1].get("status") not in {"failed","stopped","completed","cancelled"}:
                break
