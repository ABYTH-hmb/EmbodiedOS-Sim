"""Execute v129a idle and S4 qualification in order. Stop on any unresolved observation."""
from pathlib import Path
import os, sys, fcntl, json, hashlib, subprocess, datetime
P=Path('build/bench/D2-opt2-integration/postcompare')
D=P/'s4-v129a'
J=P/'deadline-v129a'
B=P.parent.parent
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def emit(rel,**kw):
 r=dict(phase=rel,time=datetime.datetime.now().astimezone().isoformat(),**kw)
 with (J/'events.jsonl').open('a')as h:
  h.write(json.dumps(r)+'\n');h.flush();os.fsync(h.fileno())
 print(rel,kw,flush=True)
def call(p,*args):
 rc=subprocess.run([sys.executable,'-Bu',str(p),*args]).returncode
 if rc:
  emit('halted',at=p.name,code=rc)
  raise SystemExit(rc)
def main():
 assert __debug__
 with (J/'owner.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  (J/'owner.pid').write_text(str(os.getpid()))
  while True:
   state=read(P/'state.json');q=state['core129a'];n=len(q['records'])
   assert not state['current_trial'] and q['tag']=='v129a'
   assert sha(__file__)==q['sealed'][str(J/'qualify.py')]
   if q['phase']=='qualification_reviewed':
    assert n==2
    emit('qualified',count=n)
    return
   if q['phase']=='audit_pending':
    assert q['last']['index']==n and q['last']['released'] and not Path('/proc',str(q['last']['owner'])).exists()
    call(D/'review.py')
    new=read(P/'state.json')['core129a'];assert len(new['records'])==n+1
    r=new['records'][-1];t=B/r['directory']
    assert r['passed'] and r['physical_pass'] and sha(t/'v129-reviewed.json')==r['review_sha256']
    emit('reviewed',ordinal=n,load=r['load'],elapsed=r['elapsed_s'],xy=r['final_xy_mm'],directory=r['directory'])
    continue
   assert q['phase'] in ('ready','reviewed') and n in (0,1)
   row=read(D/'registration.json')['runs'][n]
   assert not row['formal'] and not (B/row['directory']).exists()
   emit('starting',ordinal=n,directory=row['directory'])
   call(D/'run.py',str(n))
if __name__=='__main__':main()
