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

O=C/'kernel236';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=O/'build';D=R/'nl236'

import fcntl,subprocess as sp,traceback
os.umask(0o077)
assert __debug__
m=runpy.run_path(str(R/'relay142.py'))
owner={'pid':os.getpid(),'ticks':int(Path('/proc/self/stat').read_text().split()[21]),'started':now()}
N=R/'nl190'
def note(phase,**kw):
 v=dict(**owner,phase=phase,updated=now(),**kw)
 save(O/'pipeline.json',v)
 with (O/'events.jsonl').open('a')as f:f.write(json.dumps(v,ensure_ascii=False)+'\n')
 print(now(),phase,kw,flush=True)
def step(path,*args):
 body=[sys.executable,'-Bu',str(path),*map(str,args)]
 with (O/('step-%d-%s.log'%(time.time_ns(),path.stem))).open('xb')as fp:
  rc=sp.call(body,stdout=fp,stderr=sp.STDOUT)
  if rc:raise RuntimeError(path.name,rc)
def stop():
 return (C/'PAUSE').exists() or (O/'PAUSE').exists() or (C/'已锁版.json').exists() or dt.datetime.now()>=dt.datetime(2026,12,20,10)
def clear():
 assert not stop()
 with (R/'owner.lock').open('a')as l:
  fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
  old=read(R/'owner.json')
  assert not m['alive'](old['pid'],old['ticks'])
  assert not read(P/'state.json')['current_trial']
  assert not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json'))
  assert not (Q/'priority.active').exists()
  for p in Path('/proc').glob('[0-9]*/comm'):
   try:assert not p.read_text().strip().startswith('qemu-system')
   except (FileNotFoundError,ProcessLookupError):pass
def main():
 assert not stop()
 note('waiting_for_parallel')
 while True:
  assert not stop()
  item=read(C/'parallel-237/watch.json')
  if item['phase']=='reviewed' and not m['alive'](item['pid'],item['ticks']):break
  assert item['phase'] not in ('review_required','miss_retained') and m['alive'](item['pid'],item['ticks'])
  time.sleep(5)
 clear()
 s=read(P/'state.json')
 for n,e in zip((236,237),s['parallel98']['history'][-2:]):
  d=C/('parallel-%d'%n)
  a=read(d/'accepted.json');res=read(d/'result.json')
  assert e['tag']=='v%dq'%n and a['review']==e and e['kernel']==read(H/'seal.json')['kernel']
  assert e['seed']==read(Q/'parallel-v106a/joint/seal.json')['top_sha256']
  assert sha(e['summary'])==e['summary_sha'] and res['released'] and res['max_base']==0
  assert len(a['results'])==16 and all(x[2]for x in a['results'])
  assert e['idle']==e['s4']==8 and res['metrics']['smp_ai_eligible']>0 and res['metrics']['smp_ai_failed']==0
  assert res['metrics']['smp_sensor_frames']==res['metrics']['smp_sensor_primary']==16
  t=B/e['directory']
  x=read(t/'counters-after.json');y=read(t/'counters-before.json')
  assert x['sc_pf_large']>y['sc_pf_large'] and x['sc_pf_continued']>y['sc_pf_continued'] and x['sc_pf_maps']>y['sc_pf_maps'] and x['sc_pf_pages']>y['sc_pf_pages'] and x['sc_pf_errors']==y['sc_pf_errors']
  step(d/'analyze.py')
 assert s['parallel98']['phase']=='reviewed'
 k=read(H/'seal.json')
 assert k['kernel']==sha(H/'starryos.elf')and k['change']==read(O/'change.json')
 boots=[read(f)for f in C.glob('boot-236-*/receipt.json')]
 passed=[x for x in boots if x['ok']and x['released']and x['success']==60 and x['kernel']==k['kernel']]
 for n in range(len(passed),2):
  clear();note('boot_test',attempt=n+1);step(O/'smoke236.py',2)
 clear()
 if not (D/'registration.json').exists():
  note('register');step(O/'stage236.py','--register')
 assert read(D/'registration.json')['kernel']==k['kernel']
 done=read(P/'state.json').get('language236',{}).get('records',[])
 if done:
  assert all((O/('trial-%02d.json'%i)).exists()for i in range(1,len(done)+1))
  step(O/'compare.py',len(done))
 for n in range(len(done)+1,6):
  clear();note('running',trial=n)
  step(O/'trial236.py',n)
  clear();step(O/'compare.py',n)
  v=read(O/('trial-%02d.json'%n));scores=read(O/('metrics-%d.json'%n))['236']
  assert v['kernel']==k['kernel']and v['within600'] and len(set(v['executions']))==4
  note('checked',trial=n,elapsed=v['elapsed'],mm=v['mm'],first_ok=scores['first_depth_ok']['total'],median=scores['first_depth_ms']['med'],hits=scores['smp_sensor_relocated']['total'])
  if n>=3 and scores['first_depth_ok']['total']==0:raise RuntimeError('three first frames expired')
 note('qualification_review',compared=5)
if __name__=='__main__':
 with (O/'pipeline.lock').open('a')as l:
  fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
  try:main()
  except Exception as e:
   note('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]])
   sys.exit(1)
