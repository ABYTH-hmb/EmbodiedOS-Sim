"""Present a real delayed depth frame to the native FollowRoute command boundary."""
from pathlib import Path
import json, math, os, secrets, socket, sys, time
from scheduler_receipts import read_receipts
sys.path.insert(0, 'scripts/bench')
from common import SemanticClient, TrajectorySampler
from exp_a_latency import default_ability_cases

guest=Path(sys.argv[1]);cfg=json.loads((guest/'continue-run.json').read_text())
out=Path('build/bench')/cfg['stage'];label=sys.argv[2] if len(sys.argv)>2 else 'stale-motion'
assert label=='stale-motion' or (label.startswith('stale-motion-r') and label[len('stale-motion-r'):].isdigit())
trial=out/label;trial.mkdir()
def put(n,v):
    with (trial/n).open('x') as f:json.dump(v,f,indent=2,ensure_ascii=False)
c=SemanticClient('http://127.0.0.1:'+str(cfg['port']),'http://127.0.0.1:'+str(cfg['physics_port']),'admin',(guest/'admin-password').read_text().strip(),target='starry')
c.login()
ready=json.loads((out/'exp_a/fault-ready.json').read_text())
assert c.runtime('GET','/api/v1/runtime')['active_instance_id']==ready['scene_id']
c.instance_id=ready['scene_id']
snap=c.get_mujoco_snapshot()
robots = {robot['robot_id']: robot for robot in snap['robots']}
assert snap['instance_id'] == c.instance_id and c.robot_id in robots
assert len(robots[c.robot_id]['base_pose']['position']) == 3
plan=next(v for v in default_ability_cases() if v['task_name']=='PlanRoute')
pr=c.run_ability_debug(plan['role'],plan['task_name'],plan['input'],timeout=90);put('plan.json',pr)
assert pr['status']=='succeeded'
args={k:v for k,v in plan['input'].items() if k!='target'}
args['route_ref']=pr['debug']['result']['route_ref']
before=c.get_embodied_status()['counters']
sampler=TrajectorySampler(c,trial/'trajectory.jsonl',hz=25)
sampler.start()
try:
    time.sleep(.35)
    assert sampler.samples and all(row['instance_id']==c.instance_id and row['tote_observed'] and row['joints'] for row in sampler.samples), "Missing live pre-command trajectory"
    requested=time.monotonic_ns()
    move=c.run_ability_debug('navigation','FollowRoute',args,timeout=90);put('motion.json',move)
    acknowledged=time.monotonic_ns()
    time.sleep(1.15)
finally:
    rows=sampler.stop()
after=c.get_embodied_status()['counters']
receipt=read_receipts(guest,'gate')
put('receipts.json',dict(before=before,after=after,rows=receipt))
matches=[r for r in receipt if r['invocation']==move['debug']['invocation_id'] and r['boundary']=='motion']
assert len(matches)==1,matches
r=matches[0];first=rows[0]
dx=max(math.dist(first['base_pos'],v['base_pos']) for v in rows)
yaw=max(abs(math.atan2(math.sin(v['base_yaw']-first['base_yaw']),math.cos(v['base_yaw']-first['base_yaw']))) for v in rows)
sink=out/'host-command-receipts.jsonl'
host=[json.loads(line) for line in sink.read_text().splitlines()] if sink.exists() else []
accepted=[e for e in host if e['command']==r['reference'] and e['scene']==r['scene']]
delta=after['vision_frame_rejects']-before['vision_frame_rejects']
gap=max((b['t_ns']-a['t_ns'])/1e9 for a,b in zip(rows,rows[1:]))
ok=bool(move['status'] in ('failed','rejected') and len({v['generation'] for v in rows})==1 and r['injected_ms']==2200 and r['age_lower_ns']>1500000000 and not r['allowed'] and r['hold_confirmed'] and delta==1 and not accepted and dx<=.001 and yaw<=.005 and rows[-1]['in_hold'] and rows[0]['t_ns']<=requested<=acknowledged<=rows[-1]['t_ns'] and gap<=.5)
put('verification.json',dict(passed=ok,invocation=r['invocation'],command=r['reference'],frame=r['sequence'],scene=r['scene'],generation=r['generation'],age_lower_ns=r['age_lower_ns'],age_upper_ns=r['age_upper_ns'],kernel_reject_delta=delta,hold_confirmed=r['hold_confirmed'],hold_roundtrip_ns=r['hold_end_ns']-r['hold_begin_ns'],max_base_mm=1000*dx,max_yaw_mrad=1000*yaw,samples=len(rows),max_gap_s=gap,host_matching_motion_commands=len(accepted)))
assert ok,"Stale decision or physical hold was not verified"
with (out/'stale-evidence.json').open('x') as f:json.dump(dict(verified_trial=label),f)
# Remove only the fault injection; kernel gating stays enabled for normal transport.
nonce='CLEARED'+secrets.token_hex(4);path='/etc/embodied-platform/vision-gate.json'
cmd=f"""printf '%s' '{{"mode":"kernel"}}' > {path}.next && mv {path}.next {path} && echo {nonce[:5]}'{nonce[5:]}'"""
channel=guest/'run/console.sock';pid=int((guest/'run/pid').read_text())
assert os.fsencode(channel) in (Path('/proc')/str(pid)/'cmdline').read_bytes()
with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(2);sock.connect(str(channel));sock.sendall(b"\x15"+cmd.encode()+b"\n")
    buf=b"";end=time.monotonic()+15
    while time.monotonic()<end:
        try:buf+=sock.recv(8192)
        except socket.timeout:continue
        if nonce.encode() in buf.splitlines():break
    else:raise RuntimeError("Could not verify kernel-only policy restoration")
print("Real stale FollowRoute rejected and physical hold verified",flush=True)
