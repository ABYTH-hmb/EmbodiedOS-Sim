"""Read evidence for this exact private run, deduplicating journal IDs, then optionally stop only its scene."""
import collections,datetime,hashlib,json,os,re,sys,time
from pathlib import Path
import common,opt1_prereg_live as l,opt1_prereg_gate as x
def stamp(v):
    if not v:return None
    v=re.sub(r"(\.\d{6})\d+",r"\1",str(v)).replace("Z","+00:00")
    return datetime.datetime.fromisoformat(v).timestamp()
def clean(s,maximum=8500):
    if s is None: return None
    s=str(s)
    if re.search(r"(?i)sk-[a-z0-9]{12}|authorization|bearer\s|api[_ -]?key|access[_ -]?token|password",s):return "[omitted: sensitive field]"
    s=re.sub(r"(https?://[^/?\s\"]+)(?:[^\s\"]*)",lambda m:m[1]+"/<path>",s)
    return s[:maximum]
def hid(s):
    if s is None or not isinstance(s,str) or not s:return None
    return hashlib.sha256(s.encode()).hexdigest()[:24]
def client():
    x.manual()
    c=common.SemanticClient("http://127.0.0.1:13109","http://127.0.0.1:8036","admin",(x.G/"admin-password").read_text().strip(),timeout=30,target="starry")
    c.login();return c
def collect():
    c=client(); p=x.O/"exp_a/result.json"; j=json.loads(p.read_text())["s3_live_ai"]
    cutoff=p.stat().st_mtime; common_id=c.resolve_project()
    wf=j.get("workflow_id"); tasks=j.get("tasks") or []; result_ids={s.get("execution_id") for t in tasks for s in t.get("subtasks",[]) if s.get("execution_id")}
    safe_code=re.compile(r"[A-Za-z0-9_.:-]{1,100}")
    gathered=[]; failures=[]
    for ref in sorted(result_ids):
        x.check(re.fullmatch(r"rex-[a-f0-9-]{36}",ref),"unexpected task ID")
        base="/api/v1/robot-executions/"+ref; after=0; ev=[];ex=None
        for _ in range(30):
            page=c.api("GET",base+"?after_sequence="+str(after))
            if ex is None:ex=page.get("execution") or page.get("robot_execution")
            x.check(ex and ex.get("id")==ref and ex.get("project_id")==common_id and (not wf or ex.get("workflow_id")==wf),"execution/workflow mismatch")
            rows=page.get("events") or []
            for a in rows:
                x.check(int(a["sequence"])>after,"event order");after=int(a["sequence"]); ev.append(a)
            if not page.get("has_more"):break
            x.check(rows,"missing pagination")
        else:raise RuntimeError("pagination incomplete")
        seen={}; acts=[]; choices=[]; obs=[]; stages=[]
        for a in ev:
            d=a.get("payload") or {};kind=a["type"];at=a.get("created_at"); row=dict(seq=a["sequence"],at=at,within_result_file_cutoff=stamp(at)<=cutoff if at else None,kind=kind)
            if kind.startswith("action."):
                ad=hid(d.get("action_id")); iv=hid(d.get("invocation_id"));typ=d.get("action_type")
                if not ad or not isinstance(typ,str) or not safe_code.fullmatch(typ):continue
                k=hid(d.get("action_key"));err=d.get("error") or {}
                if not isinstance(err,dict):err={}
                code=err.get("code") if safe_code.fullmatch(str(err.get("code") or "")) else None
                row.update(action=typ,status=clean(d.get("status"),50),action_id=ad,invocation_id=iv,key_hash=k,
                           physical=d.get("physical"),code=code)
                if code:row.update(message=clean(err.get("message")),full_safe_message_length=len(clean(err.get("message"),50000) or ""))
                acts.append(row)
                if kind=="action.started":seen.setdefault((typ,iv or ad),0);seen[(typ,iv or ad)]+=1
            elif kind=="observation.recorded":
                o=d.get("observation") or {};v=o.get("value") or {}; pose=v.get("pose") or {}
                if o.get("kind") in ("target_pose","grasp_candidates"):
                    row.update(observation_kind=o.get("kind"),frame=clean(pose.get("frame_id") or o.get("frame_id"),80),
                               target_revision_hash=hid(o.get("revision")),candidate_count=len(v.get("candidates") or []))
                    pos=pose.get("position_m")
                    if isinstance(pos,list) and len(pos)==3 and all(isinstance(k,(int,float)) for k in pos):row["target_xyz_m"]=pos
                    obs.append(row)
            elif kind in ("stage.running","stage.recovering","execution.terminal","worker.restarted","agent.decision_applied","decision.required"):
                row.update(stage=clean(d.get("stage"),80),status=clean(d.get("status"),80))
                err=d.get("error")
                if isinstance(err,dict):row.update(code=clean(err.get("code"),90),message=clean(err.get("message")))
                if kind=="worker.restarted": row["reason"]=clean(d.get("reason") or d.get("message") or d.get("error") or "")
                if kind=="agent.decision_applied":choices.append(row)
                else:stages.append(row)
        gathered.append(dict(execution_hash=hid(ref),skill=ex.get("skill_name"),skill_version=ex.get("skill_version"),status=ex.get("status"),stage=ex.get("stage"),
                        n_events=len(ev),counts_unique_invocations=dict(collections.Counter(t for t,i in seen)),actions=acts,
                        target_observations=obs,decision_applied=choices,stages=stages))
    record=dict(time=l.now(),scope="Only result-listed executions; timestamps marked relative to result file saved, not workflow deadline",result_sha256=x.digest(p),
                model=j.get("model"),workflow_status=j.get("status"),steps=[(s.get("skill_name"),s.get("status")) for t in tasks for s in t.get("subtasks",[])],
                prompt_sha256=hashlib.sha256(j["prompt"].encode()).hexdigest() if j.get("prompt") else None,
                stages={n:j.get(n) for n in ("ttfp_s","ttfm_s","e2e_wct_s")},physical=j.get("physical"),metering={k:(j.get("metering") or {}).get(k) for k in ("calls","total_tokens")},executions=gathered)
    l.jsonfile(x.O/"terminal-action-audit.json",record)
def cleanup():
    c=client(); approval=json.loads((x.G/"verified-before-s3.json").read_text())
    x.check((x.G/"runner-ended.json").is_file() and (x.O/"terminal-action-audit.json").is_file(),"terminal evidence absent")
    x.check(x.manual()==approval["pid"],"wrong qemu")
    pid=c.resolve_project(); snap=c.api("GET","/api/v1/projects/"+pid+"/simulation/snapshot").get("simulation") or {}
    raw=json.loads((x.O/"exp_a/result.json").read_text())["s3_live_ai"]
    wf=raw.get("workflow_id"); terminal={"completed","failed","stopped","interrupted","cancelled","canceled"}
    if wf:
        x.check(re.fullmatch(r"wf-[0-9a-f-]{36}",wf),"invalid workflow id")
        wr=f"/api/v1/projects/{pid}/workflows/{wf}"; wrget=lambda:c.api("GET",wr+"/view")["workflow_view"]["workflow"]
        w=wrget(); x.check(w.get("id")==wf and w.get("project_id")==pid,"unproven workflow")
        if w.get("status") not in terminal: c.api("POST",wr+"/stop",{"expected_revision":w["revision"]},timeout=75)
        for _ in range(45):
            w=wrget();x.check(w.get("id")==wf and w.get("project_id")==pid,"workflow identity changed")
            if w.get("status") in terminal:break
            time.sleep(2)
        else:raise RuntimeError("workflow stop not confirmed")
    device=c.get_device()
    x.check(device.get("robot_id")==x.ROBOT and not device.get("current_execution_id") and str(device.get("status") or "").lower() in ("idle","ready","offline"),"robot is not proven quiescent")
    s=(snap.get("instance") or {}).get("instance_id");rt=c.runtime("GET","/api/v1/runtime")
    if rt.get("active_instance_id"):
        x.check(s==approval["scene"]==rt["active_instance_id"] and s in (x.G/"run/serial.log").read_text(errors="replace"),"not proven owned; stop refused")
        c.api("POST",f"/api/v1/projects/{pid}/simulation/instances/{s}/stop",{},timeout=90)
    for _ in range(60):
        rt=c.runtime("GET","/api/v1/runtime")
        if rt.get("state")=="ready" and "active_instance_id" in rt and not rt["active_instance_id"]: break
        time.sleep(2)
    else:raise RuntimeError("runtime did not release")
    x.manual()
    l.jsonfile(x.O/"scene-release.json",dict(time=l.now(),scene_hash=hid(s),confirmed=True,robot_status=device.get("status"),workflow_status=w.get("status") if wf else None))
    stop_guest(approval["pid"],s,rt)
def stop_guest(pid,scene,rt):
    x.check(x.manual()==pid and rt.get("state")=="ready" and "active_instance_id" in rt and not rt["active_instance_id"],"refuse stop without owned guest and shared runtime release")
    with (x.G/"boot-stop.log").open("x") as f:l.subprocess.run(["bash","scripts/democtl.sh","stop"],cwd=x.ROOT,env=l.GUEST_ENV,stdout=f,stderr=l.subprocess.STDOUT,check=True)
    x.check(not Path("/proc",str(pid)).exists(),"owned QEMU still running")
    for _ in range(100):
        try:
            with l.socket.socket() as sock:sock.bind(("127.0.0.1",x.PORT))
            break
        except OSError:time.sleep(2)
    else:raise RuntimeError("private host port not yet released")
    l.jsonfile(x.G/"owned-cleanup.json",dict(time=l.now(),stopped_owned_scene=bool(scene),scene_hash=hid(scene),runtime_state=rt.get("state"),old_qemu_gone=True,port_released=x.PORT,graceful_only=True))
def stop_before_prompt():
    pid=x.manual();x.check((x.G/"runner-ended.json").exists() and not (x.G/"original-prompt-permitted").exists(),"not a proven pre-prompt abort")
    shared=l.urllib.request.build_opener(l.urllib.request.ProxyHandler({}))
    def state():return json.load(shared.open("http://127.0.0.1:8036/api/v1/runtime",timeout=5))
    rt=state();sc=rt.get("active_instance_id")
    if sc:
        c=client();project=c.resolve_project(); x.check(re.fullmatch(r"proj-[a-f0-9-]{36}",project) and re.fullmatch(r"[a-f0-9-]{36}",sc),"unproven scene/project")
        snap=(c.api("GET","/api/v1/projects/"+project+"/simulation/snapshot").get("simulation") or {}).get("instance") or {}; dev=c.get_device()
        x.check(snap.get("instance_id")==sc and (dev.get("runtime_instance") or {}).get("scene_instance_id")==sc and dev.get("robot_id")==x.ROBOT and not dev.get("current_execution_id") and dev.get("status") in ("idle","ready"),"unproven private scene or robot not idle")
        ser=(x.G/"run/serial.log").read_text(errors="replace");x.check(sc in ser,"no private serial scene corroboration")
        x.check(not re.search(r"/workflows/wf-[0-9a-f-]{36}|/robot-executions/rex-[0-9a-f-]{36}",ser),"unexpected prior workflow activity")
        hh=json.loads((x.G/"boot-handshake.json").read_text())
        x.check(all(hh[k].get("active_instance") is False and hh[k].get("qemu_processes")==0 and hh[k].get("runtime")=="ready" for k in ("first","second")),"missing clean preboot timeline")
        c.api("POST",f"/api/v1/projects/{project}/simulation/instances/{sc}/stop",{},timeout=90)
        for _ in range(60):
            rt=state()
            if rt.get("state")=="ready" and "active_instance_id" in rt and not rt["active_instance_id"]:break
            time.sleep(2)
    stop_guest(pid,sc,rt)
if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="collect":collect()
    elif sys.argv[1]=="cleanup":cleanup()
    elif sys.argv[1]=="stop-before-prompt":stop_before_prompt()
    else:raise SystemExit("expected collect or cleanup")
