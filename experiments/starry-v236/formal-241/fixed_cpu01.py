from pathlib import Path
import runpy,sys,os,contextlib
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'matrix.py'))
globals().update({k:v for k,v in lib.items()if not k.startswith('_')})
def register(stage,n,files):
 a=matrix()
 assert a==read(D/'matrix.json') and len([t for t in a['slots']if t['stage']==stage])==n
 if (C/'已锁版.json').exists():
  sealed=read(C/'已锁版.json')
  assert sealed['mode']=='dual236-formal' and sealed['matrix']==canonical(a) and sealed['kernel']==K2
 spec=dict(stage=stage,through=n,matrix=canonical(a),kernel=K2,resources=RES,runner=Path(__file__).name,sha=sha(__file__),files={str(p):sha(p)for p in files})
 ready=D/'ready';ready.mkdir(exist_ok=True)
 p=ready/(stage+'.json')
 if not p.exists():exclusive(p,spec)
 assert read(p)==spec
 print(stage,n,'prepared only')

import subprocess
parts=runpy.run_path(str(D/'fixed_sources.py'))
generate=parts['generate']
ql=parts['oldreg']
live=P/'loaded-v74a/run_live_mc239a.py'
def qualify_env(st,dest,order):
 z=runpy.run_path(str(ql))
 src=ql.read_text()
 code=src[src.index('def qualify_record110():'):src.index('def register_formal110():')]
 code=code.replace("st['core132a']","st['core212a']").replace("pc/'s4-v132a-formal'","pc/'s4-v212a-formal'")
 assert code.count("st['core212a']")==1
 z.update(st=st,D112=dest,O112=order)
 exec(compile(code,str(ql),'exec'),z)
 return z['qualify_record110']
def install(idle):
 key,book,files,dest,order=generate(idle)
 with contextlib.ExitStack()as g:
  u,st=runpy.run_path(str(R/'pair.py'))['locked'](g)
  assert not st['current_trial'] and key not in st and not list(u['fm'].qemu_pids())
  assert not dest.exists() and not order.exists() and all(not p.exists()for p in files)
  assert sha(live)==sha(C/'stops-239/preview-run_live_mc239a.py')
  assert sha(ELF)==K2==st['chain238a']['kernel']
  parent=st['core132a']
  assert all(sha(k)==h for k,h in parent['sealed'].items())
  if idle:
   a=st['core212a']
   assert a['phase']=='complete_reviewed'and a['records'][0]['passed'] and len(a['records'])==12
   assert book['runs'][0]['predecessor']==a['records'][0]['directory']
  for row in book['runs']:
   assert not (B/row['directory']).exists()and not(Path('/tmp')/('eos-'+row['directory'][3:])).exists()
  dest.mkdir();(dest/'validation.lock').touch(exist_ok=False)
  for p,x in files.items():
   with p.open('x')as f:f.write(x)
  exclusive(order,book);exclusive(dest/'registration.json',book)
  assert sha(order)==sha(dest/'registration.json')
  seals=dict(parent['sealed'])
  if idle:seals.update(st['idle135b']['sealed'])
  seals.update({str(p):sha(p)for p in [*files,parts['seal'],live,S/'stage_invariant_tsc_mc238.py',dest/'registration.json',D/'fixed_sources.py',D/'fixed.py',R/'idle.py',ql]})
  st[key]=dict(tag=book['tag'],kernel=K2,seed=parent['seed'],phase='ready',order=str(order),order_sha256=sha(order),sealed=seals,controller=parent['controller'],records=[],running=None,formal_root=str(dest),pending=None)
  st.update(status=key+'_ready',updated=now());u['atomic'](P/'state.json',st)
def execute(idle,index,ticket):
 key='idle213b'if idle else 'core212a'
 st=read(P/'state.json');a=st[key];dest=Path(a['formal_root']);order=Path(a['order'])
 assert not st['current_trial'] and not a['running'] and a['phase'] in ('ready','reviewed') and len(a['records'])==index
 assert sha(order)==a['order_sha256']==sha(dest/'registration.json') and a['kernel']==K2
 assert all(sha(k)==v for k,v in a['sealed'].items())
 for r in a['records']:
  old=B/r['directory']
  assert r['passed'] and sha(old/'v132-reviewed.json')==r['review_sha256'] and sha(old/'fixed-result.json')==r['result']
  assert read(old/'priority-verdict.json')['released']
  if r.get('extra'):assert sha(r['extra'])==r['extra_sha']
 row=read(order)['runs'][index];root=B/row['directory']
 assert row['formal']==(idle or index>=2) and row['kernel']==K2 and row['seed_image']==a['seed']
 if not idle and index>=2:assert sha(dest/'qualification-extra.json')==a['qualification_sha']
 assert not root.exists()and not list(R.glob('nl*/pending.json')) and not list((R/'pending').glob('*.json'))
 assert not (C/'PAUSE').exists()and not (D/'PAUSE').exists()
 current=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
 assert current<dt.datetime(2026,12,21,20)
 print('starting',key,index,root.name,flush=True)
 with (D/'logs'/(ticket['id']+'-%02d.log'%index)).open('xb')as log:
  rc=subprocess.run([sys.executable,'-Bu',str(dest/'run_dual236.py'),str(index)],stdout=log,stderr=subprocess.STDOUT).returncode
 assert rc==0
 with contextlib.ExitStack() as g:
  u,st=runpy.run_path(str(R/'pair.py'))['locked'](g)
  a=st[key];v=a['last']
  assert not st['current_trial']and not list(u['fm'].qemu_pids()) and a['phase']=='audit_pending'
  assert v['index']==index and v['directory']==root.name and v['released'] and v['passed']
  assert len(v['audits'])==len(row['audits']) and all(v['audits'].values()) and not Path('/proc',str(v['owner'])).exists()
  rev=runpy.run_path(str(dest/'review_dual236.py'));q=rev['evaluate'](root);r=q['summary']
  assert q['passed'] and all(q['checks'].values()) and q['physical']['strict_pass'] and all(q['physical']['checks'].values())
  assert q['controller']==rev['controller110']() and q['raw']['end_grippers_released'] and q['raw']['carry_hold_stable']
  assert r['physical_host_commands']==24 and r['formal']==row['formal'] and r['load']==row['load'] and r['group_round']==row['group_round']
  assert q['matched']==q['counts']['jobs_completed']==len(q['timing']) and not q['clock']['requires_review'] and q['ratio']['consistent']
  assert len(set(r['executions']))==len(r['executions'])==4
  used={j for label in ('core132a','idle135b','core212a','idle213b','chain202a','chain203a','language236','chain238a','chain209a','language208','language210')for h in st.get(label,{}).get('records',[]) for j in h.get('executions',[])}
  assert used.isdisjoint(r['executions'])
  start=read(root/'formal-start.json')
  assert start['resources']==RES and start['kernel']==K2==read(root/'kernel-transition.json')['observed']
  assert read(root/'qemu-identity.json')['vcpu_handles']==read(root/'exp_a/measured-vcpus.json')['vcpu_handles']==['0','1']
  assert all(sha(root/k)==v for k,v in q['digests'].items())
  extra={}
  if idle or index<2:
   extra['power']=rev['power110'](root);extra['usage']=rev['monitor_result'](root,[])
   assert not extra['power']['count'] and all(x['span']>=x['elapsed_s']-3 for x in extra['usage']['steps'])
   assert [x['execution']for x in extra['usage']['steps']]==r['executions']
   if idle:
    extra['phase']=runpy.run_path(str(R/'idle.py'))['idle_steps'](root)
    assert r['executions']==[x['execution']for x in extra['phase']]
  else:
   extra=rev['formalextra'](root,q)
  assert read(P/'state.json')==st and not list(u['fm'].qemu_pids())
  proof=dest/('evidence-%02d.json'%index)
  exclusive(proof,extra);exclusive(root/'v132-reviewed.json',q)
  result=dict(r,directory=root.name,passed=q['passed'],review_sha256=sha(root/'v132-reviewed.json'),result=sha(root/'fixed-result.json'),extra=str(proof),extra_sha=sha(proof))
  a['records'].append(result);a.update(phase='reviewed',running=None)
  if index==1 and not idle:
   a.update(phase='qualification_reviewed',pending='formal_candidate')
   value=qualify_env(st,dest,order)()
   exclusive(dest/'qualification-extra.json',value)
   a.update(phase='reviewed',pending=None,qualification_sha=sha(dest/'qualification-extra.json'))
  if index==(9 if idle else 11):a.update(phase='complete_reviewed')
  st.update(status=key+'_'+a['phase'],updated=now());u['atomic'](P/'state.json',st)
  print('reviewed',root.name,r['elapsed_s'],r['lift_mm'],r['final_xy_mm'],flush=True)
  return root,proof,row
def run(t,ticket):
 assert t['stage']=='fixed-s4' and 1<=t['n']<=10
 idle=t['stage']=='fixed-idle';key='idle213b'if idle else 'core212a'
 n=t['n'];cell=8 if idle else 24
 assert t['refs']==[[cell,n,t['control']]]
 if key not in read(P/'state.json'):
  assert n==1;install(idle)
 if not idle and n==1:
  for i in (0,1):
   a=read(P/'state.json')[key]
   if len(a['records'])==i:execute(False,i,ticket)
   assert read(P/'state.json')[key]['records'][i]['passed']
 root,proof,row=execute(idle,n-1 if idle else n+1,ticket)
 assert row['formal'] and row['pair']==n and (row['baseline'] if idle else row['directory'].replace('-v212a-','-'))==t['control']
 files=[proof,root/'v132-reviewed.json',root/'fixed-result.json',root/'formal-start.json',root/'priority-verdict.json',root/'qemu-identity.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json']
 if not idle:files.extend([root/'s4-overlap.json',proof.parent/'qualification-extra.json',root/'cpu-interval-audit.json',D/'dispatch-fixed-cpu01/manifest.json'])
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(f):sha(f)for f in files},results=[[cell,n,True]])
def prepare():
 s=read(P/'state.json')
 for idle in [False,True]:
  key,book,files,dest,order=generate(idle)
  assert all(not p.exists()for p in files) and not order.exists()
  for p,x in files.items():
   if p.name.startswith('postcompare_fixed') and p.name.endswith('_clock.py'):
    assert ('bind_fixed_'+book['tag'])in x and 'run_live_mc239a.py'in x and 'smp'in x
   if p.name=='review.py':
    assert 'vcpu_threads'in x and 'len(tids)==2'in x and "st['"+key+"']['kernel']" in x
   if p.name=='run.py':assert str(order.name) in x and "st['"+key+"']" in x
  if not idle:assert callable(qualify_env(s,dest,order))
  register('fixed-idle'if idle else 'fixed-s4',10,[D/'fixed_sources.py',ql,R/'idle.py',parts['seal'],S/'stage_invariant_tsc_mc238.py',C/'stops-239/preview-run_live_mc239a.py',Path(s[parts['paths'](idle)[0]]['order'])])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];prepare()
