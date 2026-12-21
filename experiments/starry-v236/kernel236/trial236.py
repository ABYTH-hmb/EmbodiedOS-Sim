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

import traceback,fcntl,threading
m=runpy.run_path(str(R/'relay142.py'));D=R/'nl236'
def stamp(phase,n,**kw):
 data=dict(phase=phase,round=n,updated=now(),pid=os.getpid(),**kw);save(O/'state.json',data);print(phase,n,flush=True)
def sample_loop(stop,t,out):
 sample=runpy.run_path(str(C/'smoke_b.py'))['sample'];guest=Path('/tmp')/('eos-'+t.name[3:])
 while not stop.wait(2):
  if (t/'formal-start.json').is_file():
   try:
    a=read(t/'formal-start.json');pid=a['guest_pid']
    if not out:out.append(dict(time=now(),ns=sample(pid,guest)));continue
    vals={}
    for key in out[0]['ns']:
     path=Path('/proc',str(pid),'task',key.split('-')[1])
     st=(path/'stat').read_text().rsplit(')',1)[1].split()
     ns=int((int(st[11])+int(st[12]))*1e9/os.sysconf('SC_CLK_TCK'))
     if(path/'schedstat').is_file():ns=int((path/'schedstat').read_text().split()[0])or ns
     vals[key]=ns
    out.append(dict(time=now(),ns=vals))
   except (OSError,ValueError,AssertionError,KeyError):
    if (t/'exp_a/scene-release.json').exists():return
def run(n):
 assert n in range(1,6) and __debug__
 assert not (C/'PAUSE').exists() and not (C/'已锁版.json').exists()
 owner=read(R/'owner.json');assert not m['alive'](owner['pid'],owner['ticks'])
 assert not list((R/'pending').glob('*.json')) and not(D/'pending.json').exists()
 assert read(C/'registration236.json')==read(D/'registration.json')
 jobs=runpy.run_path(str(R/'queue236.py'));jobs['check_plan']()
 st=read(P/'state.json')
 assert len(st.get('language236',{}).get('records',[]))==n-1 and not st['current_trial']
 assert not (O/('trial-%02d.json'%n)).exists()
 t=B/read(D/'order.json')['runs'][n-1]['directory']
 assert not t.exists()
 m['put'](R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),role='supplement236',started=m['now']()),True)
 stamp('live_validation',n,directory=t.name)
 out=[];stop=threading.Event();th=threading.Thread(target=sample_loop,args=(stop,t,out),daemon=True);th.start()
 try:jobs['one'](n)
 finally:
  stop.set();th.join(timeout=6);save(O/('cpu-%02d-%s.json'%(n,dt.datetime.now().strftime('%H%M%S'))),out)
 record=read(P/'state.json')['language236']['records'][n-1]
 x=runpy.run_path(str(R/'comparison191.py'))['row'](record)
 x['approval_s']=runpy.run_path(str(R/'approval191.py'))['sample']('v236a',n,t)['after_approval']
 assert x['elapsed']>0 and x['mm']<=5 and x['lift_mm']>=80 and x['settled']>=1 and x['dual']>0
 x['kernel']=read(t/'formal-start.json')['kernel'];x['counts']=read(t/'design-formal.json')['rounds'][0]['counts']
 x['qemu']=read(t/'qemu-identity.json')['launch_flags'];assert len(out)>=2
 x['cpu_ms']={k:round((v-out[0]['ns'][k])/1e6,3)for k,v in out[-1]['ns'].items()}
 assert len(x['cpu_ms'])==2 and min(x['cpu_ms'].values())>0
 x['within600']=x['elapsed']<=600
 save(O/('trial-%02d.json'%n),x);stamp('validation_reviewed',n,**{k:x[k]for k in ['plan','first','approval_s','elapsed','mm','cpu_ms','within600']})
if __name__=='__main__':
 os.umask(0o077)
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  n=int(sys.argv[1])
  try:run(n)
  except Exception as e:
   frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-6:]]
   stamp('review_needed',n,error=type(e).__name__,frames=frames)
   print(type(e).__name__,frames);sys.exit(1)
