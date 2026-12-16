from pathlib import Path
import json
import subprocess
import sys

guest=Path(sys.argv[1])
work=Path(__file__).parent
tag=json.loads((guest/'continue-run.json').read_text())['stage']
out=work.parent/tag

def run(script,*args):
    subprocess.run([sys.executable,'-Bu',str(work/script),*map(str,args)],check=True)

run('capture_smoke.py',guest)
smoke=json.loads((out/'capture-result.json').read_text())
run('verify_sensor_receipts.py',guest)
run('scheduler_receipts.py',guest,out/'scheduler-smoke.json')
rows=json.loads((out/'scheduler-smoke.json').read_text())
seen=[r for r in rows if r['invocation']==smoke['capture']['debug']['invocation_id']]
assert len(seen)==1 and all(seen[0][k] for k in ('registered','begun','ended','unregistered')),seen
assert seen[0]['task']=='CaptureRGBD' and seen[0]['task_class']==1
if json.loads((guest/'continue-run.json').read_text()).get('budget_diagnostics'):
    sample = seen[0]
    assert sample['after_cpu_ns'] >= sample['before_cpu_ns']
    assert sample['after_cbs_exhaustions'] >= sample['before_cbs_exhaustions']
assert smoke['after']['jobs_completed']>smoke['before']['jobs_completed']
print('Verified sensor job and buffer for the same capture',flush=True)
with (out/'worker-observer.log').open('x') as log:
    observer = subprocess.Popen([sys.executable,'-Bu',str(work/'observe_worker_ids.py'),str(guest)],
                                stdout=log,stderr=subprocess.STDOUT)
    try:
        run('transport_sensor.py',guest)
        observer.wait(timeout=30)
        if observer.returncode:
            raise RuntimeError('Worker invocation collector failed')
    finally:
        if observer.poll() is None:
            observer.terminate()
            observer.wait()
run('validate_scheduled_transport.py',out)
