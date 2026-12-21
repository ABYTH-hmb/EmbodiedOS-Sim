from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

import contextlib,fcntl,traceback
os.umask(0o077)
D=C/'parallel-237'
cfg=runpy.run_path(str(D/'prepare.py'));tag=cfg['tag']
m=runpy.run_path(str(R/'relay142.py'))
def note(phase,**kw):
 item=dict(updated=now(),pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),phase=phase,**kw)
 save(D/'phase.json',item);print(phase,flush=True)
def guard():
 assert __debug__ and not any(f.exists() for f in (C/'PAUSE',D/'PAUSE',C/'s4-203/PAUSE',C/'已锁版.json'))
 assert dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)<dt.datetime(2026,12,20,10)
def await_control():
 guard()
 s=read(P/'state.json')
 assert s['parallel98']['phase']=='reviewed' and [e['tag']for e in s['parallel98']['history'][-3:]]==["v233q","v234q","v236q"]
 assert not s['current_trial'] and read(C/'stops-205/phase.json')['phase']=='qualification_reviewed'
 assert len({e['kernel'] for e in s['parallel98']['history'][-3:]})==3
 assert all(e['kernel']!=cfg['digest'] and e['seed']==read(cfg['seed'])['top_sha256']for e in s['parallel98']['history'][-3:-1])
 assert read(C/'parallel-236/watch.json')['phase']=='reviewed' and s['parallel98']['history'][-1]['kernel']==cfg['digest']
 assert all(v[2]for v in read(C/'parallel-236/accepted.json')['results'])
def run():
 guard()
 with (R/'owner.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  owner=read(R/'owner.json')
  assert not m['alive'](owner['pid'],owner['ticks']) and not m['alive'](*m['load']()['prior'])
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  st=read(P/'state.json')
  for j in (202,203):
   r=st['chain%da'%j]
   assert len(r['records'])==5 and r['released'] and not r['running'] and r['phase']=='complete_reviewed'
   assert (R/('nl%d'%j)/'completed.json').exists() and all(x['strict']==2 and x['passed'] for x in r['records'])
  assert not st['current_trial'] and st['parallel98']['phase']=='reviewed'
  assert not (D/'pending.json').exists() and not (D/'accepted.json').exists()
  assert read(C/'s4-203/pipeline.json')['phase']=='comparisons_ready'
  m['put'](R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),role='parallel237q',started=now()),True)
  note('preflight')
  base=runpy.run_path(str(R/'pair.py'))
  with contextlib.ExitStack()as g:base['locked'](g)
  files=cfg['prepare']()
  for f,src in files.items():assert src==(D/('preview-'+f.name)).read_text() and not f.exists()
  for f,src in files.items():
   with f.open('x')as h:h.write(src)
  guard()
  engine=cfg['engine'];seed=cfg['seed']
  u=runpy.run_path(str(engine))
  assert not list(u['fm'].qemu_pids()) and not u['st']['current_trial']
  ticket=dict(version=tag,started=now(),kernel=cfg['digest'],image=read(seed)['top_sha256'],files={str(f):sha(f) for f in files},state_before=sha(P/'state.json'))
  m['put'](D/'pending.json',ticket)
  note('registering')
  u['register98'](tag,False,seed,'v236 内核同镜像独立复测。沿用 v135q 并发专用镜像、原始求解预算、三路期限及两种负载各 8 轮。')
  q=read(P/'state.json')['parallel98'];assert q['tag']==tag
  row=read(q['order'])['runs'][0]
  assert row['vcpu']==2 and row['seed_image']==ticket['image'] and row['kernel']==ticket['kernel']
  assert row['deadline_ms']==[1000,1000,500] and row['iterations']==8 and row['mib']==4096 and row['solver_seconds']==3
  guard();note('running',directory=row['directory'])
  runpy.run_path(str(engine))['launch98'](tag)
  r=read(P/'state.json')['parallel98']
  assert r['tag']==tag and r['phase']=='audit_pending' and r['last']['released'] and r['last']['passed']
  note('auditing')
  runpy.run_path(str(cfg['audit']))['make98'](tag,'核验真实三路并发及双核身份。','资格验证单列。按期、超时与安全性分别统计。')
  r=read(P/'state.json')['parallel98'];e=r['history'][-1]
  assert e['tag']==tag and r['phase']=='reviewed' and e['qualified'] and e['kernel']==ticket['kernel'] and e['seed']==ticket['image']
  mod=runpy.run_path(str(R/'parallel.py'));mod['inspect'].__globals__['z']=dict(mod['z'],kernel=ticket['kernel'])
  results=mod['inspect'](e,False);assert len(results)==16
  loads=read(e['summary'])['loads'];scores={k:{j:v[j] for j in ('good','hits','n','job_hits')}for k,v in loads.items()}
  m['put'](D/'accepted.json',dict(ticket=ticket,review=e,results=results,scores=scores))
  (D/'pending.json').rename(D/'ticket.json')
  note('reviewed',scores=scores)
if __name__=='__main__':
 with (D/'watch.lock').open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  assert not (D/'phase.json').exists() and sys.argv[1:]==['--worker-placement']
  try:
   await_control()
   with (D/'run.log').open('x') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):run()
  except BaseException as e:
   note('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-8:]])
   sys.exit(1)
