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
F=C/'s4-238';X=C/'s4-242';D=C/'stops-239';Y=C/'formal-241'
m=runpy.run_path(str(R/'relay142.py'))
def note(phase,**kwargs):
 save(F/'handoff.json',dict(phase=phase,pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),updated=now(),continuation='v242a',**kwargs))
def main():
 assert __debug__ and dt.datetime.now()<dt.datetime(2026,12,20,10)
 assert not any(f.exists()for f in [C/'PAUSE',F/'PAUSE',X/'PAUSE',C/'已锁版.json'])
 for path in [F/'handoff.json',D/'phase.json',Y/'handoff.json']:
  z=read(path);assert z['phase']=='review_required'and not m['alive'](z['pid'],z['ticks']) and sha(path)==sha(X/'failure-r2'/(path.parent.name+'-'+path.name))
 assert read(C/'kernel236/handoff.json')['phase']=='language_review'
 assert read(C/'kernel236/metrics-5.json')['236']['first_depth_ok']['total']==5
 assert not read(P/'state.json')['current_trial']
 note('registering')
 with (X/'register.log').open('xb')as h:sp.run([sys.executable,'-Bu',str(X/'register.py'),'--register'],stdout=h,stderr=sp.STDOUT,check=True)
 a=read(P/'state.json')['chain238a'];assert a['continuation']=='v242a' and len(a['records'])==1
 r=runpy.run_path(str(P/'chain-v242a/audit_pair.py'))
 old=B/a['failed_attempts'][0]['directory']
 try:r['pair_receipts'](old/'box-01')
 except AssertionError as e:assert 'strict paired motion' in str(e)
 else:raise AssertionError('negative control unexpectedly accepted')
 passed=B/a['records'][0]['directory']
 for k in [1,2]:
  out=r['pair_receipts'](passed/('box-%02d'%k));assert len(out)==1 and out[0]['verified'] and out[0]['allowed']
 save(X/'control.json',dict(rejected=old.name,accepted=passed.name,updated=now()))
 note('running')
 with (X/'run.log').open('xb')as h:sp.run([sys.executable,'-Bu',str(X/'run242.py')],stdout=h,stderr=sp.STDOUT,check=True)
 a=read(P/'state.json')['chain238a'];assert a['phase']=='complete_reviewed' and len(a['records'])==5 and a['released']
 note('reviewed')
with (F/'handoff.lock').open('a')as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 try:main()
 except Exception as e:
  note('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]])
  sys.exit(1)
