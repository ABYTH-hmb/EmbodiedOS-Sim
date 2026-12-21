"""Matched single-navigation and control probes. One sealed guest per qualification."""
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import time

import common
from audit_trajectory_clock import inspect
from current_native_trial import qemu_runtime_identity
from exp_a_latency import measure_s2_nav
from exp_e_control_smoothness import run_control_round
from native_measurement import read, save, lines
from native_navigation_measurement import check_acquisition
from scheduler_receipts import read_receipts

def navigation_periods(loop,native,combined):
    points=loop["samples"]
    period=loop['interval_ns']
    assert len(points)>1 and period==20_000_000 and not loop['carried']
    jobs=[v for v in native if v['scope']=='control_period' and v['invocation']==loop['invocation'] and v['tid']==loop['tid']]
    reserves=[v for v in native if v['scope']=='reservation' and v['invocation']==loop['invocation']]
    io=check_acquisition(loop,points,True)
    ordered=all(0<p['release_ns']<=p['wake_ns']<=p['start_ns']<=p['finish_ns']and p['thread_cpu_ns']>=0 for p in points)
    periodic=all(y['release_ns']-x['release_ns']==period*(1+x.get('skipped',0))for x,y in zip(points,points[1:]))
    matched=(not native)
    if combined:
        matched=bool(reserves and all(x['registered']and x['unregistered']for x in reserves)and len(jobs)==len(points)
            and all(j['begun']and j['ended']and j['release_ns']==x['release_ns']and j['start_ns']<=x['start_ns']<=x['finish_ns']<=j['end_ns']for j,x in zip(jobs,points)))
    elapsed=[(x['finish_ns']-x['release_ns'])/1e6 for x in points]
    return dict(verified=bool(ordered and periodic and matched and io['verified']and points[-1]['status']=='succeeded'),
        invocation=loop['invocation'],tid=loop['tid'],jobs=len(jobs),reservations=len(reserves),samples=len(points),ordered=ordered,
        periodic=periodic,matched=matched,io=io,over_20ms=sum(t>20 for t in elapsed),skipped=sum(x.get('skipped',0)for x in points),
        max_response_ms=max(elapsed))

def enable_pressure(owners, client, guest, trial, cfg, spec, audit):
    """Activate the matched four loads after reset, outside the original timers."""
    import threading
    from s4_buffer_host import BufferPressure, BatchPlanning, CpuContention
    from s4_studio_browser import StudioBrowser
    from native_s4_design_chain import pressure_streams
    ref=read(trial.parent/spec["reference_workflow"]/"fixed-result.json")
    assert ref["passed"] and ref["group"]==spec["group"] and ref["batch_size"]==spec["batch_size"]==24
    snap=client.get_mujoco_snapshot()
    assert snap["generation"]==client.generation and snap["instance_id"]==client.instance_id
    active=threading.Event()
    loads=[BufferPressure(guest,trial,reuse_pending=True),
           BatchPlanning(guest,trial,snap,client.instance_id,client.robot_id,ref,24),
           CpuContention(guest,trial)]
    for item in loads:
        item.activation=active
        owners.enter_context(item)
    owners.enter_context(StudioBrowser(client,cfg['port'],trial,client.instance_id))
    deadline=time.monotonic()+60
    active.set()
    for item in loads:
        item.wait_ready(deadline)
    while not all(pressure_streams(trial).values()):
        if time.monotonic()>deadline:
            raise TimeoutError("Missing a live pressure sampler")
        time.sleep(.1)
    audit["pressure_ready_ns"]=time.monotonic_ns()
    save(trial/'pressure-ready.json',dict(generation=client.generation,scene=client.instance_id,
        after_reset_ns=audit["reset_done_ns"],ready_ns=audit["pressure_ready_ns"]))


def finish_pressure(trial,audit):
    """Observe the trailing sampler bracket without changing any measurement."""
    from native_s4_design_chain import pressure_streams
    limit=time.monotonic()+15
    while time.monotonic()<limit:
        streams=pressure_streams(trial)
        if all(v and v[-1].get("host_request_ns",v[-1]["host_received_ns"])>=audit["end_ns"] for v in streams.values()):
            break
        time.sleep(.25)


def verify_pressure(trial,audit,native,found,client,prior,after,stage):
    from audit_full_s4 import common_activity
    from native_s4_design_chain import pressure_streams
    from native_s4_matched_abilities import navigation_images
    from native_s4_route_block import call_pressure_windows
    streams=pressure_streams(trial)
    nav=dict(invocation=audit["execution_id"],begin_ns=audit["nav_submit_ns"],end_ns=audit["wait_end_ns"])
    calls=[nav,*audit["abilities"]]
    bracket=call_pressure_windows(calls,streams)
    common=common_activity(dict(execution_id=nav["invocation"],skill_name="semantic-navigation",
        submit_monotonic_ns=nav["begin_ns"],terminal_observed_monotonic_ns=nav["end_ns"]),streams)
    ends={k:read(trial/("background-"+k)/"end.json") for k in streams}
    bg=ends["planning"]["last"]["jobs"]
    held=ends["buffer"]["last"]
    loads=len(native["accel"])
    gates=native["gate"]
    images=navigation_images(found,native["vision"],stage["scene"],audit["generation"],client.robot_id)
    checks=dict(
        initialized=audit["reset_done_ns"]<=audit["pressure_ready_ns"]<=audit["begin_ns"]<=nav["begin_ns"],
        continuous=read(trial/"background-browser/host-power-event.json")["uninterrupted"],
        navigation=common["verified"], calls=bool(bracket) and all(z["verified"]for z in bracket),
        drained=all(ends[k]["released"]for k in ("buffer","cpu","planning")) and ends["browser"]["closed"] and ends["browser"]["ok"],
        accounted=bool(bg and loads and all(after[k]-prior[k]==bg+loads for k in
                    ("accel_worker_grants","accel_worker_finishes","accel_terminal")) and all(x["reaped"]for x in native["accel"])),
        balanced=all(prior[k]==after[k] for k in ("registered","registration_rejects","buffer_used_sensor",
                              "buffer_objects","accel_used_slots","buffer_closing_bytes","buffer_job_leases")),
        depth=bool(gates and len({e["buffer_handle"] for e in gates})==len(gates) and all(
            e["allowed"] and e["sensor"]=="camera.depth" and e["mode"]=="kernel" and e["scene"]==stage["scene"]
            and e["generation"]==e["expected_generation"]==audit["generation"] and e["buffer_released"] and e["size"]>0
            and len(e["sha256"])==64 and 0<=e["age_upper_ns"]<=1_500_000_000 for e in gates)),
        images=bool(images["verified"] and held["acquired"]==held["released"]>0 and
            after["buffer_imported_objects"]-prior["buffer_imported_objects"]==held["acquired"]+len(gates)+images["imports"] and
            after["vision_frame_accepts"]-prior["vision_frame_accepts"]==len(gates) and
            after["vision_frame_rejects"]==prior["vision_frame_rejects"]))
    proof=dict(checks=checks,verified=all(checks.values()),navigation=common,brackets=bracket,
               foreground_jobs=loads,background_jobs=bg,buffer_acquired=held["acquired"],images=images)
    save(trial/"pressure-check.json",proof)
    return proof


def motion(client,guest,trial,spec):
    assert __debug__ and spec['protocol']=='matched-motion-v1' and spec['profile']=='matched-cohort-v1'
    if spec['formal']:
        assert trial.name.startswith('D2-formal-motion-') and trial.name==spec['directory']
        order=read(trial.parent/'D2-opt2-integration/matched-motion-formal-order.json')
        # Keep the reference identity and full current-run registration distinct.
        w=trial.parent/'D2-opt2-integration'
        ctl=order['runs'][spec['index']-1]
        assert order['profile']==spec['profile'] and ctl==read(w/'ce-validation/jobs'/(spec['reference_trial']+'.json'))
        assert ctl['directory']==spec['reference_trial'] and ctl['kernel']==spec['control_kernel']
        assert all(spec[k]==v for k,v in ctl.items() if k not in ('registered','directory','kernel','source_sha256','clock','vcpu'))
        reg=w/'postcompare/serial-v135/typed218/motion.json'
        state=read(w/'postcompare/state.json');ledger=state['serial218']
        assert state['current_trial']==ledger['running']==trial.name and ledger['phase']=='running' and ledger['stage']=='motion'
        assert hashlib.sha256(reg.read_bytes()).hexdigest()==ledger['order_sha']
        assert spec['family']=='motion' and 1<=spec['ordinal']<=40 and spec==read(reg)['runs'][spec['ordinal']-1]
        assert spec['directory']==ctl['directory'].replace('-opt12-cycles-','-v218a-opt12-cycles-')
        assert spec['kernel']==state['core212a']['kernel'] and spec['seed_image']==ctl['seed_image']
        assert spec['source_sha256'][str(Path(__file__).resolve())]==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    else:
        assert trial.name.startswith('D2-qual-motion-')
    assert spec['calls']==1 and spec['revision']=='nav-v5'
    assert all(hashlib.sha256(Path(k).read_bytes()).hexdigest()==v for k,v in spec['source_sha256'].items())
    stage=read(trial/'formal-start.json')
    cfg=read(guest/'continue-run.json')
    joint=spec['group']=='Opt1+Opt2'
    assert ('ability-scheduler'in cfg['mechanisms'])==joint
    assert {'worker-accel','sensor-buffer-import','vision-frame-gate'}<=set(cfg['mechanisms'])
    assert stage['ablation']==0 and stage['gate']=='kernel' and stage['delay_ms']==0
    assert stage['formal']==spec['formal'] and stage['load']==spec['load'] in ('idle','S4') and stage['experiment']==spec['design']
    assert spec['design']in ('A','E') and stage['scene']==client.instance_id
    machine=qemu_runtime_identity(stage['guest_pid'])
    assert machine['kvm_vm_open']and machine['vcpu_handles']==['0','1'] and spec['vcpu']==2 and ctl['vcpu']==1
    assert not client.get_device().get('current_execution_id')
    design=spec['design']
    prior=client.get_embodied_status()['counters']
    streams=('accel','gate','scheduler','vision','feedback')
    offsets={k:len(read_receipts(guest,k))for k in streams}
    save(trial/'motion-before.json',dict(counters=prior,offsets=offsets))
    target=common.fixed_skill_steps(client.skill_versions)[0]
    original=common.TrajectorySampler
    class Capture(original):
        def start(self):
            assert not audit.get('begin_ns')and self.interval==.04
            audit.update(begin_ns=time.monotonic_ns(),generation=client.generation)
            return super().start()
        def stop(self):
            stopped=time.monotonic_ns()
            samples=super().stop()
            audit.update(end_ns=stopped)
            if self.out_jsonl is None:
                with (trial/'navigation-trajectory.jsonl').open('x')as fh:
                    for row in samples:fh.write(json.dumps(row)+'\n')
            return samples
    audit=dict(abilities=[])
    load=spec['load']
    assert spec["strict_s4_requested"]==stage["strict_s4_requested"]==(load=="S4")
    reset=client.reset_scene
    submit=client.start_skill_execution
    workloads=ExitStack()
    def reset_for_load():
        assert 'reset_done_ns' not in audit
        gen=reset()
        audit["reset_done_ns"]=time.monotonic_ns()
        if load=="S4":
            enable_pressure(workloads,client,guest,trial,cfg,spec,audit)
        return gen
    def record_submission(*args,**kw):
        assert 'nav_submit_ns' not in audit
        audit["nav_submit_ns"]=time.monotonic_ns()
        return submit(*args,**kw)
    # The original benchmark owns reset, command, sampling, wait policy, and timers.
    # Observe the existing client in the isolated measurement process, without extra submissions.
    wait=client.wait_robot_execution
    def record_execution(eid,*args,**kw):
        assert 'execution_id'not in audit
        audit.update(execution_id=eid,wait_begin_ns=time.monotonic_ns())
        res=wait(eid,*args,**kw)
        audit.update(wait_end_ns=time.monotonic_ns(),execution_status=res['execution']['status'])
        return res
    ability=client.run_ability_debug
    def record_ability(role,task,data,*args,**kw):
        started=time.monotonic_ns()
        reply=ability(role,task,data,*args,**kw)
        ended=time.monotonic_ns()
        dbg=reply.get("debug")or{}
        audit["abilities"].append(dict(role=role,task=task,input=data,begin_ns=started,end_ns=ended,
            invocation=dbg.get("invocation_id"),framework_task=dbg.get("framework_task_id"),
            debug_id=reply.get("debug_id"),status=reply.get("status"),elapsed_s=reply.get("elapsed_s")))
        return reply
    client.reset_scene=reset_for_load
    client.start_skill_execution=record_submission
    client.run_ability_debug=record_ability
    client.wait_robot_execution=record_execution
    common.TrajectorySampler=Capture
    try:
        if design=='A':
            result=measure_s2_nav(client,1,load,trial.name)
            path=trial/'navigation-trajectory.jsonl'
            sample=result['samples'][0]
            passed=sample['ok'] and sample['execution_id']==audit.get('execution_id')
        else:
            path=trial/f'ctrl_{load}_r1.jsonl'
            assert not path.exists()
            result=sample=run_control_round(client,1,load,trial.name,trial)
            passed=all(sample[k]for k in ('nav_ok','set_opening_ok','move_posture_ok'))
        save(trial/'motion-raw.json',result)
        if load=="S4":
            finish_pressure(trial,audit)
    finally:
        client.reset_scene=reset
        client.start_skill_execution=submit
        client.run_ability_debug=ability
        client.wait_robot_execution=wait
        common.TrajectorySampler=original
        try:
            save(trial/'motion-identifiers.json',audit)
        finally:
            workloads.close()
    after=client.get_embodied_status()['counters']
    native={k:read_receipts(guest,k,skip_lines=m)for k,m in offsets.items()}
    save(trial/'motion-after.json',dict(counters=after,streams=native))
    trajectory=lines(path)
    clock=inspect(path)
    calls=lines(trial/'host-command-receipts.jsonl')
    found=client.get_robot_execution(audit['execution_id'])
    assert found['execution']['id']==audit['execution_id']
    events=[dict(sequence=e['sequence'],kind=e['type'],task=p.get('ability_task'),invocation=p.get('invocation_id'),status=p.get('status'))
        for e in found['events'] if (p:=e.get('payload')or{}).get('invocation_id')]
    save(trial/'motion-events.json',events)
    loops=[x for x in native['feedback']if x.get('loop')=='navigation_feedback']
    loop,=loops
    periods=navigation_periods(loop,native['scheduler'],joint)
    gates=[r for r in native['gate'] if r['invocation']==loop['invocation'] and r['reference']==loop['command']]
    host=[h for h in calls if h['command']==loop['command']]
    acc=[r for r in native['accel']if r['task']=='PlanRoute' and any(x['invocation']==r['invocation'] for x in events)]
    scene=stage['scene'];gen=audit['generation']
    tpos=target['input']['target']['pose']['position_m']
    error=1000*math.dist(trajectory[-1]['base_pos'][:2],tpos[:2])
    counters={k:after[k]-prior[k]for k in ('buffer_imported_objects','vision_frame_accepts','vision_frame_rejects','accel_worker_grants','accel_worker_finishes','jobs_completed')}
    checks=dict(original=bool(passed),execution=bool(audit['execution_status']==found['execution']['status']=='completed'
        and any(x['invocation']==loop['invocation'] and x['kind']=='action.terminal' and x['status']=='succeeded' for x in events)),
        clock=not clock['requires_review'],generation=bool(gen>stage['generation']and all(x['instance_id']==scene and x['generation']==gen for x in trajectory)),
        gate=bool(len(gates)==1 and gates[0]['allowed'] and gates[0]['mode']=='kernel' and gates[0]['buffer_released']and gates[0]['runtime_ack']
            and gates[0]['scene']==scene and gates[0]['generation']==gen and counters['buffer_imported_objects']>0 and counters['vision_frame_accepts']>0),
        host=bool(len(host)==1 and host[0]['scene']==scene and host[0]['generation']==gen and audit['begin_ns']<=host[0]['received_ns']<audit['wait_end_ns']),
        planning=bool(acc and all(x['reaped'] and x['callback_status']=='succeeded' for x in acc)
            and counters['accel_worker_grants']==counters['accel_worker_finishes']>0),
        periods=periods['verified'],movement=bool(sample['ttfm_s'] is not None and math.isfinite(error)
            and math.dist(trajectory[0]['base_pos'][:2],trajectory[-1]['base_pos'][:2])>0))
    commands={row["command"] for row in calls}
    motion_gates=[g for g in native["gate"] if g["boundary"]=="motion"]
    checks["physical_sequence"]=len(commands)==len(calls)==len(motion_gates) and all(
        g["allowed"]and g["mode"]=="kernel"and g["runtime_ack"]and g["buffer_released"] and g["generation"]==gen and g["scene"]==scene
        and g["reference"] in commands for g in motion_gates)
    if design=="E":
        acts=audit["abilities"]
        checks["actuators"]=(len(acts)==2 and [r["task"] for r in acts]==["SetOpening","MoveToPosture"] and
            all(r["framework_task"] and r["invocation"] and r["debug_id"]==r["invocation"] and r["status"] in ("succeeded","completed")
                and r["elapsed_s"]>0 for r in acts) and
            audit["wait_end_ns"]<=acts[0]["begin_ns"]<acts[0]["end_ns"]<=acts[1]["begin_ns"]<acts[1]["end_ns"]<=audit["end_ns"]
            and commands=={loop["command"],acts[0]["invocation"]+":tool:0",acts[0]["invocation"]+":tool:1",acts[1]["invocation"]+":command"})
    else:
        checks["only_navigation"]=not audit["abilities"] and commands=={loop["command"]}
    if load=="S4":
        checks["s4"]=verify_pressure(trial,audit,native,found,client,prior,after,stage)["verified"]
    return dict(passed=all(checks.values()),checks=checks,original_passed=bool(passed),audit=audit,
        trace=path.name,clock=clock,periods=periods,metric=sample,endpoint_mm=error,counter_delta=counters,physical_commands=len(calls))
