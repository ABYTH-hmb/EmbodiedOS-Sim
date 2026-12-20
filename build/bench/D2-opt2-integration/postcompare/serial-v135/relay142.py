"""Serial receiver. Operate from repository root. Never replay an indeterminate dispatch."""
from pathlib import Path
import collections, contextlib, datetime as dt, fcntl, hashlib, json, os, runpy, subprocess, sys, time, traceback, re
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135'
J=P/'deadline-v132a';E=P/'deadline-v133a-prep';L=P/'deadline-v134a-prep'
now=lambda:dt.datetime.now().astimezone().isoformat(timespec='seconds')
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p,q,replace=False):
 tmp=p.with_name('.'+p.name+'.'+str(os.getpid()))
 with tmp.open('x')as f:json.dump(q,f,ensure_ascii=False,indent=1,allow_nan=False);f.flush();os.fsync(f.fileno())
 if replace:os.replace(tmp,p)
 else:os.link(tmp,p);tmp.unlink()
def event(phase,**kw):
 o=dict(time=now(),phase=phase,pid=os.getpid(),**kw)
 with (R/'events.jsonl').open('a')as f:f.write(json.dumps(o,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
 put(R/'status.json',o,True)
 print(o,flush=True)
def alive(pid,tick):
 try:f=Path('/proc',str(pid),'stat').read_text().split()
 except FileNotFoundError:return False
 return f[2] not in ('Z','X') and int(f[21])==tick
def tail(p):return json.loads(p.read_text().splitlines()[-1])
def load():
 assert __debug__ and sha(R/'plan.json')=='baab07c0c49c620563e35ae154eb6b9f0f0f6fca71d9c54e78f21d1a22e63a94'
 z=read(R/'plan.json')
 assert z['matrix']==sha(W/'formal-matrix.json')==sha(P/'baseline-ed50f4d/formal-matrix.json')
 return z
def verifyhead(z):
 st=read(P/'state.json');a=st['core132a']
 assert not st['current_trial'] and a['phase']=='complete_reviewed' and len(a['records'])==12
 assert a['seed']==z['image'] and a['kernel']==z['kernel'] and sha(a['order'])==z['order']==a['order_sha256']
 for k in ['comparison','report','summary']:assert sha(a[k])==a[k+'_sha']
 assert len(read(a['summary'])['metrics'])==35
 assert tail(E/'pipeline.jsonl')['phase']=='empty_review_pending' and tail(L/'events.jsonl')['phase']=='loaded_complete'
 u=runpy.run_path(str(L/'one142.py'))
 with contextlib.ExitStack()as g:
  for path in (J/'owner.lock',E/'pipeline.lock',E/'owner.lock',L/'owner.lock'):u['locked'](g,path)
  runpy.run_path(str(P/'parallel-runner-v98.py'))['lease98'](g)
  u['verify_inputs']();u['ready'](st)
  b=st['loaded134'];assert b['phase'] in ('complete_pending','complete_reviewed') and len(b['records'])==11
  h=read(u['order']);rows=h['qualification']+h['runs'];used=u['previous'](st)
  for i,r in enumerate(b['records']):
   assert read(u['F']/('confirmed-%02d.json'%i))==r
   u['check_record'](rows[i],r,i,used)
  assert st==read(P/'state.json')
 return {key:hashlib.sha256(json.dumps(st[key]['records'],sort_keys=True).encode()).hexdigest()for key in ('core132a','stop133','loaded134')}
def report():
 ok=subprocess.run([sys.executable,'-B',str(R/'report.py')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
 if not ok:
  with (R/'report-errors.log').open('a')as f:f.write(now()+'\n')
 return ok
def tickets(z):
 acc={};dirs=set()
 for p in sorted((R/'accepted').glob('*.json')):
  q=read(p);stage=q['stage'];n=q['n'];row=z['stages'][stage];orig=row['slots'][n-1]
  assert not row['entry'] and p==R/'accepted'/('%s-%03d.json'%(stage,n)) and q['slot']==orig and n>=1
  assert q['kernel']==z['kernel'] and q['seed']==z['image'] and q['released'] and q['verified']
  assert q['directory'] not in dirs and q['directory'] not in z['roots'] and Path(q['directory']).name==q['directory']
  assert q['proof'] and sha(B/q['directory']/q['proof'])==q['digest']
  assert [[v[0],v[1]]for v in q['results']]==[v[:2]for v in z['roots'][orig]['refs']]
  assert all(type(v[2])==bool for v in q['results'])
  dirs.add(q['directory']);acc[orig]=q
 return acc
def choose(z,acc):
 waiting=[]
 for stage,h in z['stages'].items():
  if h['entry']:continue
  n=sum(root in acc for root in h['slots'])
  assert all(root in acc for root in h['slots'][:n])
  if n==len(h['slots']):continue
  path=R/'ready'/(stage+'.json')
  if not path.exists():waiting.append(stage);continue
  spec=read(path)
  assert spec['stage']==stage and spec['plan']==sha(R/'plan.json')
  if spec.get('through',0)<n+1:waiting.append(stage);continue
  assert spec['runner']in spec['files'] and all(sha(p)==v for p,v in spec['files'].items())
  return stage,n+1,spec
 return ('waiting',waiting,None)if waiting else ('done',[],None)
def step(z):
 assert not list((R/'pending').glob('*.json')) and not read(P/'state.json')['current_trial']
 a=tickets(z);stage,n,spec=choose(z,a)
 if not spec:return stage,n
 key='%s-%03d'%(stage,n);slot=z['stages'][stage]['slots'][n-1]
 q=dict(stage=stage,n=n,slot=slot,created=now(),spec=sha(R/'ready'/(stage+'.json')),id=key+'-'+str(time.time_ns()))
 ticket=R/'pending'/(q['id']+'.json');put(ticket,q)
 event('running',stage=stage,n=n,slot=slot,dispatch=q['id'])
 log=R/'dispatch'/(q['id']+'.json')
 # Suppress external process output. Raw driver evidence stays in the trial directory.
 rc=subprocess.run([sys.executable,'-Bu',spec['runner'],str(ticket)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
 put(log,dict(time=now(),code=rc))
 assert rc==0 and not read(P/'state.json')['current_trial']
 got=tickets(z);assert len(got)==len(a)+1 and got[slot]['dispatch']==q['id']
 assert got[slot]['continue_safe'] and got[slot]['released']
 os.rename(ticket,R/'archive'/ticket.name)
 event('reviewed',stage=stage,n=n,directory=got[slot]['directory'],passed=sum(r[2]for r in got[slot]['results']))
 report();return 'next',[]
def main():
 assert __debug__ and Path(__file__).resolve()==(R/'relay142.py').resolve()
 os.umask(0o077)
 with (R/'owner.lock').open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  z=load()
  put(R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),started=now()),True)
  try:
   event('prior',prior=z['prior']);mark=None;interval=0
   while alive(*z['prior']):
    if time.monotonic()>=interval:
     st=read(P/'state.json')
     cur=(st.get('status'),st.get('current_trial'),*[len(st.get(k,{}).get('records',[]))for k in ('core132a','stop133','loaded134')])
     if mark!=cur:mark=cur;event('prior',position=cur);report()
     interval=time.monotonic()+15
    time.sleep(2)
   event('verify_prior')
   proof=verifyhead(z)
   if (R/'prior.json').exists():assert read(R/'prior.json')==proof
   else:put(R/'prior.json',proof)
   event('prior_reviewed');report();last=None
   while True:
    phase,data=step(z)
    if phase=='done':
     assert report();event('matrix_review_pending',remaining=0);return
    if phase=='waiting':
     if last!=data:event('needs_adapter',waiting=data);last=data;report()
     time.sleep(4)
    else:last=None
  except BaseException as e:
   origin=traceback.extract_tb(e.__traceback__)[-1]
   event('needs_codex',error=type(e).__name__,location=[Path(origin.filename).name,origin.lineno],pending=[p.stem for p in (R/'pending').glob('*.json')])
   report();sys.exit(2)
if __name__=='__main__':
 # Opt-in supplement at a normal handoff only. Never alter a live trial or a formal ticket.
 marker=R/'nl177/armed.json'
 if marker.is_file():
  assert __debug__ and sha(R/'queue177.py')==read(marker)['source'][str(R/'queue177.py')]
  runpy.run_path(str(R/'queue177.py'),run_name='__main__')
 else:main()