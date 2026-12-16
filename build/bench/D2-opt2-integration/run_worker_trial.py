"""Drive one owned guest through real route work, queue reuse and an S3 transfer."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time

from stage_threads import main as boot
from scheduler_receipts import read_receipts
sys.path.insert(0, 'scripts/bench')
from common import SemanticClient
from exp_a_latency import default_ability_cases
sys.path.insert(0, 'build/bench/D2-hwaccel-verification')
from settling import calculate

work=Path(__file__).resolve().parent
build=work/sys.argv[1]
n=int(sys.argv[2])
def run(name,*args):
    subprocess.run([sys.executable,'-Bu',str(work/name),*map(str,args)],check=True)
def read(path):
    return json.loads(path.read_text())
def save(path, value):
    with path.open('x') as f:json.dump(value,f,indent=2,ensure_ascii=False)

for _ in range(600):
    if (build/'kernel.json').is_file():break
    supervisor=Path('/proc')/(build/'supervisor.pid').read_text().strip()/'stat'
    if not supervisor.exists() or supervisor.read_text().split(') ',1)[1][0]=='Z':raise RuntimeError("Kernel build ended before verification")
    time.sleep(3)
else:raise RuntimeError("Kernel build has not finished")
assert read(build/'host-restored.json')['swap_removed']
kernel=build/'starryos.elf'
assert hashlib.sha256(kernel.read_bytes()).hexdigest()==read(build/'kernel.json')['sha256']
guest=boot(n,kernel,worker=True,scheduler=False)
cfg=read(guest/'continue-run.json')
out=work.parent/cfg['stage']
b=read(out/'exp_a/boot-evidence.json')
assert b['mechanisms']==['sensor-buffer-import','worker-accel']
assert b['kernel_sha256']==read(build/'kernel.json')['sha256']
assert (b['guest_cpu'],b['guest_mib'],b['solver_wall_budget_s'])==(1,4096,3)
run('capture_smoke.py',guest)
run('verify_sensor_receipts.py',guest)
client=SemanticClient('http://127.0.0.1:'+str(cfg['port']),'http://127.0.0.1:8036','admin',(guest/'admin-password').read_text().strip(),target='starry')
client.login()
case=next(v for v in default_ability_cases() if v['task_name']=='PlanRoute')
def counters():return client.get_embodied_status()['counters']
before=counters()
seen=read_receipts(guest,'accel')
for i in range(1,34):
    result=client.run_ability_debug(case['role'],case['task_name'],case['input'],timeout=90)
    metrics=counters()
    save(out/f"route-{i:02d}.json",dict(call=result,counters=metrics))
    assert result['status']=='succeeded' and metrics['accel_worker_grants']==before['accel_worker_grants']+i
    assert metrics['accel_worker_finishes']==before['accel_worker_finishes']+i and metrics['accel_used_slots']==before['accel_used_slots']
    if i==1:
        sample=read_receipts(guest,'accel')[-1]
        assert sample['invocation']==result['debug']['invocation_id'] and sample['terminal']==3 and sample['reaped']
        print("First real PlanRoute matched the granted and retired kernel job",flush=True)
rows=read_receipts(guest,'accel')[len(seen):]
assert len(rows)==len({v['job'] for v in rows})==33 and all(v['terminal']==3 and v['reaped'] and v['callback_status']=='succeeded' for v in rows)
assert [v['invocation'] for v in rows]==[read(out/f"route-{i:02d}.json")['call']['debug']['invocation_id'] for i in range(1,34)]
save(out/'slot-reuse.json',dict(before=before,after=counters(),jobs=rows))
with (out/'worker-observer.log').open('x') as log:
    observer=subprocess.Popen([sys.executable,'-Bu',str(work/'observe_worker_ids.py'),str(guest)],stdout=log,stderr=subprocess.STDOUT)
    try:
        run('transport_sensor.py',guest)
        observer.wait(timeout=45)
        if observer.returncode:raise RuntimeError("Invocation observer failed")
    finally:
        if observer.poll() is None:observer.terminate();observer.wait()
rows=read(out/'worker-during-transport.json')
raw=read(out/'transport/round-01/result.json')['s3_live_ai']
stats=read(out/'transport-mechanisms.json')
actions=[s for t in raw['tasks'] for s in t['subtasks']]
executions={s.get('execution_id') for s in actions if s.get('execution_id')}
events=[json.loads(s) for s in (out/'ability-invocations.jsonl').read_text().splitlines()]
join={e['invocation_id']:e for e in events if e['workflow']==raw['workflow_id'] and e['execution'] in executions}
for r in rows:
    e=join.get(r['invocation'])
    r['execution']=e['execution'] if e and e['ability_task']==r['task'] else None
steady=calculate(out/'transport/round-01/s3-trajectory.jsonl');phys=raw.get('physical') or {}
physical=bool(raw['status']=='completed' and len(executions)==4 and all(s['status']=='completed' for s in actions) and steady['lifted_dual_contact_at_least_1s'] and steady['released_for_at_least_1s'] and phys.get('end_grippers_released') and steady['final_xy_mm']<=5)
delta={k:stats['after'][k]-stats['before'][k] for k in ('accel_worker_grants','accel_worker_finishes','accel_terminal','accel_used_slots','buffer_imported_objects','jobs_completed','registration_rejects')}
targets={'PlanRoute','GenerateCandidates','MoveToPosture'}
expected={e['invocation_id'] for e in events if e['workflow']==raw['workflow_id'] and e['execution'] in executions and e['ability_task'] in targets}
proof=bool(rows and targets=={r['task'] for r in rows} and {r['invocation'] for r in rows}==expected and all(r.get('execution') and r.get('terminal')==3 and r.get('reaped') and r.get('callback_end_ns',0)>=r['callback_start_ns'] for r in rows) and delta['accel_worker_grants']==delta['accel_worker_finishes']==len(rows) and delta['accel_used_slots']==delta['jobs_completed']==0)
save(out/'worker-workflow-validation.json',dict(workflow=raw['workflow_id'],actions=actions,physical_pass=physical,queue_verified=proof,elapsed_s=raw.get('e2e_wct_s'),physical=phys,settling=steady,delta=delta,rows=rows))
print('physical pass',physical,'queue verified',proof,'deltas',delta,flush=True)
