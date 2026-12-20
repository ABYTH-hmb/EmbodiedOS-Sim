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

import fcntl,shutil,subprocess as sp,traceback
D=C/'parallel-237';H=C/'kernel236/build';dst=W/'multicore-236/starryos-2.elf'
def status(phase,**extra):
 save(D/'watch.json',dict(phase=phase,updated=now(),pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),**extra))
 print(phase,flush=True)
def check():
 assert dt.datetime.now()<dt.datetime(2026,12,20,10) and not any(f.exists()for f in [D/'PAUSE',C/'PAUSE',C/'已锁版.json'])
 assert not read(P/'state.json')['current_trial']
def main():
 assert __debug__ and not (D/'watch.json').exists()
 status('waiting_for_build')
 until=time.monotonic()+1200
 while not (H/'seal.json').exists():
  check()
  assert time.monotonic()<until
  if (H/'exit.json').exists():assert read(H/'exit.json')['rc']==0
  time.sleep(5)
 check()
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  m=runpy.run_path(str(R/'relay142.py'))
  o=read(R/'owner.json');assert not m['alive'](o['pid'],o['ticks'])
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  settings=read(H/'seal.json')
  assert settings['kernel']==sha(H/'starryos.elf')!=read(R/'nl200/registration.json')['kernel']
  assert settings['cores']==2 and settings['guest_mib']==4096 and read(H/'exit.json')['rc']==0
  assert dst.exists()
  assert sha(dst)==settings['kernel']
  status('checking')
  sp.run([sys.executable,'-B',str(D/'prepare.py'),'--check'],check=True)
 check()
 for f in D.glob('preview-*.py'):
  prev=C/'parallel-236'/f.name.replace('237','236')
  assert prev.read_text()==f.read_text().replace('mc237','mc236').replace('parallel-237','parallel-236').replace('v237q','v236q')
 status('running')
 sp.run([sys.executable,'-Bu',str(D/'after.py'),'--worker-placement'],check=True)
 a=read(D/'accepted.json');assert a['review']['tag']=='v237q' and a['review']['kernel']==settings['kernel']
 t=B/a['review']['directory'];start=read(t/'counters-before.json');end=read(t/'counters-after.json')
 delta={k:v-start[k]for k,v in end.items()if k.startswith('smp_ai_') or k in ('smp_sensor_frames','smp_sensor_primary','smp_sensor_relocated','smp_sensor_restored','accel_worker_grants','accel_worker_finishes','vision_frame_accepts','vision_frame_rejects')}
 rep=read(a['review']['summary'])
 save(D/'result.json',dict(metrics=delta,scores=a['scores'],first={k:[x['elapsed_ms']for x in v['rounds'][0]['requests']]for k,v in rep['loads'].items()},max_base=rep['max_base'],released=read(t/'priority-verdict.json')['released']))
 assert delta['smp_ai_eligible']>0 and delta['smp_ai_failed']==0
 assert delta['smp_ai_moved']==delta['smp_ai_restored'] and delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']
 assert delta['smp_sensor_primary']==delta['smp_sensor_frames']==16
 status('reviewed'if all(x[2]for x in a['results'])else'miss_retained',scores=a['scores'])
if __name__=='__main__':
 with (D/'follow.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  assert not (D/'watch.json').exists()
  try:main()
  except Exception as e:
   status('review_required',kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-8:]])
   sys.exit(1)
