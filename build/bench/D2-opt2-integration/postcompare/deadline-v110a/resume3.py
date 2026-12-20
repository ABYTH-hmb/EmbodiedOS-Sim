"""Run only the next verified ordinal of the v97f same-image S4 cohort.

This foreground command exits on any error and never retries an action.
"""
from pathlib import Path
import json
import os
import sys
import subprocess
import time
import fcntl
import hashlib
import datetime

P=Path('build/bench/D2-opt2-integration/postcompare')
B=P.parent.parent
J=Path(__file__).resolve().parent
F=P/'s4-v110a-formal'
def read(p):
    return json.loads(Path(p).read_text())
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def emit(phase,**data):
    out=dict(time=datetime.datetime.now().astimezone().isoformat(),phase=phase,**data)
    with (J/'events.jsonl').open('a')as f:
        f.write(json.dumps(out)+'\n')
        f.flush()
        os.fsync(f.fileno())
    print(phase, data, flush=True)
def step(file,*args):
    rc=subprocess.run([sys.executable,'-Bu',str(file),*args]).returncode
    if rc:
        emit('halted',at=str(file),exit=rc)
        raise SystemExit(rc)
def main():
    assert Path.cwd().resolve()==P.resolve().parents[3]
    with (J/'owner.lock').open('a')as fd:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert digest(J/'register.py')==read(J/'inputs.json')['reg']
        assert digest(J/'run.py')==read(J/'inputs.json')['runner']
        sealed=read(P/'state.json')['core110']['sealed']
        for chk in [J/'resume3.py',F/'review_registered.py']:
            assert digest(chk)==sealed[str(chk.resolve().relative_to(Path.cwd()))]
        assert Path(__file__).resolve()==(J/'resume3.py').resolve()
        with (J/'owner.pid').open('w') as f:
            f.write(str(os.getpid()))
        while True:
            state=read(P/'state.json');f=state['core110']
            assert not state.get('current_trial') and f['tag']=='v110a' and f['seed']==state['chain97f']['seed']
            n=len(f['records'])
            if f['phase']=='qualification_reviewed':
                assert n==2 and not F.exists()
                emit('validating',trials=n)
                step(J/'register.py')
                continue
            if f['phase']=='formal_audit_pending' and n==12:
                emit('ten_completed',trials=n-2)
                return
            if f['phase']=='audit_pending' and f.get('formal_root')==str(F):
                assert f['last']['index']==n and f['last']['released']
                trial=B/f['last']['directory']
                assert read(trial/'priority-verdict.json')==f['last']
                assert not Path('/proc',str(f['last']['owner'])).exists()
                step(F/'review_registered.py')
                reviewed=read(P/'state.json')['core110']
                assert len(reviewed['records'])==n+1
                r=reviewed['records'][-1]
                assert r['passed'] and r['formal'] and r['directory']==trial.name
                assert digest(trial/'v110-reviewed.json')==r['review_sha256'] and digest(r['extra'])==r['extra_sha']
                emit('reviewed',ordinal=n-1,directory=r['directory'],physical=r['physical_pass'],wall=r['elapsed_s'],xy=r['final_xy_mm'],lift=r['lift_mm'],execs=r['executions'])
                continue
            assert f['phase']=='reviewed' and f.get('formal_root')==str(F)
            assert 2<=n<=11 and f['pending']=='formal_'+str(n-1)
            assert f['order_sha256']==digest(f['order'])==digest(F/'registration.json')
            entry=read(f['order'])['runs'][n]
            assert entry['formal'] and entry['load']=='S4' and entry['group_round']==n-1
            assert not (B/entry['directory']).exists()
            for r in f['records']:
                prev=B/r['directory']
                assert r['passed'] and digest(prev/'v110-reviewed.json')==r['review_sha256']
                assert read(prev/'priority-verdict.json')['released']
                if r['formal']:assert digest(r['extra'])==r['extra_sha']
            emit('starting',ordinal=n-1,directory=entry['directory'])
            step(F/'run.py',str(n))

if __name__=='__main__':
    main()
