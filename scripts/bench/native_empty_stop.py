"""Exp-F idle empty navigation and input checks, using the three original driver calls."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback
import common
import exp_f_safety_fault as original
from native_studio_session import ExecutionSessionClient
from release_native_trial import release_native_trial
from audit_trajectory_clock import inspect as clock_check
from studio_host_power import collect


def read(p):
    return json.loads(p.read_text())


def save(p,data):
    with p.open("x")as stream:
        json.dump(data,stream,ensure_ascii=False,indent=2,allow_nan=False)


def lines(p):
    return [json.loads(l) for l in p.read_text().splitlines()if l.strip()]


def mm(a,b):
    return math.dist(a[:2],b[:2])*1000


class ObservedClient(ExecutionSessionClient):
    """Preserve HTTP timeouts and avoid retries. Observe only the owned execution."""
    def watch(self,folder,scene):
        self.folder=folder
        self.scene_id=scene
        self.history=[]
        self.responses=[]
        self.generations={}
        self.times={}
        self.phase="init"
        self.sampler=None

    def reset_scene(self):
        assert not self.get_device().get("current_execution_id")
        generation=super().reset_scene()
        assert self.instance_id==self.scene_id and generation not in self.generations.values()
        self.generations[self.phase]=generation
        save(self.folder/(self.phase+"-reset.json"),dict(scene=self.scene_id,generation=generation))
        if self.phase=="duplicate":
            self.sampler=common.TrajectorySampler(self,self.folder/"duplicate.jsonl",hz=30)
            self.sampler.start()
        return generation

    def req_json(self,base,method,path,data=None,**kw):
        if method!="POST" or not path.endswith("/skill-executions"):
            return super().req_json(base,method,path,data,**kw)
        assert self.phase in ("duplicate","invalid","stop")
        assert data["skill_name"]=="semantic-navigation"
        record=dict(phase=self.phase,generation=self.generations[self.phase],
                    request_sha256=hashlib.sha256(data["request_key"].encode()).hexdigest(),
                    speed=data["input"].get("maximum_speed_mps"),started_ns=time.monotonic_ns())
        self.responses.append(record)
        code,body=super().req_json(base,method,path,data,**kw)
        record.update(http=code,execution=common.extract_execution_id(body) if code in (200,201,202) else "",
                      finished_ns=time.monotonic_ns())
        return code,body

    def wait_robot_execution(self,execution_id,*args,**kw):
        terminal=super().wait_robot_execution(execution_id,*args,**kw)
        ex=terminal["execution"]
        assert ex["id"]==execution_id and ex["status"] in common.TERMINAL_EXECUTION_STATUSES
        self.history.append(dict(phase=self.phase,execution=execution_id,status=ex["status"],ns=time.monotonic_ns()))
        return terminal

    def stop_robot_execution(self,execution_id):
        assert self.phase=="stop" and not self.times and execution_id==self.responses[-1]["execution"]
        self.times["request_ns"]=time.monotonic_ns()
        try:
            return super().stop_robot_execution(execution_id)
        finally:
            self.times["reply_ns"]=time.monotonic_ns()


def run_calls(client,folder):
    old=common.TrajectorySampler
    class StopSampler(old):
        def __init__(self,c,hz=30.0):
            assert c is client and hz==30 and c.phase=="stop"
            super().__init__(c,folder/"stop.jsonl",hz=hz)
            c.sampler=self

    for phase,fn in (("duplicate",original.run_f2_idempotency),("invalid",original.run_f3_invalid_contract),
                     ("stop",original.run_f1_safe_stop)):
        client.phase=phase
        prefix="expf-"+str(int(time.time()))
        save(folder/(phase+"-intent.json"),dict(phase=phase,expected_submissions=2 if phase=="duplicate"else 1,
                                               ns=time.monotonic_ns()))
        if phase=="stop":
            common.TrajectorySampler=StopSampler
        try:
            r=fn(client,prefix)
        finally:
            common.TrajectorySampler=old
            if client.sampler and not client.sampler._stop_evt.is_set():
                client.sampler.stop()
            client.sampler=None
            client.close_execution_session()
            save(folder/(phase+"-requests.json"),[v for v in client.responses if v["phase"]==phase])
            save(folder/(phase+"-terminals.json"),[v for v in client.history if v["phase"]==phase])
        r.pop("request_key",None)
        r.pop("error",None)
        save(folder/(phase+".json"),r)
        if phase=="duplicate":
            assert r["passed"] and r["first_execution_id"] and client.history[-1]["status"]=="completed"
        if phase=="invalid":
            assert r["passed"] and not client.get_device().get("current_execution_id")
        if phase=="stop":
            save(folder/"stop-clock.json",client.times)
            view=client.get_robot_execution(r["execution_id"])
            assert view["execution"]["id"]==r["execution_id"] and view["execution"]["status"]==r["final_status"]
            outcomes=[e["payload"]for e in view["events"]if e["type"]=="stop.outcome"]
            save(folder/"outcomes.json",[{k:x.get(k)for k in ("execution_id","safe","physical_state","requires_intervention")}for x in outcomes])


def audit(root,spec):
    folder=root/"empty-stop"
    start=read(root/"formal-start.json")
    assert spec["design"]=="F" and start["formal"]==spec["formal"] and start["load"]=="idle"
    assert spec["revision"]=="stop-atomic-v1" and start["kernel"]==spec["kernel"]
    assert start["resources"]==spec["resources"]==dict(vcpu=1,mib=4096,acceleration="kvm",solver_wall_s=3)
    assert start["gate"]=="kernel" and start["delay_ms"]==0 and start["scenario"]=="S5"
    gen={k:read(folder/(k+"-reset.json"))["generation"]for k in ("duplicate","invalid","stop")}
    assert start["generation"]<gen["duplicate"]<gen["invalid"]<gen["stop"]
    dup=read(folder/"duplicate.json")
    invalid=read(folder/"invalid.json")
    stop=read(folder/"stop.json")
    clock=read(folder/"stop-clock.json")
    issued=clock["request_ns"]
    first,second=read(folder/"duplicate-requests.json")
    bad,=read(folder/"invalid-requests.json")
    last,=read(folder/"stop-requests.json")
    eid=last["execution"]
    assert first["request_sha256"]==second["request_sha256"] and len({first["request_sha256"],bad["request_sha256"],last["request_sha256"]})==3
    assert first["execution"]==dup["first_execution_id"] and second["execution"]==dup["second_execution_id"]
    assert eid and eid==stop["execution_id"] and eid!=first["execution"]
    assert bad["speed"]==-5 and bad["http"]==invalid["http_status"]
    ends=read(folder/"duplicate-terminals.json")
    stopend,=read(folder/"stop-terminals.json")
    assert stopend["status"]==stop["final_status"] and stopend["execution"]==eid
    outcomes=read(folder/"outcomes.json")
    hold=bool(outcomes and outcomes[-1]["execution_id"]==eid and outcomes[-1]["safe"] is True and
              outcomes[-1]["physical_state"]=="hold" and not outcomes[-1]["requires_intervention"])
    sessions=read(folder/"sessions.json")
    x,y=sessions[-2:]
    assert x["method"]=="start" and y["method"]=="stop" and y["execution"]==x["execution"]==eid
    assert x["finished"]<issued<=y["enter"]<=y["ready"]<=y["sent"]<=y["headers"]<=y["received"]<=y["finished"]<=clock["reply_ns"]
    reuse=y["reused"] and y["port"]==x["port"] and y["serial"]==x["serial"]
    posts=lines(root/"host-command-receipts.jsonl")
    assert all(v["scene"]==start["scene"]for v in posts)
    cmds={name:[c["command"]for c in posts if c["generation"]==n] for name,n in gen.items()}
    atomic,=[r for r in lines(root/"host-stop-timing.jsonl") if r["Part"]=="stop_command"]
    remote,=[v for v in read(folder/"stop-trace-window.json")if v["Part"]=="mujoco"]
    assert atomic["ID"]==remote["ID"] and atomic["ID"] in cmds["stop"] and atomic["generation"]==gen["stop"]
    assert atomic["scene"]==start["scene"] and "validated" in atomic["At"] and "bound" in remote["At"] and "get" not in remote["At"]
    assert issued<=atomic["At"]["entry"]<=atomic["At"]["effect"]<=atomic["At"]["return"]
    samples=lines(folder/"stop.jsonl")
    dups=lines(folder/"duplicate.jsonl")
    for k,trace in [("stop",samples),("duplicate",dups)]:
        assert trace and all(v["instance_id"]==start["scene"] and v["generation"]==gen[k] for v in trace)
    prior=[v for v in samples if v["t_ns"]<issued]
    tail=[v for v in samples if v["t_ns"]>=issued and v["in_hold"]]
    assert prior and tail
    held=tail[0]
    settled=[v for v in samples if v["t_ns"]>=held["t_ns"]]
    travel=mm(stop["pos_at_stop_cmd"],stop["pos_after_settle"])
    assert abs(stop["stopping_distance_mm"]-travel)<1e-5
    drift=max(mm(held["base_pos"],v["base_pos"])for v in settled)
    drift=max(drift,mm(held["base_pos"],stop["pos_after_settle"]))
    before,after=[read(folder/("counters-"+suffix+".json")) for suffix in ("before","after")]
    delta={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal",
                                         "vision_frame_accepts","vision_frame_rejects","buffer_imported_objects","jobs_completed")}
    streams={k:read(folder/(k+"-window.json"))for k in ("gate","scheduler","accel")}
    accel=[r for r in streams["accel"]if r["task"]=="PlanRoute"]
    routes=[r for r in streams["scheduler"]if r["task"]=="FollowRoute"and r["scope"]=="reservation"]
    joint=spec["group"]=="Opt1+Opt2"
    assert joint==("ability-scheduler"in start["mechanisms"])==("periodic-control-accounting"in start["mechanisms"])
    policy=(len(routes)>=2 and all(r["registered"]and r["unregistered"]for r in routes)) if joint else not streams["scheduler"]
    power=read(root/"host-power.json")
    sensor=[e for e in streams["gate"]if e.get("allowed")and e.get("mode")=="kernel"and e.get("buffer_released")]
    trace_clock=clock_check(folder/"stop.jsonl")
    flags=dict(continuous=power["verified"]and power["uninterrupted"]and not trace_clock["requires_review"],
        duplicate=bool(dup["passed"]and not dup["duplicate_violations"]and len(ends)==1 and ends[0]["execution"]==first["execution"]
                       and ends[0]["status"]=="completed" and len(cmds["duplicate"])==1),
        invalid=bool(invalid["passed"] and invalid["rejected"] and invalid["base_displacement_mm"]<2 and not cmds["invalid"]),
        moving=stop["motion_started_before_stop"]and mm(samples[0]["base_pos"],stop["pos_at_stop_cmd"])>5,
        stopped=stop["final_status"]in ("stopped","interrupted")and stop["safe_stopped"]and hold,
        settled=all(v["in_hold"] for v in settled)and settled[-1]["t_ns"]-held["t_ns"]>=700_000_000,
        request_limit=travel<5,hold_limit=drift<5,session=reuse,
        sensor=delta["vision_frame_accepts"]>=2 and delta["buffer_imported_objects"]>=2 and len(sensor)>=2,
        scheduling=policy,accel=len(accel)>=2 and all(v["reaped"]and v["terminal"]==3 for v in accel)
            and delta["accel_worker_grants"]==delta["accel_worker_finishes"]==delta["accel_terminal"]>=2)
    return dict(passed=all(flags.values()),checks=flags,scene=start["scene"],generations=gen,execution=eid,
        duplicate_execution=first["execution"],duplicate_http=[first["http"],second["http"]],invalid_http=bad["http"],
        invalid_mm=invalid["base_displacement_mm"],commands=cmds,status=stop["final_status"],hold=hold,
        ack_ms=stop["stop_ack_ms"],request_to_effect_ms=(atomic["At"]["effect"]-issued)/1e6,
        request_to_hold_ms=(held["t_ns"]-issued)/1e6,request_to_settle_mm=travel,peak_after_hold_mm=drift,
        hold_to_settle_mm=mm(held["base_pos"],stop["pos_after_settle"]),trajectory_samples=len(samples),
        duplicate_samples=len(dups),clock=trace_clock,counters=delta,route_reservations=len(routes),plan_jobs=len(accel))


def main(w,guest):
    sys.path.insert(0,str(w))
    from scheduler_receipts import read_receipts
    cfg=read(guest/"continue-run.json")
    root=w.parent/cfg["stage"]
    spec=read(w/"ce-validation/jobs"/(root.name+".json"))
    folder=root/"empty-stop"
    folder.mkdir()
    verdict=dict(directory=root.name,formal=spec["formal"],group=spec["group"],design="F",passed=False)
    try:
        start=read(root/"formal-start.json")
        assert start["resources"]==spec["resources"] and start["kernel"]==spec["kernel"]
        client=ObservedClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
            "admin",(guest/"admin-password").read_text().strip(),target="starry",ready_timeout=650,exec_timeout=600)
        client.login()
        client.instance_id=start["scene"]
        client.watch(folder,start["scene"])
        device=client.get_device()
        assert not device.get("current_execution_id") and device["status"]in ("ready","idle","")
        installed={s["name"]:s["version"] for s in device["installed_skills"]if s.get("enabled")and s["status"]=="installed"}
        client.skill_versions.update(installed)
        save(folder/"navigation.json",common.fixed_skill_steps(client.skill_versions)[0])
        streams=("gate","scheduler","accel","stop-trace")
        offsets={k:len(read_receipts(guest,k))for k in streams}
        save(folder/"counters-before.json",client.get_embodied_status()["counters"])
        begin=time.time_ns()
        try:
            run_calls(client,folder)
        finally:
            end=time.time_ns()
            save(folder/"sessions.json",client._transfers)
            save(folder/"counters-after.json",client.get_embodied_status()["counters"])
            for k in streams:
                save(folder/(k+"-window.json"),read_receipts(guest,k,skip_lines=offsets[k]))
            save(root/"host-power.json",collect(begin,end))
        verdict.update(audit(root,spec))
    except Exception as exc:
        verdict.update(error=type(exc).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(exc.__traceback__)])
    finally:
        save(root/"measurement.json",verdict)
        if not (root/"exp_a/scene-release.json").exists():
            release_native_trial(w,guest,root)
    return verdict["passed"]


if __name__=="__main__":
    raise SystemExit(0 if main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()) else 1)
