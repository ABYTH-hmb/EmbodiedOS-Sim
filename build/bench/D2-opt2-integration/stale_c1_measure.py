"""Run one owned qualification and save the measurements before releasing its guest."""
from contextlib import ExitStack
import sys
from pathlib import Path
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from pathlib import Path
import json
import os
import secrets
import socket
import sys
import threading
import time
import traceback
from math import dist

from common import SemanticClient, TrajectorySampler
from exp_a_latency import default_ability_cases
from native_s4_locate_observation import locate_metrics
from release_native_trial import release_native_trial
from s4_buffer_host import BufferPressure, CpuContention


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=False)


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def policy(guest, mode, stale):
    assert mode in ("kernel","user")
    data = dict(mode=mode)
    if stale:
        data.update(delay_task="LocateObject", delay_boundary="locate", delay_ms=2200)
    config = json.dumps(data,separators=(",",":"))
    dest="/etc/embodied-platform/vision-gate.json"
    token=secrets.token_hex(10)
    script=(f"printf '%s' '{config}' > {dest}.part && mv {dest}.part {dest} && "
            f"test \"$(cat {dest})\" = '{config}' && echo {token[:8]}'{token[8:]}'")
    sock_path=guest/"run/console.sock"
    pid=int((guest/"run/pid").read_text())
    assert os.fsencode(sock_path) in Path("/proc",str(pid),"cmdline").read_bytes()
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(2)
        sock.connect(str(sock_path))
        sock.sendall(b"\x15"+script.encode()+b"\n")
        buf=b""
        end=time.monotonic()+20
        while time.monotonic()<end:
            try:
                block=sock.recv(8192)
            except socket.timeout:
                continue
            if not block:
                break
            buf+=block
            if token.encode() in buf.splitlines():
                return data
    raise RuntimeError("Gate policy readback failed")


def wait_for_browser_transfer(root, budget=50):
    """Require a NEW byte delta before dispatch. No observation is credited to the timed operation."""
    from native_s4_design_chain import pressure_streams
    start=time.monotonic_ns()
    while time.monotonic_ns()-start < budget*1_000_000_000:
        stream=pressure_streams(root)["browser"]
        if len(stream)>=2:
            a,b=stream[-2:]
            sa,sb=a["sample"],b["sample"]
            if (a["host_received_ns"]>=start and b["host_received_ns"]>a["host_received_ns"]
                    and sb["streamBytes"]>sa["streamBytes"] and sb["streamBytes"]>sb["fullBytes"]
                    and sb["glb"]>=1 and not sb["errors"]):
                save(root/'browser-transfer-ready.json',dict(start_ns=start,
                     previous_ns=a["host_received_ns"],current_ns=b["host_received_ns"],
                     bytes_before=sa["streamBytes"],bytes_after=sb["streamBytes"],full_bytes=sb["fullBytes"],
                     wait_ms=(time.monotonic_ns()-start)/1e6))
                return
        time.sleep(.05)
    raise TimeoutError("No active GLB transfer at preflight. No measurement submitted.")

def run_case(client, guest, root, mode, stale, generation, *, planner=None, loaded):
    folder=root/(mode+("-stale" if stale else "-fresh"))
    folder.mkdir()
    save(folder/"gate-policy.json",policy(guest,mode,stale))
    case=next(c for c in default_ability_cases() if c["task_name"]=="LocateObject")
    from common import _WSConn, TERMINAL_DEBUG_STATUSES
    from urllib.parse import quote
    catalog=client.get_ability_map()
    ws=_WSConn(client.studio_url,"/ws/devices?token="+quote(client.token),timeout=90)
    observed={}
    def submit(role,task,inputs):
        result=client.api("POST","/api/v1/devices/"+quote(client.robot_id)+"/abilities/debug",
                          dict(ability_instance_id=catalog[role]["instance_id"],task_name=task,input=inputs))
        event=result['debug_execution']
        save(folder/(task+'-submission.json'),dict(id=event['id'],status=event.get('status'),invocation=event.get('invocation_id')))
        return event['id']
    try:
        ws.send_json(dict(type='sync',after_sequence=0))
        time.sleep(.25)
        if loaded: wait_for_browser_transfer(root)
        before=client.get_embodied_status()['counters']
        save(folder/'before.json',before)
        begin=time.monotonic_ns()
        cid=submit('sensor_capture','CaptureRGBD',{'sensor_ids':['camera.rgb','camera.depth']})
        save(folder/'capture-issued.json',dict(id=cid,begin_ns=begin))
        inv=cid
        payload=dict(case['input'],pending_capture_ref=dict(invocation_id=inv,generation=generation))
        save(folder/'locate-input.json',payload)
        start=time.monotonic_ns()
        lid=submit(case['role'],case['task_name'],payload)
        save(folder/'locate-issued.json',dict(id=lid,begin_ns=start))
        deadline=time.monotonic()+90
        roles={cid:('sensor_capture','CaptureRGBD','capture'),lid:(case['role'],case['task_name'],'locate')}
        while len(observed)<2 and time.monotonic()<deadline:
            try:evt=ws.recv_json(timeout=3)
            except socket.timeout:continue
            key=evt.get('resource_id')
            if evt.get('resource_type')!='ability_debug' or key not in roles or key in observed:continue
            debug=evt['payload']['debug']
            if debug['status'] not in TERMINAL_DEBUG_STATUSES:continue
            role,task,name=roles[key]
            resp=dict(debug_id=key,debug=debug,status=debug['status'],mode='pilot_debug',role=role,task_name=task)
            observed[key]=(time.monotonic_ns(),resp)
            save(folder/(name+'.json'),resp)
        if len(observed)!=2:
            save(folder/'missing-terminal.json',dict(received=list(observed),expected=[cid,lid]))
            raise TimeoutError('Incomplete Pilot terminal receipts')
        cap_end,cap=observed[cid]
        end,loc=observed[lid]
        assert cap['status']=='succeeded' and cap['debug']['invocation_id']==inv
        depth,=[x for x in cap['debug']['result']['artifact_candidates'] if x['sensor_id']=='camera.depth']
        assert depth['generation']==generation
        ref=dict(invocation_id=inv,sequence=depth['sequence'],candidate_id=depth['candidate_id'])
        assert loc['debug']['invocation_id']==lid
        save(folder/'capture-resolved.json',ref)
    finally:
        ws.close()
    after=client.get_embodied_status()["counters"]
    save(folder/"after.json",after)
    row=locate_metrics(1,start,end,loc,client.instance_id,generation,client.robot_id,payload["object_ref"])
    row.update(mode=mode,stale=stale,capture=ref,capture_begin_ns=begin,capture_end_ns=cap_end,
               vision_accepts=after["vision_frame_accepts"]-before["vision_frame_accepts"],
               vision_rejects=after["vision_frame_rejects"]-before["vision_frame_rejects"])
    row["vision_job_delta"]={k:after[k]-before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal")}
    row["includes_planning"]=bool(planner and not stale and loc["status"]=="succeeded")
    save(folder/"timing.json",row)
    return row


def audit_case(row, streams, trace, group, pressure):
    capture=row["capture"]
    frames=[r for r in streams["vision"] if r["invocation"]==capture["invocation_id"] and r["sensor"]=="camera.depth"]
    gates=[r for r in streams["gate"] if r["invocation"]==row["invocation"]]
    if len(frames)!=1 or len(gates)!=1:
        return dict(verified=False,frames=len(frames),gates=len(gates))
    frame,gate=frames[0],gates[0]
    stale=row["stale"]
    same=(gate.get("capture_invocation")==frame["invocation"] and
          gate.get("capture_candidate")==capture["candidate_id"]==frame["candidate_id"] and
          gate.get("published_artifact")==frame["artifact"] and gate.get("published_handle") and
          all(gate.get(k)==frame[k] for k in ("scene","robot","generation","sensor","sequence","sha256","size",
                                              "host_capture_ns","capture_earliest_ns","capture_latest_ns")))
    samples=[r for r in trace if row["begin_ns"]<=r["t_ns"]<=row["end_ns"] and
             r["instance_id"]==frame["scene"] and r["generation"]==frame["generation"]]
    check=gate.get("check_ns",0)
    hold_delay=None
    if stale:
        outcome=(row["status"]=="failed" and gate.get("allowed") is False and gate.get("hold_confirmed")
                 and gate.get("injected_ms")==2200 and gate.get("age_lower_ns",0)>=2_200_000_000
                 and not row["target_matches"] and any(r.get("in_hold") for r in samples))
        if gate.get("hold_end_ns") and check:
            hold_delay=(gate["hold_end_ns"]-check)/1e6
    else:
        outcome=(row["target_matches"] and gate.get("allowed") and 0<=gate["age_upper_ns"]<=1_500_000_000
                 and any(r.get("tote_pos") and dist(row["position_m"],r["tote_pos"])<=0.001 for r in samples))
    schedules=[r for r in streams["scheduler"] if r.get("invocation") in (frame["invocation"],row["invocation"])]
    registered=(not schedules if group=="Opt2" else len(schedules)==2 and
                {r["task"] for r in schedules}=={"CaptureRGBD","LocateObject"} and
                all(r["registered"] and r["unregistered"] and r["task_class"]==1 for r in schedules))
    counts=(row["vision_accepts"],row["vision_rejects"])
    expected=(int(not stale)+int(row.get("includes_planning",False)),int(stale)) if row["mode"]=="kernel" else (0,0)
    covered={name:sum(row["capture_begin_ns"]<=e["host_received_ns"]<=row["end_ns"] for e in data)
             for name,data in pressure.items()}
    checks=dict(identity=bool(same),observed=bool(samples),outcome=bool(outcome),reservation=registered,
                sensor_lease=bool(gate.get("buffer_released") and gate.get("buffer_handle")),
                mode=gate.get("mode")==row["mode"],kernel_count=counts==expected,pressure=all(covered.values()))
    return dict(verified=all(checks.values()),checks=checks,pressure_samples=covered,hold_ms=hold_delay,
                capture=frame["invocation"],locate=row["invocation"],mode=row["mode"],stale=stale,
                age_ms=gate.get("age_upper_ns",0)/1e6,samples=len(samples),status=row["status"])


def vision(client, guest, trial, spec):
    from vision_receipts_v14 import read_receipts
    generation=client.reset_scene()
    dbrows=read_receipts(guest,"stop-db")
    save(trial/"pilot-storage.json",dbrows)
    assert dbrows and all(x['part']=='pilot' and x['journal']=='wal' and x['synchronous']==2 for x in dbrows)
    offsets={name:len(read_receipts(guest,name)) for name in ("gate","vision","scheduler","pilot-vision","vision-cost")}
    before=client.get_embodied_status()["counters"]
    save(trial/"counters-before.json",before)
    activation=threading.Event()
    rows=[]
    sampler=TrajectorySampler(client,trial/"trajectory.jsonl",hz=25)
    from vision_pressure_v12 import enable_pressure,finish_pressure
    from native_s4_design_chain import pressure_streams
    from audit_full_s4 import common_activity
    loaded=spec["load"]=="S4"
    assert spec["load"] in ("idle","S4") and spec["variant"] in ("user","kernel") and spec["controls"]==[spec["variant"]]
    assert loaded == spec["strict_s4_requested"] == spec["require_transfer_ready"]
    wall_begin=time.time_ns()
    audit={'reset_done_ns':time.monotonic_ns()}
    with ExitStack() as owners:
        if loaded: enable_pressure(owners,client,guest,trial,read(guest/'continue-run.json'),spec,audit)
        sampler.start()
        try:
            time.sleep(.5)
            rows.append(run_case(client,guest,trial,spec['controls'][0],spec['stale'],generation,loaded=loaded))
            time.sleep(.5)
        except Exception:
            sampler.stop()
            for channel,offset in offsets.items():
                save(trial/(channel+'-partial.json'),read_receipts(guest,channel,skip_lines=offset))
            save(trial/'partial-counters.json',client.get_embodied_status()['counters'])
            raise
        else:
            sampler.stop()
        r,=rows
        audit['end_ns']=r['end_ns']
        if loaded: finish_pressure(trial,audit)
    after=client.get_embodied_status()["counters"]
    save(trial/"counters-after.json",after)
    streams={}
    for name,offset in offsets.items():
        streams[name]=read_receipts(guest,name,skip_lines=offset)
        save(trial/(name+"-window.json"),streams[name])
    trace=lines(trial/"trajectory.jsonl")
    if loaded:
        live=pressure_streams(trial)
        original_common=common_activity(dict(execution_id=r['invocation'],skill_name="CaptureRGBD+LocateObject",
            submit_monotonic_ns=r['capture_begin_ns'],terminal_observed_monotonic_ns=r['end_ns']),live)
        from vision_buffer_samples import with_witnesses
        live=with_witnesses(trial,live)
        common=common_activity(dict(execution_id=r['invocation'],skill_name="CaptureRGBD+LocateObject",
            submit_monotonic_ns=r['capture_begin_ns'],terminal_observed_monotonic_ns=r['end_ns']),live)
        ends={k:read(trial/('background-'+k)/'end.json') for k in live}
        drained=all(ends[k]['released'] for k in ('buffer','cpu','planning')) and ends['browser']['closed'] and ends['browser']['ok']
        jobs=ends['planning']['last']['jobs']
        workers=jobs>0 and all(after[k]-before[k]==jobs for k in ('accel_worker_grants','accel_worker_finishes','accel_terminal'))
        continuity=read(trial/"background-browser/host-power-event.json")["uninterrupted"]
        coverage=common["verified"]
    else:
        from studio_host_power import collect
        power=collect(wall_begin,time.time_ns())
        save(trial/"host-power.json",power)
        continuity=power["verified"] and power["uninterrupted"]
        live={}
        jobs=0
        original_common=common=None
        drained=not any(trial.glob("background-*"))
        workers=all(after[k]==before[k] for k in ("accel_worker_grants","accel_worker_finishes","accel_terminal"))
        coverage=drained and workers
    audits=[audit_case(r,streams,trace,spec["group"],live) for r in rows]
    no_motion=not (trial/"host-command-receipts.jsonl").exists() or not lines(trial/"host-command-receipts.jsonl")
    displacement=max(dist(s["base_pos"],trace[0]["base_pos"]) for s in trace)
    balanced=all(before[k]==after[k] for k in ("buffer_objects","buffer_closing_bytes","buffer_used_sensor","registered","accel_used_slots"))
    checks=dict(pairs=len(audits)==1 and all(a["verified"] for a in audits),no_commands=no_motion,
                steady_base=displacement<.0001,balanced=balanced,drained=drained,workers=workers,common=coverage,continuous=continuity)
    return dict(passed=all(checks.values()),checks=checks,cases=audits,generation=generation,common=common,jobs=jobs,original_common=original_common,
                samples=len(trace),max_base_mm=1000*displacement)


def main(work,guest,kind,*,relay=None):
    sys.path[:0]=[str(work),str(work.parent/"D2-hwaccel-verification")]
    cfg=read(guest/"continue-run.json")
    trial=work.parent/cfg["stage"]
    spec=read(work/"ce-validation/jobs"/(trial.name+".json"))
    verdict=dict(spec,passed=False)
    try:
        start=read(trial/"formal-start.json")
        assert start["kernel"]==spec["kernel"]
        assert start["resources"]==dict(vcpu=1,mib=4096,solver_wall_s=3,acceleration="kvm")
        assert read(trial/"seed-storage.json")["top_sha256"]==spec["seed_image"]
        assert ("periodic-control-accounting" in cfg["mechanisms"])==(spec["group"]=="Opt1+Opt2")
        cls=SemanticClient
        if spec.get("studio_session"):
            from native_studio_session import ExecutionSessionClient
            assert kind=="loadedstop" and spec["revision"]=="stop-atomic-v1"
            cls=ExecutionSessionClient
        client=cls("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:"+str(cfg["physics_port"]),
                              "admin",(guest/"admin-password").read_text().strip(),target="starry",timeout=40)
        client.login()
        client.instance_id=start["scene"]
        if kind=="pilotdrop":
            from native_pilot_drop import measure
            verdict.update(measure(work,guest,client,trial,spec,relay))
        elif kind=="vision":
            verdict.update(vision(client,guest,trial,spec))
        elif kind=="p2a":
            from native_p2a_measurement import workflow
            verdict.update(workflow(client,guest,trial,spec))
        elif kind=="motion":
            assert start["formal"] == spec["formal"] and spec["protocol"]=="matched-vision-v1"
            assert spec["stale"] and spec["variant"]==start["gate"] and start["initial_gate"]=="kernel"
            assert spec["delay_ms"]==start["delay_ms"]==2200 and spec["limit_ms"]==start["limit_ms"]==1500
            verdict.update(vision(client, guest, trial, spec))
        elif kind=="arm":
            from native_arm_measurement import arm
            verdict.update(arm(client,guest,trial,spec))
        elif kind=="gripper":
            from native_s4_gripper_block import run_block
            verdict.update(run_block(work,guest,trial,trial,spec,client=client))
        elif kind=="loadedstop":
            from native_loaded_stop import loaded_stop
            try:
                verdict.update(loaded_stop(client,guest,trial,spec))
            finally:
                if spec.get("studio_session"):
                    session=client.execution_receipt()
                    save(trial/"studio-session.json",session)
                    verdict["session_verified"]=session["verified"]
                    if not session["verified"]:
                        verdict["passed"]=False
                if spec["revision"] in ("stop-trace-v1","stop-wal-v1","stop-atomic-v1"):
                    from vision_receipts_v14 import read_receipts
                    save(trial/"guest-stop-timing.json",read_receipts(guest,"stop-trace"))
                    if spec["revision"] in ("stop-wal-v1","stop-atomic-v1"):
                        db=read_receipts(guest,"stop-db")
                        save(trial/"guest-stop-db.json",db)
                        modes={z["part"] for z in db}
                        ok=modes=={"pilot","execution"} and all(z["journal"]=="wal" and z["synchronous"]==2 for z in db)
                        verdict["journal_verified"]=ok
                        if not ok:
                            verdict["passed"]=False
                        if spec["revision"]=="stop-atomic-v1":
                            traces=json.loads((trial/"guest-stop-timing.json").read_text())
                            active=[x for x in traces if x["Part"]=="mujoco"]
                            checks=[x for x in lines(trial/"host-stop-timing.jsonl") if x["Part"]=="stop_command"]
                            valid=len(active)==len(checks)==1 and active[0]["ID"]==checks[0]["ID"]
                            if valid:
                                at=active[0]["At"]
                                row=checks[0]
                                valid=("bound" in at and "get" not in at and "post" in at
                                       and "validated" in row["At"] and row["generation"]==verdict.get("generation")
                                       and row["scene"]==start["scene"] and row["robot"]==client.robot_id)
                            verdict["atomic_verified"]=valid
                            if not valid:
                                verdict["passed"]=False
        elif kind=="posture":
            from native_posture_measurement import posture
            verdict.update(posture(client,guest,trial,spec))
        else:
            from native_navigation_measurement import navigation
            verdict.update(navigation(client,guest,trial,spec))
    except Exception as error:
        verdict.update(error=type(error).__name__,
                       frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(error.__traceback__)])
    finally:
        save(trial/"measurement.json",verdict)
        if not (trial/"exp_a/scene-release.json").is_file():
            release_native_trial(work,guest,trial)
    return verdict["passed"]


if __name__=="__main__":
    w,g,k=sys.argv[1:]
    raise SystemExit(0 if main(Path(w).resolve(),Path(g).resolve(),k) else 1)
