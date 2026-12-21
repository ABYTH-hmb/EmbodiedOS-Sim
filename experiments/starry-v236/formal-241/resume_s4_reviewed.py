# Separate post-failure dispatch. Original launcher, seal, matrix and experiment adapters are unchanged.
from pathlib import Path
from hashlib import sha256
assert __debug__
for _name,_sha in [('resume_fixed_cpu01.py','846ac481a992b5607d6b480e2578314990aca36aa638d32e15e20faf89a24e9f'),('s4_failure_coverage.py','a4de568b745542b2ccee661ba77d8e75fa41714a8f6f7b4f17b49a2b4779da6a')]:
 assert sha256(Path(__file__).with_name(_name).read_bytes()).hexdigest()==_sha
from s4_failure_coverage import retained_coverage
from pathlib import Path
import runpy,os,sys,fcntl,traceback,contextlib
D=Path(__file__).resolve().parent
mods=runpy.run_path(str(D/'matrix.py'))
globals().update({k:v for k,v in mods.items() if not k.startswith('_')})
os.umask(0o077)
sealpath=C/'已锁版.json';status=C/'正式状态.json'
def clock():
 return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
def preconditions():
 s=read(P/'state.json');a=read(C/'parallel-237/phase.json');b=read(C/'stops-239/phase.json')
 conditions={'S4-'+j:s.get('chain'+j+'a',{}).get('phase')=='complete_reviewed' and s['chain'+j+'a'].get('released') and len(s['chain'+j+'a']['records'])==5 for j in ('238','203')}
 conditions.update(idle=len(s['language236']['records'])==5 and all(x['passed'] for x in s['language236']['records']),
                   parallel=a['phase']=='reviewed' and read(C/'parallel-236/phase.json')['phase']=='reviewed' and all(read(C/('parallel-%d/watch.json'%n))['phase']=='reviewed' for n in (236,237)),stops=b['phase']=='qualification_reviewed',free=not s['current_trial'])
 return conditions
def qualification():
 assert all(preconditions().values())
 s=read(P/'state.json')
 for j in (238,203):
  v=s['chain%da'%j]
  assert all(x['strict']==2 and x['passed'] and x['physical']==2 and len(x['boxes'])==2 for x in v['records'])
  assert v['seed']==s['chain238a']['seed'] and not v['running']
 assert s['chain238a']['kernel']==K2!=s['chain203a']['kernel']
 assert read(R/'nl236/registration.json')['kernel']==K2
 assert sha(ELF)==K2
 b=read(C/'parallel-237/accepted.json')
 assert b['review']['kernel']==K2 and b['review']['tag']=='v237q' and b['review']['qualified']
 assert b['review'] in s['parallel98']['history'] and sha(b['review']['summary'])==b['review']['summary_sha']
 assert len(b['results'])==16 and all(v[2] is True for v in b['results'])
 st=runpy.run_path(str(D/'stops.py'))
 for t in ('stop-empty','stop-loaded'):st['validate'](t,s)
 evidence=runpy.run_path(str(D/'parallel_gate.py'))['verify'](s)
 assert len(read(C/'kernel236/metrics-5.json'))>=4
 assert read(C/'kernel236/metrics-5.json')['236']['first_depth_ok']['total']==5
 assert s['language236']['phase']=='reviewed' and s['chain238a']['seed']==s['chain202a']['seed']
 assert read(C/'s4-238/handoff.json')['phase']=='reviewed'
 assert read(C/'kernel236/handoff.json')['phase']=='language_review'
 assert read(C/'kernel236/build/seal.json')['kernel']==K2
 ids=set()
 for i,r in enumerate(s['language236']['records'],1):
  p=C/'kernel236'/('trial-%02d.json'%i);x=read(p)
  assert x['kernel']==K2 and r['directory']==x['directory'] and sha(r['review'])==r['review_sha']
  assert x['calls']>0 and x['within600'] and x['mm']<=5 and x['dual']>0 and x['lift_mm']>=80 and min(x['held'],x['settled'])>=1
  assert len(set(x['executions']))==4 and not ids.intersection(x['executions'])
  ids.update(x['executions']);evidence.extend([p,Path(r['review'])])
 for i,r in enumerate(s['chain238a']['records'],1):
  t=B/r['directory'];p=C/'s4-238'/('S4-pair-%02d.json'%i)
  assert read(p)==r and sha(t/'v238a-reviewed.json')==r['review_sha'] and sha(t/'design-s4-chain.json')==r['result']
  assert len(set(r['executions']))==8 and not ids.intersection(r['executions'])
  ids.update(r['executions']);evidence.extend([p,t/'v238a-reviewed.json',t/'design-s4-chain.json'])
  for k in (1,2):
   root=t/('box-%02d'%k);z=read(root/'before.json')['counters'];a=read(root/'after.json')
   first=next(g for g in read(root/'gate-window.json') if g['task']=='LocateObject')
   assert first['allowed'] and first['age_upper_ns']<=1500000000 and first['buffer_released']
   assert a['smp_sensor_frames']>z['smp_sensor_frames'] and a['smp_ai_eligible']>z['smp_ai_eligible']
   assert all(a[j]==z[j] for j in ('sc_pf_errors','smp_sensor_failures','smp_ai_failed'))
   evidence.extend([root/'before.json',root/'after.json',root/'gate-window.json'])
 assert len(ids)==60
 status=read(D/'static-status.json')
 assert status['ready_stages']==15 and status['directories']==267 and status['decisions']==705 and not status['remaining']
 evidence.extend([D/'parallel_gate.py',D/'static-status.json',C/'kernel236/metrics-5.json',C/'kernel236/build/seal.json',*sorted((D/'ready').glob('*.json'))])
 return {str(p):sha(p) for p in [*evidence,C/'parallel-237/accepted.json',C/'stops-239/stop239.review.json',C/'stops-239/loaded240.review.json',R/'nl236/registration.json',R/'nl238/completed.json',R/'nl203/completed.json',D/'matrix.json',D/'matrix.py',D/'stops.py',D/'start.py',C/'stops-239/after.py',C/'stops-239/prepare.py']}
def guard():
 assert __debug__ and not (D/'PAUSE').exists() and not(C/'PAUSE').exists()
 assert clock()<dt.datetime(2026,12,21,20)
 assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
 assert not list((D/'pending').glob('*.json')) and not list((C/'stops-239').glob('*.pending.json'))
 assert not read(P/'state.json')['current_trial']
def choose(a,done):
 for t in a['slots']:
  if t['id'] in done:continue
  if t['stage'] in ('stop-empty','stop-loaded'):
   path=D/'stops_reviewed.py'
   assert sha(path)=='0cf0edef707486967ba6e0cc6f523c15491e28b6719017619aac50f3be1160f6'
   return t,path
  spec=D/'ready'/(t['stage']+'.json')
  if not spec.exists():continue
  h=read(spec)
  assert h['stage']==t['stage'] and h['matrix']==canonical(a) and h['kernel']==K2 and h['resources']==RES
  if h['through']<t['n']:continue
  runner=D/h['runner']
  assert runner.parent.resolve()==D and sha(runner)==h['sha']
  assert all(sha(k)==v for k,v in h['files'].items())
  if t['stage']=='fixed-s4':
   assert runner==D/'fixed.py' and 1<=t['n']<=10
   fp=D/'dispatch-fixed-cpu01/manifest.json'
   assert sha(fp)=='51766c51bbe46ae44e71bbc8ba43f9cb2cc5e8d69b5a3270ca8701dc9b3946d2'
   delta=read(fp)
   assert delta['kernel']==K2 and delta['order']==read(P/'state.json')['core212a']['order_sha256']
   assert all(sha(k)==v for part in ('old','new') for k,v in delta[part].items())
   return t,D/'fixed_cpu01.py'
  if t['stage']=='chain-s4':
   assert runner==D/'full.py' and t['n']==5 and 'chain-s4-003' in done and 'chain-s4-004' in done
   assert sha(D/'accepted/chain-s4-004.json')=='85e626a94fccc9003cf004b1744f8febdf31ba6b7649fb3104b0c721478b0be0'
   assert sha(D/'accepted/chain-s4-003.json')=='b3c301a0a5977b9bffcf58c64c5405f58cb51685d88f248033a69522ba61097f'
   assert sha(D/'full_after04.py')=='60d30311a260883a0389f5e590720ea5229956943e568d48b536082e2fbb4e5c' and sha(D/'run209_after04.py')=='faa7a6e7243b3c14e4e328984be5d55421d5405082a1cd0c6199f28bd2a7afe5'
   return t,D/'full_after04.py'
  return t,runner
 return None,None
def record(phase,summary,**kw):
 data={k:v for k,v in summary.items()if k!='cells'}
 save(D/'coverage.json',summary)
 save(status,dict(phase=phase,updated=now(),owner=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),cohort='dual236-formal',**data,**kw))
 print(phase,data['reviewed'],data['passed'],data['failed'],flush=True)
def work(a,seal):
 key=canonical(seal)
 summary,done=retained_coverage(a,key)
 if any(not r[2] for q in done.values()for r in q['results']):
  assert (D/'failure-review.json').exists()
  review=read(D/'failure-review.json')
  for ident,q in done.items():
   if any(not r[2]for r in q['results']):
    assert review[ident]['receipt']==canonical(q) and review[ident]['safe_to_continue'] is True and review[ident]['analysis']
 while True:
  if not summary['remaining']:record('matrix_review_pending',summary);return
  if clock()>=dt.datetime(2026,12,21,20):record('deadline',summary);return
  if (D/'PAUSE').exists() or (C/'PAUSE').exists():record('paused',summary);return
  guard()
  t,runner=choose(a,done)
  if not t:record('waiting_for_stage_adapter',summary);return
  ticket=dict(id=t['id']+'-'+str(time.time_ns()),seal=key,slot=t['id'],owner=os.getpid(),created=now(),runner=str(runner),runner_sha=sha(runner))
  pending=D/'pending'/(ticket['id']+'.json')
  exclusive(pending,ticket);record('running',summary,slot=t['id'],dispatch=ticket['id'])
  with (D/'logs'/(ticket['id']+'.log')).open('x')as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
   result=runpy.run_path(str(runner))['run'](t,ticket)
  assert read(pending)==ticket and result['dispatch']==ticket['id'] and not read(P/'state.json')['current_trial']
  reviewed(a,t,result,key)
  assert result['directory'] not in {x['directory']for x in done.values()}
  exclusive(D/'accepted'/(t['id']+'.json'),result)
  pending.rename(D/'tickets'/pending.name);done[t['id']]=result
  summary=totals(a,done)
  if not all(v[2] for v in result['results']):
   record('failure_retained',summary,slot=t['id']);return
  record('reviewed',summary,slot=t['id'])
def main(mode):
 assert __debug__ and mode=='--resume'
 a=matrix();assert read(D/'matrix.json')==a
 if mode=='--check':
  print('preconditions',preconditions(),'first',choose(a,{})[0]['id'])
  if all(preconditions().values()):print('sealed inputs available',len(qualification()))
  return
 guard()
 with (R/'owner.lock').open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  prev=read(R/'owner.json');assert not M['alive'](prev['pid'],prev['ticks']) and not M['alive'](*M['load']()['prior'])
  for p in ['pending','tickets','accepted','proofs','logs','ready']:(D/p).mkdir(exist_ok=True)
  with contextlib.ExitStack()as scope:
   u,s=runpy.run_path(str(R/'pair.py'))['locked'](scope)
   assert not list(u['fm'].qemu_pids()) and not s['current_trial']
   guard()
   if mode=='--select-and-start':
    assert not sealpath.exists() and not status.exists() and not list((D/'accepted').glob('*.json'))
    assert clock()<=dt.datetime(2026,12,20,16,30)
    evidence=qualification()
    seal=dict(created=now(),mode='dual236-formal',kernel=K2,resources=RES,matrix=canonical(a),evidence=evidence,source_state=sha(P/'state.json'))
    exclusive(sealpath,seal)
   else:
    seal=read(sealpath)
    assert seal['mode']=='dual236-formal' and seal['matrix']==canonical(a) and seal['kernel']==sha(ELF)==K2
    assert all(sha(k)==v for k,v in seal['evidence'].items())
   M['put'](R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),started=now(),role='formal241'),True)
  work(a,seal)
if __name__=='__main__':
 try:main(sys.argv[1])
 except Exception as err:
  if sys.argv[1:]==['--check']:raise
  exclusive(D/('incident-'+str(time.time_ns())+'.json'),dict(at=now(),kind=type(err).__name__,frames=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(err.__traceback__)[-9:]]))
  sys.exit(1)
