from pathlib import Path
import json, os, signal, statistics, subprocess, sys, time, urllib.request
w=Path(__file__).resolve().parent;guest=Path(sys.argv[1]);label=sys.argv[2] if len(sys.argv)>2 else 'stale-motion'
def read(p):return json.loads(p.read_text())
def save(p,v):
    with p.open('x') as f:json.dump(v,f,indent=2,ensure_ascii=False)
cfg=read(guest/'continue-run.json');out=w.parent/cfg['stage'];port=cfg['physics_port']
box=int(sys.argv[3]) if len(sys.argv)>3 else None
root=out
box_args=[]
if box is not None:
    assert box in (1,2) and label=="normal-only" and root.name.startswith("D2-formal-chain-idle-")
    out=root/f"box-{box:02}"
    box_args=[str(box)]
    hostlog=root/"host-command-receipts.jsonl"
    host_begin=hostlog.stat().st_size if hostlog.exists() else 0
gated='vision-frame-gate' in cfg['mechanisms'];proof=read(out/'verified-camera-artifacts.json');physics_pid=read(out/'private-runtime.json')['pid']
def state():
    net=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with net.open(f'http://127.0.0.1:{port}/api/v1/runtime',timeout=6) as f:return json.load(f)
assert state()['active_instance_id']==proof['scene']
def run(name,*args):subprocess.run([sys.executable,'-Bu',str(w/name),*map(str,args)],check=True)
def valid(e):
    return (0<e['host_capture_ns']<=e['host_serve_ns'] and 0<e['capture_earliest_ns']<=e['capture_latest_ns']<=e['guest_receive_ns'] and e['capture_latest_ns']-e['capture_earliest_ns']==e['guest_receive_ns']-e['guest_request_ns'])
sys.path.insert(0,str(w.parent/'D2-hwaccel-verification'))
from settling import calculate
if gated and label!='normal-only':run('check_stale_motion.py',guest,label)
if label=='normal-only':assert 'ability-scheduler' in cfg['mechanisms'] or (out/'formal-start.json').is_file()
with (out/'worker-observer.log').open('x') as log:
    observer=subprocess.Popen([sys.executable,'-Bu',str(w/'observe_worker_ids.py'),str(guest),*box_args],stdout=log,stderr=subprocess.STDOUT)
    try:
        run('transport_sensor.py',guest,*box_args)
        observer.wait(timeout=45)
        assert observer.returncode==0
    finally:
        if observer.poll() is None:observer.terminate();observer.wait()
if box is not None:
    # Keep the complete scene and guest live between boxes, and isolate this box's host commands.
    assert state()['active_instance_id']==proof['scene']
    with (out/'host-command-receipts.jsonl').open('xb') as target:
        if hostlog.is_file():
            with hostlog.open('rb') as source:
                source.seek(host_begin);target.write(source.read())
else:
    assert read(out/'exp_a/scene-release.json')['scene_released'] and not state()['active_instance_id']
    proc=Path('/proc',str(physics_pid))
    assert proc.exists() and b'plugin-mujoco' in (proc/'cmdline').read_bytes()
    assert ('PLUGIN_MUJOCO_PORT='+str(port)).encode() in (proc/'environ').read_bytes().split(b'\0')
    assert ('PYTHONPATH='+str(guest/'runtime-overlay')).encode() in (proc/'environ').read_bytes().split(b'\0')
    os.kill(physics_pid,signal.SIGTERM)
    for _ in range(100):
        if not proc.exists() or (proc/'stat').read_text().split(') ',1)[1][0]=='Z':break
        time.sleep(.2)
raw=read(out/'transport/round-01/result.json')['s3_live_ai'];rows=read(out/'vision-during-transport.json');events=[json.loads(s) for s in (out/'ability-invocations.jsonl').read_text().splitlines()]
if (out/'formal-start.json').exists() and not raw.get('workflow_id') and raw.get('prompt_submitted'):
    sys.path.insert(0,str(Path('scripts/bench').resolve()))
    from submitted_model_failure import model_failure
    failure=model_failure(out)
    if failure:
        save(out/'model-failure-evidence.json',failure)
        print('Submitted model request failed before workflow creation',failure['model_run'],flush=True)
        sys.exit(0)
executions={s['execution_id'] for t in raw['tasks'] for s in t['subtasks'] if s.get('execution_id')}
by_id={e['invocation_id']:e['execution'] for e in events if e['workflow']==raw['workflow_id'] and e['ability_task']=='CaptureRGBD' and e['execution'] in executions}
with (out/'transport/round-01/s3-trajectory.jsonl').open() as f:gens={json.loads(line)['generation'] for line in f}
times=[]
for r in rows:
    r['business_execution']=by_id.get(r['invocation'])
    times.append((r['guest_receive_ns']-r['guest_request_ns'])/1e6)
stats=read(out/'transport-mechanisms.json')
gate_rows=read(out/'gate-during-transport.json') if gated else []
gate_imports=sum(bool(r.get('buffer_handle')) for r in gate_rows)
ok=bool(rows and set(by_id)=={r['invocation'] for r in rows} and len(rows)+gate_imports==stats['after']['buffer_imported_objects']-stats['before']['buffer_imported_objects'] and all(valid(r) and r['business_execution'] and r['scene']==proof['scene'] and r['generation'] in gens for r in rows))
s=calculate(out/'transport/round-01/s3-trajectory.jsonl');p=raw.get('physical') or {}
passed=bool(raw['status']=='completed' and len(executions)==4 and all(a['status']=='completed' for t in raw['tasks'] for a in t['subtasks']) and s['lifted_dual_contact_at_least_1s'] and s['released_for_at_least_1s'] and p.get('end_grippers_released') and s['final_xy_mm']<=5)
save(out/'clock-workflow-validation.json',dict(workflow=raw['workflow_id'],clock_verified=ok,physical_pass=passed,elapsed_s=raw['e2e_wct_s'],settling=s,physical=p,frame_count=len(rows),time_uncertainty_ms_median=statistics.median(times) if times else None,frames=rows))
print('Physical',passed,'source clock',ok,'frames',len(rows),flush=True)

if 'periodic-control-accounting' in cfg['mechanisms']:
    run('verify_control_periods.py',out)
elif 'ability-scheduler' in cfg['mechanisms']:run('validate_scheduled_transport.py',out)
if 'grasp-clearance-reobservation' in cfg['mechanisms']:
    run('validate_gated_workflow.py',out,'--archive-all-fresh-comparator')
    subprocess.run([sys.executable,'scripts/bench/verify_grasp_reobservation.py',str(out),'--out',str(out/'grasp-reobservation-verification.json'),*(['--chain'] if box is not None else []),*(['--review-route-retry'] if box is not None and cfg.get('review_held_route_retry') is True else [])],check=True)
elif gated:run('validate_gated_workflow.py',out)
