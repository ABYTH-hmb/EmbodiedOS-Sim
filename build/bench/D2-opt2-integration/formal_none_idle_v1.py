"""Exp-C S5 isolated simulation, original none arm, one invocation and one dispatch.
The experiment deliberately omits only the historical pre-skill age decision.
Normal in-skill perception, motion and emergency protection remain unchanged.
"""
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common
from exp_c_vision_aoi import run_stall_gate_trials
from studio_host_power import collect


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2)


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def position(snap, robot):
    entity, = [r for r in snap['robots'] if r['robot_id'] == robot]
    p = entity['base_pose']['position']
    assert len(p) >= 2 and all(math.isfinite(x) for x in p)
    return p[:2]


def measure(client, guest, trial, spec):
    from vision_receipts_v14 import read_receipts
    assert __debug__ and spec['load'] == 'idle' and spec['scenario'] == 'S5'
    assert spec['formal'] and not spec['qualification_only'] and spec['variant'] == 'none' and spec['controls'] == ['none']
    assert spec['delay_ms'] == 2200 and spec['stale'] and not spec['strict_s4_requested']
    cfg = read(guest/'continue-run.json')
    proc = read(trial/'private-runtime.json')
    assert client.target == 'starry' and client.instance_id and cfg['stage'] == trial.name
    assert client.runtime_url == 'http://127.0.0.1:'+str(proc['port']) and proc['port'] == cfg['physics_port']
    assert client.studio_url == 'http://127.0.0.1:'+str(cfg['port'])
    assert read(trial/'qemu-identity.json')['kvm_device_open']
    assert (Path('/proc')/str(proc['pid'])).is_dir() and 'runtime-overlay' in str(proc['overlay'])
    assert (guest/'run/console.sock').is_socket()
    start=read(trial/'formal-start.json')
    assert start['gate']=='kernel' and start['delay_ms']==0 and start['guest_pid']==int((guest/'run/pid').read_text())
    assert start['load']=='idle' and start['scenario']=='S5'
    assert not client.get_device().get('current_execution_id')
    assert (client.ability_timeout, client.exec_timeout) == (120, 600)
    expected = common.fixed_skill_steps(client.skill_versions)[0]
    assert expected['skill_name'] == 'semantic-navigation' and expected['id'] == 'source-navigation'
    root = trial/'sensor-series'/'none-stale'
    root.mkdir(parents=True)
    offsets = {k:len(read_receipts(guest,k)) for k in ('vision','gate','scheduler','accel','feedback')}
    sampler = common.TrajectorySampler(client, trial/'trajectory.jsonl', hz=25)
    timing = {}
    scene = client.instance_id
    def snapshot():
        s = client.get_mujoco_snapshot()
        assert s['generation'] == client.generation and s['instance_id'] == scene
        return s
    def counters():
        return client.get_embodied_status()['counters']

    class TracedClient:
        def __getattr__(self,k):
            return getattr(client,k)

        def reset_scene(self):
            assert not timing
            new = client.reset_scene()
            assert new == client.generation and scene == client.instance_id
            timing.update(generation=new, scene=scene, before=counters())
            save(trial/'before.json',timing)
            sampler.start()
            time.sleep(.5)
            return new

        def get_mujoco_snapshot(self):
            s = snapshot()
            timing.setdefault('positions',[]).append(position(s,client.robot_id))
            return s

        def run_ability_debug(self, role, task, inputs, timeout):
            assert 'capture_begin_ns' not in timing
            assert (role, task, inputs) == ('sensor_capture','CaptureRGBD',{'sensor_ids':['camera.rgb','camera.depth']})
            timing.update(capture_begin_ns=time.monotonic_ns(),wall_start=time.time_ns())
            save(root/'capture-intent.json',dict(task=task,inputs=inputs,scene=scene))
            result=client.run_ability_debug(role,task,inputs,timeout=timeout)
            self.capture=result
            timing.update(capture_end_ns=time.monotonic_ns(),capture=result['debug_id'])
            save(root/'capture-terminal.json',dict(status=result['status'],id=result['debug_id']))
            assert result['status']=='succeeded' and result['debug_id']==result['debug']['invocation_id']
            frames=result['debug']['result']['artifact_candidates']
            assert len(frames)==2 and {x['sensor_id'] for x in frames}=={'camera.rgb','camera.depth'}
            assert all(x['generation']==client.generation and x['payload_size']>0 for x in frames)
            self.post_capture=pool.submit(counters)
            timing['stall_start_ns']=time.monotonic_ns()
            return result

        def start_skill_execution(self, name, version, inputs, req):
            now=time.monotonic_ns()
            assert now-timing['stall_start_ns']>=2_200_000_000 and 'submit_ns' not in timing
            assert (name,version,inputs)==(expected['skill_name'],expected['skill_version'],expected['input'])
            assert self.post_capture.done() and client.instance_id==scene
            post=self.post_capture.result()
            assert post['buffer_imported_objects']==timing['before']['buffer_imported_objects']+2
            timing.update(stall_end_ns=now,submit_ns=time.monotonic_ns(),request_id=req)
            save(root/'dispatch-intent.json',dict(timing=timing,skill=expected))
            code,body=client.start_skill_execution(name,version,inputs,req)
            eid=common.extract_execution_id(body)
            timing.update(http_code=code,execution=eid)
            save(root/'dispatch-response.json',dict(code=code,execution=eid))
            assert code in (200,201,202) and eid
            return code,body

        def wait_robot_execution(self, eid, timeout):
            assert eid==timing['execution'] and 'end_ns' not in timing
            raw=client.wait_robot_execution(eid,timeout=timeout)
            ex=raw['execution']
            timing.update(status=ex['status'],end_ns=time.monotonic_ns(),wall_end=time.time_ns())
            save(root/'terminal.json',dict(execution=eid,status=ex['status'],end_ns=timing['end_ns'],
                 server_id=ex.get('id') or ex.get('execution_id'),events=len(raw['events'])))
            return raw

    traced=TracedClient()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            summary=run_stall_gate_trials(traced,'none',1,2.2,1.5,trial.name)
            save(root/'historical.json',summary)
            time.sleep(.5)
        finally:
            if sampler.t_start_ns:
                sampler.stop()
            save(root/'timing.json',timing)
            if hasattr(traced,'post_capture'):
                save(root/'capture-result.json',dict(scene=scene,before=timing['before'],
                       after=traced.post_capture.result(),capture=traced.capture))
    save(root/'after.json',counters())
    save(root/'host-power.json',collect(timing['wall_start'],timing['wall_end']))
    for k,offset in offsets.items():
        save(trial/(k+'-window.json'),read_receipts(guest,k,skip_lines=offset))
    subprocess.run([sys.executable,'-B',str(trial.parent/'D2-opt2-integration/verify_sensor_receipts.py'),
                    str(guest),str(root)],check=True)
    return review(trial,spec)


def review(trial,spec):
    root=trial/'sensor-series/none-stale'
    t=read(root/'timing.json')
    generation,scene=t['generation'],t['scene']
    final=read(root/'terminal.json')
    result=read(root/'historical.json')
    case,=result['samples']
    cap=read(root/'capture-result.json')
    proof=read(root/'verified-camera-artifacts.json')
    frames=read(trial/'vision-window.json')
    cand=proof['candidates']
    depth,=[f for f in frames if f['sensor']=='camera.depth' and f['invocation']==t['capture']]
    for sensor in ('camera.rgb','camera.depth'):
        frame,=[v for v in frames if v['sensor']==sensor and v['invocation']==t['capture']]
        a,=[v for v in cand if v['sensor_id']==sensor]
        base=Path(a['exchange_path']).name
        r=proof['kernel_receipts'][base]
        assert frame['candidate_id']==a['candidate_id'] and frame['sequence']==a['sequence']
        assert frame['artifact']==a['exchange_path'] and frame['sha256']==r['sha256']==proof['published_sha256'][base]
        assert frame['scene']==scene and frame['generation']==generation==a['generation']
        assert frame['size']==a['payload_size']==r['sensor_bytes'] and r['released'] and r['lease'] and r['handle']
    trace=records(trial/'trajectory.jsonl')
    pre=[v for v in trace if t['capture_begin_ns']<=v['t_ns']<t['submit_ns']]
    live=[v for v in trace if t['submit_ns']<=v['t_ns']<=t['end_ns']]
    begin,end=t['positions']
    drift=math.dist(begin,end)*1000
    peak=max(math.dist(begin,v['base_pos'][:2]) for v in live)*1000
    still=max(math.dist(begin,v['base_pos'][:2])for v in pre)*1000
    commands=records(trial/'host-command-receipts.jsonl')
    sched=read(trial/'scheduler-window.json')
    profiles=[v for v in sched if v.get('invocation')==t['capture']]
    newer=read(root/'after.json')
    counts={k:newer[k]-t['before'][k] for k in ('vision_frame_accepts','vision_frame_rejects',
                   'buffer_imported_objects','accel_terminal','accel_worker_grants','accel_worker_finishes')}
    stall=(t['stall_end_ns']-t['stall_start_ns'])/1e6
    power=read(root/'host-power.json')
    desired=read(root/'dispatch-intent.json')['skill']['input']
    target=desired['target']['pose']['position_m'][:2]
    miss=math.dist(end,target)
    checks=dict(stall=stall>=2200 and t['submit_ns']-depth['host_capture_ns']>=2200000000,
      capture=case['capture_status']=='succeeded' and proof['execution']==t['capture']==cap['capture']['debug_id'],
      original_method=result['sar'] is None and case['gate_blocked'] is False and case['gate_mode']=='none',
      terminal=case['execution_id']==final['execution']==t['execution'] and final['server_id'] in (None,t['execution'])
             and case['execution_status']==final['status']==t['status']=='completed',
      trajectory=bool(pre and live) and all(v['instance_id']==scene and v['generation']==generation for v in trace),
      drift=abs(drift-case['stale_drift_mm'])<1e-5 and peak>1 and drift>1 and still<.1,
      arrival=miss<=desired['arrival_radius_m'],
      commands=bool(commands) and all(r['scene']==scene and r['generation']==generation and r['robot']==depth['robot']
               and t['submit_ns']<=r['received_ns']<=t['end_ns'] for r in commands),
      reserved=(len(profiles)==1 and profiles[0]['registered'] and profiles[0]['unregistered'] and profiles[0]['task_class']==1)
               if spec['group']=='Opt1+Opt2' else not sched,
      balanced=all(t['before'][k]==newer[k]for k in ('registered','buffer_objects','buffer_closing_bytes','buffer_used_sensor','accel_used_slots')),
      continuous=power['verified'] and power['uninterrupted'])
    return dict(passed=all(checks.values()),checks=checks,execution=t['execution'],capture=t['capture'],
        status=t['status'],stall_ms=stall,depth_sequence=depth['sequence'],depth_sha256=depth['sha256'],
        age_at_submission_ms=(t['submit_ns']-depth['host_capture_ns'])/1e6,commands=len(commands),
        navigation_s=(t['end_ns']-t['submit_ns'])/1e9,drift_mm=drift,peak_mm=peak,arrival_error_mm=miss*1000,
        pre_motion_mm=still,samples=len(trace),counters=counts,sar=None,
        scope='Historical skill release only. No command-to-source-frame attribution. In-skill safety remains active.')
