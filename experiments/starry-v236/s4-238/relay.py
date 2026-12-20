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


import fcntl,subprocess as sp,traceback
D=C/'s4-238';V=C/'kernel236'
m=runpy.run_path(str(R/'relay142.py'))
def note(phase,**state):
 save(D/'handoff.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),updated=now(),phase=phase,**state))
def check():
 assert __debug__ and dt.datetime.now()<dt.datetime(2026,12,20,10)
 assert not any(f.exists()for f in [C/'PAUSE',V/'PAUSE',D/'PAUSE',C/'已锁版.json'])
def step(name,*args):
 check()
 with (D/(name+'.log')).open('xb')as h:sp.run([sys.executable,'-Bu',str(D/(name+'.py')),*args],stdout=h,stderr=sp.STDOUT,check=True)
def main():
 check();note('waiting_for_idle')
 while True:
  check()
  a=read(V/'handoff.json');p=read(V/'pipeline.json')
  if a['phase']=='language_review' and p['phase']=='qualification_review':
   if not m['alive'](a['pid'],a['ticks']) and not m['alive'](p['pid'],p['ticks']):break
  else:
   assert a['phase']=='language_pipeline' and p['phase'] not in ['review_required','failed']
   assert m['alive'](a['pid'],a['ticks'])
  time.sleep(10)
 note('checking')
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  o=read(R/'owner.json');assert not m['alive'](o['pid'],o['ticks'])
  st=read(P/'state.json');assert not st['current_trial']and 'chain238a'not in st
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  k=read(V/'build/seal.json')['kernel'];assert k==sha(W/'multicore-236/starryos-2.elf')==read(R/'nl236/registration.json')['kernel']
  assert st['language236']['phase']=='reviewed' and len(st['language236']['records'])==5
  for i,e in zip([236,237],st['parallel98']['history'][-2:]):
   d=C/('parallel-%d'%i)
   assert e['tag']=='v%dq'%i and e['kernel']==k and e['idle']==e['s4']==8
   assert e['verdict']==sha(B/e['directory']/'priority-verdict.json') and read(d/'result.json')['released']
   assert read(d/'faults.json')['sc_pf_large']>0 and read(d/'faults.json')['sc_pf_errors']==0
  ids=set()
  for i,r in enumerate(st['language236']['records'],1):
   x=read(V/('trial-%02d.json'%i))
   assert x['kernel']==k and x['n']==i and x['within600'] and x['calls']>0
   assert x['dual']>0 and x['lift_mm']>=80 and x['held']>=1 and x['settled']>=1 and x['mm']<=5
   assert r['passed']and sha(r['review'])==r['review_sha']
   release=read(B/x['directory']/'exp_a/scene-release.json')
   assert release['guest_released']and release['scene_released']
   ids.update(x['executions'])
  assert len(ids)==20
  tab=read(V/'metrics-5.json')['236']
  assert tab['count']==5 and tab['first_depth_ok']['total']==5 and tab['smp_ai_failed']['total']==tab['smp_sensor_failures']['total']==tab['sc_pf_errors']['total']==0
 note('registering');step('stage238','--register')
 note('running');step('run238')
 assert read(P/'state.json')['chain238a']['phase']=='complete_reviewed'
 note('reviewed')
with (D/'handoff.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (D/'handoff.json').exists()
 try:main()
 except Exception as e:
  note('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]])
  sys.exit(1)
