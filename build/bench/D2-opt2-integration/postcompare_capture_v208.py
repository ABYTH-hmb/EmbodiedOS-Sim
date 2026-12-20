from pathlib import Path
import json, os, sys, time
sys.path.insert(0, 'scripts/bench')
from common import SemanticClient

guest = Path(sys.argv[1])
cfg = json.loads((guest/'continue-run.json').read_text())
out = Path('build/bench') / cfg['stage']
target = out
if len(sys.argv)>2:
    target=Path(sys.argv[2]).resolve(strict=True)
    if target.parent != (out/"sensor-series").resolve():
        raise ValueError("Preflight retry must use an isolated directory in the same trial")
receipt = target / 'capture-result.json'
if receipt.exists():
    raise SystemExit("Trial already recorded")
pid_file = guest/'run/pid'
for _ in range(60):
    if pid_file.exists() and pid_file.read_text().strip().isdigit(): break
    time.sleep(1)
else: raise SystemExit('Guest pid was never published')
boot_pid = int(pid_file.read_text())
for _ in range(240):
    if (out/'exp_a/fault-ready.json').exists(): break
    if not Path('/proc',str(boot_pid)).exists(): raise SystemExit('Guest exited while waiting')
    time.sleep(2)
else: raise SystemExit('Guest did not finish warm-up')
ready = json.loads((out/'exp_a/fault-ready.json').read_text())
assert ready['pid'] == boot_pid
from current_native_trial import qemu_runtime_identity
identity=qemu_runtime_identity(boot_pid)
assert identity['vcpu_handles']==['0','1'] and identity['kvm_vm_open']
assert identity['launch_flags']=={'-machine':'q35','-accel':'kvm','-cpu':'host,+invtsc','-smp':'2','-m':'4G'}
with (target/'qemu-identity.json').open('x') as stream:
    json.dump(identity,stream,indent=2)

c = SemanticClient('http://127.0.0.1:'+str(cfg['port']),"http://127.0.0.1:"+str(cfg.get("physics_port",8036)),'admin',(guest/'admin-password').read_text().strip(),target='starry')
c.login()
assert c.runtime("GET", "/api/v1/runtime")["active_instance_id"] == ready["scene_id"]
# Only a verified pre-submission renderer timeout may request stream readiness.
if out.name.startswith(("D2-formal-design-single-idle-","D2-formal-design-chain-idle-")) and cfg.get("chain_attempt",1)>1:
    work=Path(__file__).resolve().parent
    spec,=[v for v in json.loads((work/"postcompare-language-v208.json").read_text())["runs"]if v["directory"]==out.name]
    assert cfg['chain_attempt']==spec['attempt']==2 and spec['family']=='single-idle' and spec['pair']==1
    assert spec['clock_exclusion_of']+'-a2'==out.name and spec['formal'] and not spec.get('preflight_exclusion_of')
    assert spec['kernel']==cfg['kernel_sha256'] and not (out/'formal-start.json').exists()
    previous=spec.get("preflight_exclusion_of")
    if previous:
        from urllib.request import build_opener, ProxyHandler
        proof=json.loads((work/"ce-validation/reviews"/(previous+"-camera-retirement")/"retirement.json").read_text())
        assert proof["replacement"]==out.name and not proof["prompt_submitted"] and proof["released"]
        assert not (out/"formal-start.json").exists() and not c.get_device().get("current_execution_id")
        net=build_opener(ProxyHandler({}))
        base="http://127.0.0.1:"+str(cfg["physics_port"])+"/api/v1"
        scene=ready["scene_id"]
        assert scene!=proof["evidence"]["scene"] and cfg["physics_port"]!=8036
        with net.open(base+"/scene-instances/"+scene+"/snapshot",timeout=12)as res:
            snap=json.load(res)
        robot,=[r["robot_id"]for r in snap["robots"]]
        frames=[]
        for sensor in ("camera.rgb","camera.depth"):
            began=time.monotonic()
            with net.open(base+"/robots/"+robot+"/sensors/"+sensor+"/frames/latest/content",timeout=15)as res:
                data=res.read()
                assert data and res.status==200 and res.headers["X-Semantic-Instance"]==scene
                assert int(res.headers["X-Semantic-Generation"])==snap["generation"]
                frames.append(dict(sensor=sensor,bytes=len(data),sequence=int(res.headers["X-Semantic-Sequence"]),
                                   seconds=time.monotonic()-began,generation=snap["generation"]))
        with (out/"native-stream-preheat.json").open("x")as fp:
            json.dump(dict(scene=scene,previous=previous,frames=frames),fp,indent=2)
result = dict(scene=ready['scene_id'], before=c.get_embodied_status()['counters'])
try:
    result['capture'] = c.run_ability_debug('sensor_capture','CaptureRGBD',{'sensor_ids':['camera.rgb','camera.depth']},timeout=90)
finally:
    result['after'] = c.get_embodied_status()['counters']
    with receipt.open('x') as f: json.dump(result,f,indent=2,ensure_ascii=False)
print('capture status',result['capture']['status'],'sensor peak',result['after']['buffer_peak_sensor'],flush=True)
