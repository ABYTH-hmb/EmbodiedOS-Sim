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
D=Path(__file__).resolve().parent
mc=runpy.run_path(str(D/'prepare.py'))
m=runpy.run_path(str(R/'relay142.py'))
def state(phase,**kw):
 v=dict(updated=now(),phase=phase,pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),**kw)
 save(D/'phase.json',v);print(phase,flush=True)
def guard():
 assert __debug__ and not any(f.exists() for f in (C/'PAUSE',D/'PAUSE',C/'已锁版.json',C/'parallel-237/PAUSE'))
 assert dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)<dt.datetime(2026,12,20,10)
def wait():
 state('waiting_for_238')
 while True:
  guard()
  o=read(C/'s4-238/handoff.json')
  if o['phase']=='reviewed' and not m['alive'](o['pid'],o['ticks']):break
  assert o['phase']!='review_required' and m['alive'](o['pid'],o['ticks'])
  time.sleep(10)
 state('checking_qualifications')
 s=read(P/'state.json');g=s['chain238a']
 assert not s['current_trial'] and not g['running'] and g['released']
 assert g['phase']=='complete_reviewed' and len(g['records'])==5
 assert g['kernel']==mc['sha236']==read(C/'kernel236/build/seal.json')['kernel']
 assert g['seed']==s['chain202a']['seed'] and sha(g['order'])==g['order_sha']
 assert s['language236']['phase']=='reviewed' and len(s['language236']['records'])==5
 assert read(C/'kernel236/metrics-5.json')['236']['first_depth_ok']['total']==5
 assert len({q for r in g['records'] for q in r['executions']})==40
 for i,r in enumerate(g['records'],1):
  t=B/r['directory']
  assert r['passed'] and r['strict']==r['physical']==2 and r['prefix']==8 and len(r['boxes'])==2
  assert sha(t/'v238a-reviewed.json')==r['review_sha'] and sha(t/'design-s4-chain.json')==r['result']
  assert all(b['max_lift_m']>=.08 and b['held_s']>=1 and b['settled_s']>=1 and b['final_xy_mm']<=5 and b['model_calls']>0 for b in r['boxes'])
  h=read(t/'exp_a/scene-release.json');assert h['scene_released'] and h['guest_released']
  assert read(C/'s4-238'/('S4-pair-%02d.json'%i))==r
 z=s['parallel98'];assert z['phase']=='reviewed'
 for n,e in zip([236,237],z['history'][-2:]):
  folder=C/('parallel-%d'%n)
  a=read(folder/'accepted.json')
  assert e==a['review'] and e['tag']=='v%dq'%n and e['qualified'] and e['kernel']==mc['sha236']
  assert sha(e['summary'])==e['summary_sha'] and e['seed']==read(Q/'parallel-v106a/joint/seal.json')['top_sha256']
  assert e['idle']==e['s4']==8 and len(a['results'])==16 and all(x[2]for x in a['results'])
  assert read(folder/'result.json')['released'] and read(folder/'faults.json')['sc_pf_large']>0
 for mode in [False,True]:
  guard();mc['check'](mode)
def check_release(t):
 h=read(t/'exp_a/scene-release.json')
 assert h['guest_released'] and h['scene_released']
 assert not Path('/proc',str(read(t/'private-runtime.json')['pid'])).exists()
def hw(t,row):
 h=read(t/'exp_a/measured-vcpus.json')
 q=read(t/'qemu-identity.json')
 b=read(t/'exp_a/boot-evidence.json')
 v=read(t/'formal-start.json')
 assert h['pid']==q['pid']==b['guest_pid'] and q['vcpu_handles']==h['vcpu_handles']==['0','1']
 assert h['launch_flags']==q['launch_flags'] and b['guest_cpu']==2 and q['kvm_device_open'] and q['kvm_vm_open']
 assert v['resources']==row['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert v['gate']=='kernel' and v['kernel']==row['kernel']==b['kernel_sha256']==mc['sha236']==read(t/'kernel-transition.json')['observed']
 assert read(t/'seed-storage.json')['top_sha256']==row['seed_image']
 assert sha(Path('/tmp')/('eos-'+t.name[3:])/'starryos.elf')==row['kernel']
def one(loaded):
 guard()
 key='loaded240' if loaded else 'stop239';base='loaded134' if loaded else 'stop133'
 state('preflight',group=key)
 with contextlib.ExitStack()as g:
  u,st=runpy.run_path(str(R/'pair.py'))['locked'](g)
  assert key not in st and not st['current_trial'] and not list(u['fm'].qemu_pids())
  assert not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
  if loaded:assert st['stop239']['phase']=='reviewed' and st['stop239']['records'][0]['accepted133']
  original=st[base]['records'];assert len(original)==11
  order,folder,driver=mc['check'](loaded,True)
  fcntl.flock(g.enter_context((folder/'validation.lock').open('a')),fcntl.LOCK_EX|fcntl.LOCK_NB)
  row,=read(order)['qualification'];assert not row['formal'] and row['qualification_only'] and row['group_round']==1
  assert row['sample_hz']==30 and row['slide_limit_mm']==row['motion_threshold_mm']==5
  assert all(sha(k)==v for k,v in row['source_sha256'].items())
  ops=runpy.run_path(str(driver))
  t,j,r,mark=ops['paths'](row)
  assert not any(p.exists() for p in (t,j,r,mark,r.with_suffix('.log'),Path('/tmp')/('eos-'+t.name[3:])))
  assert sha(ops['MATRIX'])==row['baseline']
  receipt=D/(key+'.pending.json')
  ticket=dict(group=key,owner=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),directory=t.name,started=now(),order=str(order),order_sha=sha(order),driver_sha=sha(driver))
  m['put'](receipt,ticket)
  guard();assert read(P/'state.json')==st
  obj=dict(phase='running',running=ticket,order=str(order),order_sha=sha(order),records=[],kernel=row['kernel'],seed=row['seed_image'])
  st[key]=obj;st.update(updated=now(),status=key+'_running',current_trial=t.name)
  u['atomic'](P/'state.json',st);state('running',group=key,directory=t.name)
  ops['execute'](row)
  assert not list(u['fm'].qemu_pids()) and st==read(P/'state.json')
  check_release(t)
  obj.update(phase='audit_pending',receipt=sha(r));st.update(updated=now(),status=key+'_audit',current_trial=None)
  u['atomic'](P/'state.json',st);state('auditing',group=key,directory=t.name)
  hw(t,row)
  rec=ops['review_only' if loaded else 'review'](row)
  assert rec==read(mark) and not rec['formal'] and rec['paired']
  assert rec['execution'] and all(rec['execution']!=x.get('execution')for x in original)
  assert all(rec['execution']!=x.get('execution')for c in read(ops['MATRIX'])['formal_cells']for x in c['trials'])
  if loaded:
   evidence=ops['inspect134'](row)
   ok=evidence['accepted134'] and max(evidence['stop_mm'],evidence['peak_after_hold_mm'],evidence['hold_mm'])<5
  else:
   assert ops['kernel_roles'](row,read(t/'result.json'),t)
   evidence=ops['extra'](row,rec,original)
   ok=evidence['accepted133'] and max(evidence['stop_mm'],evidence['hold_mm'])<5
  assert read(P/'state.json')==st and not list(u['fm'].qemu_pids()) and sha(ops['MATRIX'])==row['baseline']
  result=D/(key+'.review.json')
  m['put'](result,dict(measured=evidence,original=original[0],accepted=bool(ok),released=True,ticket=ticket))
  obj.update(phase='reviewed' if ok else 'failed_retained',running=None,records=[evidence],released=True,review=str(result),review_sha=sha(result))
  st.update(status=key+'_'+obj['phase'],updated=now());u['atomic'](P/'state.json',st)
  receipt.rename(D/(key+'.ticket.json'))
  state(obj['phase'],group=key,directory=t.name,stop=evidence['stop_mm'],hold=evidence['hold_mm'],ack=evidence['ack_ms'])
  assert ok
def main():
 with (R/'owner.lock').open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  guard();owner=read(R/'owner.json')
  assert not m['alive'](owner['pid'],owner['ticks']) and not m['alive'](*m['load']()['prior'])
  assert not read(P/'state.json')['current_trial'] and not list(D.glob('*.pending.json'))
  m['put'](R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),role='stops239q',started=now()),True)
  one(False);runpy.run_path(str(D/'report.py'));one(True);runpy.run_path(str(D/'report.py'))
  state('qualification_reviewed')
if __name__=='__main__':
 assert sys.argv[1:]==['--after-238']
 with (D/'watch.lock').open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  assert not (D/'phase.json').exists()
  try:
   wait()
   with (D/'run.log').open('x')as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):main()
  except BaseException as e:
   old=read(D/'phase.json')
   state('review_required',previous=old,kind=type(e).__name__,frames=[(Path(f.filename).name,f.lineno)for f in traceback.extract_tb(e.__traceback__)[-8:]])
   sys.exit(1)
