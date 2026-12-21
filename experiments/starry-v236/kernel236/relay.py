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


import fcntl, subprocess as sp,traceback
D=C/'kernel236';m=runpy.run_path(str(R/'relay142.py'))
def note(phase,**extra):
 save(D/'handoff.json',dict(phase=phase,updated=now(),pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),**extra))
def check():
 assert __debug__ and dt.datetime.now()<dt.datetime(2026,12,20,10)
 assert not any(p.exists()for p in [D/'PAUSE',C/'PAUSE',C/'已锁版.json'])
def clear():
 check()
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  z=read(R/'owner.json')
  assert not m['alive'](z['pid'],z['ticks']) and not read(P/'state.json')['current_trial']
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  assert not (Q/'priority.active').exists()
  assert not any(p.read_text().strip().startswith('qemu-system')for p in Path('/proc').glob('[0-9]*/comm')if p.exists())
def invoke(path):
 with (path.parent/('chain-'+path.stem+'.log')).open('xb') as h:
  sp.run([sys.executable,'-Bu',str(path)],stdout=h,stderr=sp.STDOUT,check=True)
def main():
 check()
 note('waiting_for_first')
 limit=time.monotonic()+1700
 for n in [236,237]:
  d=C/('parallel-%s'%n)
  if n==237:
   clear();assert not (d/'watch.json').exists()
   note('second_boot');invoke(d/'follow.py')
  while True:
   check();assert time.monotonic()<limit
   if (d/'watch.json').exists():
    w=read(d/'watch.json')
    if not m['alive'](w['pid'],w['ticks']):
     assert w['phase'] in ['reviewed','miss_retained']
     break
   elif (D/'build/exit.json').exists():assert read(D/'build/exit.json')['rc']==0
   time.sleep(4)
  clear();note('review',trial=n);invoke(d/'analyze.py')
  a=read(d/'accepted.json');r=read(d/'result.json')
  assert a['review']['kernel']==read(D/'build/seal.json')['kernel']
  assert a['review']==read(P/'state.json')['parallel98']['history'][-1]
  assert r['released']and r['max_base']==0
  assert len(a['results'])==16 and r['metrics']['smp_sensor_primary']==16
  if w['phase']!='reviewed' or not all(z[2]for z in a['results'])or any(r['scores'][k]['good']!=8 for k in ['idle','s4']):
   note('deadline_miss_retained',trial=n,scores=r['scores']);return
 clear();assert not (D/'pipeline.json').exists()
 note('language_pipeline');invoke(D/'pipeline.py');note('language_review')
with (D/'handoff.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not (D/'handoff.json').exists()
 try:main()
 except Exception as e:
  note('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]])
  sys.exit(1)
