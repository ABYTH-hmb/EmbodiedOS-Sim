"""Independent S3 retest at a verified formal boundary. Any unreviewed attempt stops here."""
from pathlib import Path
import runpy,sys,os,json,time,contextlib,fcntl,traceback,socket,ssl,datetime as dt
R=Path(__file__).resolve().parent.relative_to(Path.cwd());P=R.parent;W=P.parent;B=W.parent;Q=W/'ce-validation';D=R/'nl172'
m=runpy.run_path(str(R/'relay142.py'));read=m['read'];sha=m['sha'];put=m['put'];z=m['load']()
def check_plan():
 spec=read(D/'registration.json')
 assert spec['plan']==sha(R/'plan.json') and spec['kernel']==z['kernel']and spec['parent']==z['image']
 assert all(sha(k)==v for k,v in spec['files'].items())
 assert all(sha(k)==v for k,v in spec['original_results'].items())
 assert sha(W/'postcompare-language-v172.json')==sha(D/'order.json')
 assert not list((R/'pending').glob('*.json')) and not (D/'pending.json').exists()
 assert not read(P/'state.json')['current_trial']
 return spec
def one(n):
 spec=check_plan();stage='single-idle';slot=z['stages'][stage]['slots'][n-1]
 row=read(D/'order.json')['runs'][n-1]
 assert row['family']==stage and row['pair']==n and row['reference_trial']==slot
 assert row['qualified_top_sha256']==spec['actual_image']and row['kernel']==z['kernel']
 assert not (D/('review-%02d.json'%n)).exists()
 t=B/row['directory'];assert not t.exists()and not (Path('/tmp')/('eos-'+t.name[3:])).exists()
 runner=runpy.run_path(str(R/'language161.py'));base=runpy.run_path(str(R/'pair149.py'))
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g)
  assert not list(u['fm'].qemu_pids()) and not (Q/'priority.active').exists()
  ledger=st.setdefault('language172',dict(phase='ready',single_order_sha=sha(D/'order.json'),records=[]))
  assert ledger['phase']in ('ready','reviewed')and len(ledger['records'])==n-1
  with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
   with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
  donor=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
  cmd=[sys.executable,'-Bu',str(W/'postcompare_language_v172_clock.py'),str(n),'--attempt=1','--design-single-idle','--gate','--feedback','--reuse=/tmp/eos-'+donor['joint'][3:],'--combined','--cycles']
  assert u['priority'].inherited_slot()==os.getpid()
  run=dict(directory=t.name,started=m['now'](),formal=True,load='idle',owner=os.getpid())
  ticket=dict(stage=stage,n=n,id='supplement-172-%02d-%d'%(n,time.time_ns()),slot=slot,spec=sha(D/'registration.json'))
  put(D/'pending.json',ticket);put(D/(t.name+'.start.json'),run)
  ledger.update(phase='running',owner=os.getpid(),running=t.name,dispatch=ticket['id'])
  st.update(status='language172_running',current_trial=t.name,updated=m['now']());u['atomic'](P/'state.json',st)
  m['event']('running',stage='supplement172',n=n,slot=slot,dispatch=ticket['id'])
  with (D/(t.name+'.log')).open('x')as log:rc=u['monitor86'](cmd,log,t,D)
  rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').exists()else{}
  pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
  result=read(t/'design-formal.json')if(t/'design-formal.json').exists()else{}
  end=dict(run,ended=m['now'](),released=clean,submitted=result.get('submitted'),passed=bool(rc==0 and result.get('passed')),returncode=rc)
  if t.exists():put(t/'priority-verdict.json',end)
  put(D/(t.name+'.end.json'),end)
  ledger.update(phase='audit_pending'if clean else'reconcile',running=None if clean else t.name,last=end)
  st.update(status='language172_'+ledger['phase'],current_trial=None if clean else t.name,updated=m['now']());u['atomic'](P/'state.json',st)
  assert clean and end['passed']
  assert read(t/'https-mss.json')==read(B/'D2-formal-pilotdrop-v1-v152a-opt12-cycles-r1/https-mss.json')
  a=read(t/'formal-start.json');control=read(B/slot/'formal-start.json')
  assert all(a[k]==control[k]for k in ('resources','gate','load','layout','mechanisms','scene_key','delay_ms','seed','ablation'))
  assert a['kernel']==read(t/'kernel-transition.json')['observed']==z['kernel']and read(t/'seed-storage.json')['top_sha256']==spec['actual_image']
  import bind_fixed_v92
  power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
  boot=bind_fixed_v92.boot(t);assert boot['verified']
  boxes=runner['check'](t,row);ids=[x for b in boxes for x in b['execution_ids']]
  assert len(ids)==len(set(ids))==4 and not set(ids).intersection(x for k in ['language172','language156']for h in st[k]['records']for x in h.get('executions',[]))
  proof=D/('review-%02d.json'%n)
  put(proof,dict(stage=stage,passed=True,boxes=boxes,executions=ids,power=power,boot=boot,terminal=sha(t/'design-formal.json'),kernel=a['kernel'],seed=spec['actual_image'],release=sha(t/'exp_a/scene-release.json')))
  ledger['records'].append(dict(stage=stage,index=n,directory=t.name,passed=True,boxes=boxes,executions=ids,review=str(proof),review_sha=sha(proof)))
  ledger.update(phase='reviewed');st.update(status='language172_reviewed',updated=m['now']());u['atomic'](P/'state.json',st)
  (D/'pending.json').rename(D/(ticket['id']+'.json'))
  m['event']('reviewed',stage='supplement172',n=n,directory=t.name,passed=1,elapsed_s=boxes[0]['elapsed_s'],xy=boxes[0]['final_xy_mm'])
def main():
 assert __debug__
 os.umask(0o077)
 with (R/'owner.lock').open('a')as l:
  fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB)
  old=read(R/'owner.json');assert not m['alive'](old['pid'],old['ticks'])and not m['alive'](*z['prior'])
  check_plan();assert m['choose'](z,m['tickets'](z))[:2]==('motion',28)
  put(R/'owner.json',dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),started=m['now'](),role='supplement172'),True)
  try:
   assert m['verifyhead'](z)==read(R/'prior.json');assert m['report']()
   st=read(P/'state.json')
   for n in range(1+len(st.get('language172',{}).get('records',[])),6):
    one(n)
   check_plan()
  except BaseException as e:
   frames=[[Path(v.filename).name,v.lineno]for v in traceback.extract_tb(e.__traceback__)]
   m['event']('needs_codex',stage='supplement172',error=type(e).__name__,frames=frames)
   sys.exit(2)
 os.execv(sys.executable,[sys.executable,'-Bu',str(R/'relay142.py')])
if __name__=='__main__':main()
