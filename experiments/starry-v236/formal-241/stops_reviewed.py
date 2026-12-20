from pathlib import Path
import runpy,sys,os,fcntl,contextlib
D=Path(__file__).resolve().parent
M0=runpy.run_path(str(D/'matrix.py'));globals().update({k:v for k,v in M0.items() if not k.startswith('_')})
Q0=C/'stops-239'
def setup():
 return runpy.run_path(str(Q0/'after.py'))
def cfg(stage):
 assert stage in ('stop-empty','stop-loaded')
 return ('loaded240','loaded134','driver240a.py','accepted134') if stage=='stop-loaded' else ('stop239','stop133','driver239a.py','accepted133')
def validate(stage,st):
 key,base,script,passed=cfg(stage)
 a=st[key];proof=read(Q0/(key+'.review.json'))
 assert a['phase']=='reviewed' and a['released'] and not a['running'] and len(a['records'])==1
 assert a['kernel']==K2 and a['seed']==st['core132a']['seed'] and proof['accepted'] and proof['released']
 assert a['review_sha']==sha(Q0/(key+'.review.json')) and a['records'][0]==proof['measured']
 assert a['records'][0][passed] and not a['records'][0]['formal']
 order=Path(a['order']);assert sha(order)==a['order_sha']==proof['ticket']['order_sha']
 assert sha(Q0/script)==proof['ticket']['driver_sha']
 book=read(order);assert len(book['runs'])==10
 for n,row in enumerate(book['runs'],1):
  assert row['formal'] and not row['qualification_only'] and row['index']==n==row['group_round']
  assert row['resources']==RES and row['kernel']==K2 and row['seed_image']==a['seed']
  assert row['slide_limit_mm']==row['motion_threshold_mm']==5 and row['sample_hz']==30
  assert row['source_sha256']==book['qualification'][0]['source_sha256']
 return book
def verify_lease(lock):
 # pair.locked holds each existing validation.lock for the entire ExitStack.
 # A second open + LOCK_NB conflicts with our own first open file description.
 # Only accept a whole-file exclusive flock on this inode owned by this PID.
 inode=lock.stat().st_ino
 for fd in Path('/proc/self/fd').iterdir():
  try:
   if not fd.samefile(lock):continue
   details=(Path('/proc/self/fdinfo')/fd.name).read_text().splitlines()
  except FileNotFoundError:continue
  for line in details:
   fields=line.split()
   if (len(fields)==9 and fields[0]=='lock:' and fields[2:6]==['FLOCK','ADVISORY','WRITE',str(os.getpid())]
       and fields[6].endswith(':'+str(inode)) and fields[7:]==['0','EOF']):return
 raise RuntimeError('missing exclusive validation lease')
def run(t,ticket):
 stage=t['stage'];n=t['n'];loaded=stage=='stop-loaded'
 key,base,script,passed=cfg(stage);helpers=setup()
 with contextlib.ExitStack() as g:
  u,st=runpy.run_path(str(R/'pair.py'))['locked'](g)
  assert not st['current_trial'] and not list(u['fm'].qemu_pids())
  row=validate(stage,st)['runs'][n-1]
  assert all(sha(k)==v for k,v in row['source_sha256'].items())
  ops=runpy.run_path(str(Q0/script))
  root,j,rcpt,marker=ops['paths'](row)
  verify_lease(marker.parent/'validation.lock')
  assert not any(p.exists()for p in (root,j,rcpt,marker,rcpt.with_suffix('.log'),Path('/tmp')/('eos-'+root.name[3:])))
  assert sha(ops['MATRIX'])==row['baseline']
  assert row['directory']==root.name and root.name.startswith('D2-formal-')
  assert t['refs']==[[34 if loaded else 33,n,t['control']]]
  records=st.setdefault('formal241',dict(kernel=K2,seal=ticket['seal'],records={},running=None))
  assert records['kernel']==K2 and records['seal']==ticket['seal'] and not records['running']
  prior=[x for x in records['records'].values() if x['stage']==stage]
  # Independent simulation rounds may proceed after a recorded failed
  # measurement only with an explicit safety review of that exact receipt.
  assert len(prior)==n-1
  for index in range(1,n):
   ident='%s-%03d'%(stage,index)
   prev=records['records'][ident]
   a=read(D/'accepted'/(ident+'.json'))
   proof=D/'proofs'/(a['dispatch']+'.json')
   assert a['slot']==ident and a['seal']==ticket['seal'] and a['released'] and a['verified'] and a['formal']
   assert prev['proof_sha']==sha(proof)==a['evidence'][str(proof)]
   assert prev['stage']==stage and prev['execution']==a['execution'] and prev['directory']==a['directory']
   assert prev['ok'] is all(v[2] for v in a['results'])
   if not prev['ok']:
    review=read(D/'failure-review.json')[ident]
    assert review['receipt']==canonical(a) and review['safe_to_continue'] is True and review['analysis']
    assert review['proof_sha']==prev['proof_sha'] and review['execution']==prev['execution']
    released=read(B/a['directory']/'exp_a/scene-release.json')
    assert released['guest_released'] and released['scene_released']
    assert read(proof)['checks_passed'] is False

  assert read(P/'state.json').get('current_trial') is None
  records['running']=dict(ticket=ticket,directory=root.name)
  st.update(updated=now(),status='formal241_running',current_trial=root.name)
  u['atomic'](P/'state.json',st)
  ops['execute'](row)
  assert not list(u['fm'].qemu_pids()) and st==read(P/'state.json')
  helpers['check_release'](root)
  st.update(updated=now(),status='formal241_audit',current_trial=None)
  u['atomic'](P/'state.json',st)
  helpers['hw'](root,row)
  rec=ops['review_only' if loaded else 'review'](row)
  assert rec==read(marker) and rec['formal'] and rec['paired'] and rec['group_round']==n
  previous=st[base]['records']+st[key]['records']+prior
  assert rec['execution'] and all(rec['execution']!=r.get('execution')for r in previous)
  assert all(rec['execution']!=x.get('execution') for c in read(ops['MATRIX'])['formal_cells']for x in c['trials'])
  if loaded:ev=ops['inspect134'](row)
  else:
   assert ops['kernel_roles'](row,read(root/'result.json'),root)
   ev=ops['extra'](row,rec,previous)
  assert ev['formal'] and ev['execution']==rec['execution']
  ok=bool(ev[passed] and max(ev['stop_mm'],ev['hold_mm'],ev.get('peak_after_hold_mm',0))<5)
  assert st==read(P/'state.json') and sha(ops['MATRIX'])==row['baseline'] and not list(u['fm'].qemu_pids())
  proof=D/'proofs'/(ticket['id']+'.json')
  exclusive(proof,dict(ticket=ticket,record=ev,reference=st[base]['records'][n],checks_passed=ok))
  files=[proof,marker,rcpt,j,root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json',root/'result.json',root/'kernel-transition.json']
  receipt=dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],execution=rec['execution'],evidence={str(f):sha(f)for f in files},results=[[t['refs'][0][0],n,ok]])
  records['records'][t['id']]=dict(stage=stage,execution=rec['execution'],directory=root.name,ok=ok,proof_sha=sha(proof))
  records['running']=None
  st.update(updated=now(),status='formal241_reviewed'if ok else 'formal241_failure_retained')
  u['atomic'](P/'state.json',st)
  return receipt
