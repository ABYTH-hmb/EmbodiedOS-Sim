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

O=C/'s4-238';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=C/'kernel236/build';D=P/'chain-v242a';N=R/'nl238';A1=W/'postcompare-chain-v242a.json';old=P/'chain-v190a';prev=R/'nl190';kernel=W/'multicore-236/starryos-2.elf'

import contextlib,fcntl,ssl,socket,traceback
os.umask(0o077)
assert __debug__
A=A1;m=runpy.run_path(str(R/'relay142.py'));put=m['put'];z=m['load']()
def verify():
 arm=read(N/'armed242.json');assert arm==read(C/'s4-242/registration.json')
 st=read(P/'state.json');c=st['chain238a']
 assert not st['current_trial'] and c['kernel']==sha(kernel)==read(H/'seal.json')['kernel']
 assert arm['order']==c['order_sha']==sha(A1)==sha(D/'registration.json')
 assert c['sealed']==arm['source']and all(sha(f)==h for f,h in arm['source'].items())
 assert not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json'))
 assert not any(p.read_text().strip().startswith('qemu-system')for p in Path('/proc').glob('[0-9]*/comm')if p.exists())
 assert m['verifyhead'](z)==read(R/'prior.json')
 return st
def metrics(t,rec):
 rows=[]
 for i,b in enumerate(rec['boxes'],1):
  box=t/('box-%02d'%i);g=read(box/'gate-window.json');f=next(x for x in g if x['task']=='LocateObject')
  a=read(box/'after.json');before=read(box/'before.json')['counters'];delta={k:a[k]-before[k]for k in a if k.startswith(('smp_sensor_','smp_ai_','sc_pf_'))}
  assert delta['smp_ai_failed']==0 and delta['smp_ai_eligible']>0
  assert delta['smp_ai_moved']==delta['smp_ai_restored'] and delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']
  assert delta['sc_pf_errors']==0 and delta['sc_pf_pages']<=15*delta['sc_pf_maps']
  assert delta['smp_sensor_eligible']>0 and delta['smp_sensor_frames']>0 and delta['smp_sensor_failures']==0
  assert delta['smp_sensor_relocated']==delta['smp_sensor_restored'] and delta['smp_sensor_primary']>0
  assert all(x['age_upper_ns']<=1500000000 for x in g if x['allowed'])
  q=read(t/'v238a-reviewed.json')['boxes'][i-1];obs=q['observables']
  rows.append(dict(pair=rec['pair'],box=i,passed=q['passed'],ms=(f['depth_validated_ns']-f['buffer_end_ns'])/1e6,first_ok=f['allowed'],xy=b['final_xy_mm'],seconds=b['elapsed_s'],lift=b['max_lift_m']*1000,dual=obs['dual_above_80mm'],clear=obs['clear'],held=b['held_s'],settled=b['settled_s'],calls=b['model_calls'],ids=b['execution_ids'],**delta))
 return rows
def publish(rec):
 t=B/rec['directory'];r=read(t/'design-s4-chain.json')
 assert rec['passed']and rec['physical']==2 and rec['prefix']==8 and rec['strict']==2
 assert sha(t/'v238a-reviewed.json')==rec['review_sha'] and sha(t/'design-s4-chain.json')==rec['result']
 assert r['vcpu']==2 and r['mib']==4096 and r['solver_seconds']==3 and r['load']=='S4' and r['kernel']==sha(kernel)
 rel=read(t/'exp_a/scene-release.json');assert rel['guest_released'] and rel['scene_released']
 ids=rec['executions'];assert len(set(ids))==len(ids)==8
 for x in rec['boxes']:
  assert x['max_lift_m']>=.08 and x['held_s']>=1 and x['settled_s']>=1 and x['final_xy_mm']<=5 and x['model_calls']>0
 rows=metrics(t,rec)
 savecsv(O/('pair-%02d.csv'%rec['pair']),rows)
 p=O/('S4-pair-%02d.json'%rec['pair'])
 if p.exists():assert read(p)==rec
 else:save(p,rec)
def main():
 with (R/'owner.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  old=read(R/'owner.json');assert not m['alive'](old['pid'],old['ticks']) and not m['alive'](*z['prior'])
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  st=verify();assert len(st['language236']['records'])==5 and st['language236']['phase']=='reviewed'
  for r in st['language236']['records']:
   assert r['passed'] and sha(r['review'])==r['review_sha']
  assert not (C/'PAUSE').exists()and not(C/'已锁版.json').exists()
  for r in st['chain238a']['records']:
   assert r['passed']and sha(B/r['directory']/'v238a-reviewed.json')==r['review_sha'] and read(O/('S4-pair-%02d.json'%r['pair']))==r
  put(R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),started=m['now'](),role='supplement242c'),True)
  n=0
  try:
   for n in range(1+len(st['chain238a']['records']),6):
    if dt.datetime.now()>=dt.datetime(2026,12,20,10) or (O/'PAUSE').exists()or (C/'PAUSE').exists()or(C/'已锁版.json').exists():return
    a=verify()['chain238a'];assert a['phase']in('ready','reviewed') and (n==1 or a['released']) and not a['running'] and len(a['records'])==n-1
    assert sha(A)==sha(D/'registration.json')==a['order_sha']and all(sha(k)==v for k,v in a['sealed'].items())
    row=read(A)['runs'][n-1];t=B/row['directory']
    assert row['pair']==n and not t.exists() and not(Path('/tmp')/('eos-'+t.name[3:])).exists()
    assert not list((Q/'reviews').glob(t.name+'-egress.jsonl'))
    with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
     with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
    rid='s4-242-%02d-%d'%(n,time.time_ns())
    put(N/'pending.json',dict(id=rid,n=n,directory=t.name,order=sha(A)))
    m['event']('running',stage='supplement242',n=n,slot=t.name,dispatch=rid)
    save(O/'state.json',dict(phase='S4_pair_running',pair=n,directory=t.name,updated=now(),pid=os.getpid(),kernel=a['kernel'],series='v242a',reviewed=n-1))
    runpy.run_path(str(R/'observer242.py'))['run_with_observer'](t,[sys.executable,'-Bu',str(R/'run242.py'),str(n)])
    rec=runpy.run_path(str(R/'check242.py'))['finish'](t,n)
    publish(rec)
    allrec=read(P/'state.json')['chain238a']['records']
    assert len({e for r in allrec for e in r['executions']})==8*n
    (N/'pending.json').rename(N/(rid+'.json'))
    m['event']('reviewed',stage='supplement242',n=n,directory=t.name,passed=rec['passed'],timely=rec['timely'],elapsed_s=[x['elapsed_s']for x in rec['boxes']],xy=[x['final_xy_mm']for x in rec['boxes']],wire=rec['transfer'],declines=rec['recovered_declines'],original_frame_count=rec['clean_28'],original_wire=rec['clean_wire'])
    save(O/'state.json',dict(phase='S4_pair_reviewed',pair=n,updated=now(),reviewed=n,series='v242a'))
   assert verify()['chain238a']['phase']=='complete_reviewed'
   (N/'armed242.json').rename(N/'completed.json')
   m['event']('natural_language_review',stage='supplement242',n=5)
  except BaseException as e:
   frames=[[Path(v.filename).name,v.lineno]for v in traceback.extract_tb(e.__traceback__)[-6:]]
   m['event']('needs_codex',stage='supplement242',n=n,error=type(e).__name__,frames=frames)
   save(O/'state.json',dict(phase='S4_review_needed',pair=n,updated=now(),error=type(e).__name__,frames=frames));sys.exit(2)
if __name__=='__main__':main()
