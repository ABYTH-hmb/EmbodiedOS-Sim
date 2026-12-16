from pathlib import Path
import json, os, subprocess, sys
from datetime import datetime
sys.path.insert(0, 'scripts/bench')
from common import SemanticClient
from exp_a_latency import DEFAULT_S3_PROMPT
work = Path('build/bench/D2-hwaccel-verification')
sys.path.insert(0,str(work))
from advance import cred
guest = Path(sys.argv[1])
cfg = json.loads((guest/'continue-run.json').read_text())
stage = cfg['stage']
box=int(sys.argv[2]) if len(sys.argv)>2 else None
if box is not None:
    assert box in (1,2) and stage.startswith("D2-formal-chain-idle-")
    stage += f"/box-{box:02}"
out = work.parent/stage
ready = json.loads((out/'exp_a/fault-ready.json').read_text())
check = json.loads((out/'verified-camera-artifacts.json').read_text())
c = SemanticClient('http://127.0.0.1:'+str(cfg['port']), "http://127.0.0.1:"+str(cfg.get("physics_port",8036)),'admin',
                   (guest/'admin-password').read_text().strip(),target='starry')
c.login()
assert c.runtime('GET','/api/v1/runtime')['active_instance_id']==ready['scene_id']==check['scene']
tag = stage+'/transport'
record = {'started':datetime.now().astimezone().isoformat(), 'before':c.get_embodied_status()['counters']}
scheduled = 'ability-scheduler' in cfg.get('mechanisms', [])
if scheduled:
    from scheduler_receipts import read_receipts
    baseline = read_receipts(guest)
    (out/'scheduler-before-transport.json').write_text(json.dumps(baseline,indent=2))
worker = 'worker-accel' in cfg.get('mechanisms', [])
if worker:
    from scheduler_receipts import read_receipts
    accel_before = read_receipts(guest, 'accel')
    with (out/'worker-before-transport.json').open('x') as f:json.dump(accel_before,f,indent=2)
timed = 'camera-source-clock' in cfg.get('mechanisms', [])
if timed:
    from scheduler_receipts import read_receipts
    vision_before = read_receipts(guest, 'vision')
gated = 'vision-frame-gate' in cfg.get('mechanisms', [])
if gated:
    from scheduler_receipts import read_receipts
    gate_before=read_receipts(guest,'gate')
feedback = 'feedback-observer' in cfg['mechanisms']
if feedback:feedback_before=read_receipts(guest,'feedback')
reobserve = "grasp-clearance-reobservation" in cfg["mechanisms"]
if reobserve:
    dispatch_before = read_receipts(guest,"grasp-dispatch")
    issued_before = read_receipts(guest,"issued-clearance")
with (out/'transport-runner.log').open('x') as log:
    run = subprocess.run([sys.executable,'-Bu',str(work/'chain.py'),'--guest',str(guest),'--tag',tag,
                          '--prompt',DEFAULT_S3_PROMPT,'--rounds','1','--credential-file',str(cred),
                          *(['--verify-robot-model'] if cfg.get('verify_robot_model') else [])],
                         stdout=log,stderr=subprocess.STDOUT)
if (out/'formal-start.json').exists():
    import urllib.request
    start=json.loads((out/'formal-start.json').read_text())
    net=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    endpoint="http://127.0.0.1:"+str(cfg["physics_port"])+"/api/v1/scene-instances/"+start["scene"]
    try:
        with net.open(endpoint,timeout=5) as response:scene=json.load(response)
        end_scene={key:scene[key] for key in ("instance_id","seed","layout","scene_key","generation","state")}
    except OSError as error:
        end_scene={"observation_error":type(error).__name__}
    with (out/'formal-end-scene.json').open('x') as f:json.dump(end_scene,f,indent=2)
record['exit_code'] = run.returncode
record['after'] = c.get_embodied_status()['counters']
record['ended'] = datetime.now().astimezone().isoformat()
with (out/'transport-mechanisms.json').open('x') as f: json.dump(record,f,indent=2)
if scheduled:
    all_rows = read_receipts(guest)
    if all_rows[:len(baseline)] != baseline:
        raise RuntimeError("Worker receipt history changed during transport")
    with (out/'scheduler-during-transport.json').open('x') as f:
        json.dump(all_rows[len(baseline):],f,indent=2)
if worker:
    accel_after = read_receipts(guest, 'accel')
    assert accel_after[:len(accel_before)] == accel_before
    with (out/'worker-during-transport.json').open('x') as f:json.dump(accel_after[len(accel_before):],f,indent=2)
if timed:
    new = read_receipts(guest, 'vision')
    assert new[:len(vision_before)] == vision_before
    with (out/'vision-during-transport.json').open('x') as f:json.dump(new[len(vision_before):],f,indent=2)
if gated:
    receipts=read_receipts(guest,'gate');assert receipts[:len(gate_before)]==gate_before
    with (out/'gate-during-transport.json').open('x') as f:json.dump(receipts[len(gate_before):],f,indent=2)
if feedback:
    feedback_after=read_receipts(guest,'feedback');assert feedback_after[:len(feedback_before)]==feedback_before
    with (out/'feedback-during-transport.json').open('x') as f:json.dump(feedback_after[len(feedback_before):],f,indent=2)
if reobserve:
    for name,initial in [("grasp-dispatch",dispatch_before),("issued-clearance",issued_before)]:
        current=read_receipts(guest,name)
        assert current[:len(initial)]==initial
        with (out/(name+"-transport.json")).open("x") as f:json.dump(current[len(initial):],f,indent=2)
if run.returncode: raise SystemExit(run.returncode)
# Preserve the optional scene recovery produced by the original workflow driver.
if box is None:
    subprocess.run([sys.executable,str(work/'release.py'),str(guest),'--fault-only'],check=True)
