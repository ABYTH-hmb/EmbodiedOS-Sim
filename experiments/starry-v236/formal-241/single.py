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

import threading
U=R/'nl236';F=R/'nl208';order=W/'postcompare-language-v208.json'
def route(x):
 for a in ('v','nl','chain','language','verify','queue','supplement','supplement-'):x=x.replace(a+'236',a+'208')
 return x
def generate():
 reg=read(U/'registration.json');book=read(U/'order.json')
 assert reg['kernel']==K2 and reg['stage']=='single-idle' and reg['plan']==sha(R/'plan.json')
 assert reg['actual_image']==read(Q/'nl-v172/joint/seal.json')['top_sha256']
 assert len(book['runs'])==5 and book['origin']==sha(W/'design-native-idle-series-order.json')
 scripts={};hashes={}
 for key,h in reg['files'].items():
  p=Path(key);q=Path(route(key))
  if p==q:hashes[key]=h;continue
  assert p.suffix in ('.py','.sh')and sha(p)==h
  src=route(p.read_text())
  if p.name=='run_live_v74.py':
   ref=(C/'stops-239/preview-run_live_mc239a.py').read_text()
   q0=ref.index('            from current_native_trial import qemu_runtime_identity')
   q1=ref.index('            emit(',q0)
   p0=src.index('            (out / "boot-evidence.json").write_text')
   p1=src.index('            emit(',p0)
   src=src[:p0]+ref[q0:q1]+src[p1:]
  if p.name=='postcompare_language_v236_prepare.py':
   assert src.count('boot["guest_cpu"]==1')==1
   src=src.replace('boot["guest_cpu"]==1','boot["guest_cpu"]==2')
  if p.name=='queue236.py':
   assert src.count("['language208','language156'")==1
   src=src.replace("['language208','language156'","['language208','language236','chain238a','language156'")
   src=src.replace('supplement208','dualformal208').replace('supplement-208-','dualformal-208-')
  if p.suffix=='.py':compile(src,str(q),'exec')
  scripts[q]=src
  hashes[str(q)]=hashlib.sha256(src.encode()).hexdigest()
 assert len(scripts)==12 and R/'queue208.py' in scripts and R/'verify208.py'in scripts
 assert 'multicore-236/starryos-2.elf' in scripts[W/'postcompare_language_v208_clock.py']
 created=now()
 for n,x in enumerate(book['runs'],1):
  assert x['pair']==n and x['formal'] and x['mode']=='single' and x['kernel']==K2 and x['attempt']==1
  assert x['qualified_top_sha256']==reg['actual_image'] and x['input_condition']=='design-verbatim'
  new=route(x['directory']);assert new!=x['directory'] and new.startswith('D2-formal-design-single-idle-v208a-')
  x.update(directory=new,registered=created)
 reg=dict(reg,created=created,files=hashes,trial_role='dual236-formal: 5 fresh single-idle trials')
 return scripts,book,reg
def install():
 assert not F.exists() and not order.exists() and not read(P/'state.json')['current_trial']
 scripts,book,reg=generate()
 assert sha(ELF)==K2 and all(sha(k)==v for k,v in read(U/'registration.json')['files'].items())
 assert all(not p.exists()for p in scripts)
 for x in book['runs']:
  assert not(B/x['directory']).exists() and not (Path('/tmp')/('eos-'+x['directory'][3:])).exists()
 for p,src in scripts.items():
  p.parent.mkdir(exist_ok=True,parents=True)
  with p.open('x')as f:f.write(src)
  if p.suffix=='.sh':p.chmod(0o700)
 exclusive(F/'order.json',book);exclusive(order,book);exclusive(F/'registration.json',reg)
 runpy.run_path(str(R/'queue208.py'))['check_plan']()
def run(t,ticket):
 assert t['stage']=='single-idle'
 n=t['n'];st=read(P/'state.json')
 assert len(st.get('language208',{}).get('records',[]))==n-1 and not st['current_trial']
 if n==1 and not F.exists():install()
 jobs=runpy.run_path(str(R/'queue208.py'));reg=jobs['check_plan']()
 row=read(order)['runs'][n-1];root=B/row['directory']
 assert reg['kernel']==row['kernel']==K2 and reg['actual_image']==row['qualified_top_sha256']
 assert row['reference_trial']==t['control'] and row['input_condition']=='design-verbatim'
 old=read(U/'order.json')['runs'][n-1]
 assert all(row[k]==v for k,v in old.items()if k not in ('directory','registered'))
 assert root.name==route(old['directory']) and not root.exists()
 sample=runpy.run_path(str(C/'kernel236/trial236.py'))['sample_loop']
 samples=[];end=threading.Event()
 thread=threading.Thread(target=sample,args=(end,root,samples),daemon=True);thread.start()
 cp=D/'proofs'/(ticket['id']+'-cpu.json')
 try:jobs['one'](n)
 finally:
  end.set();thread.join(timeout=6);exclusive(cp,samples)
 state=read(P/'state.json');ledger=state['language208'];rec=ledger['records'][n-1]
 assert ledger['phase']=='reviewed' and not state['current_trial'] and not (F/'pending.json').exists()
 assert rec['passed']and rec['directory']==root.name and len(set(rec['executions']))==4 and sha(rec['review'])==rec['review_sha']
 assert len(samples)>=2
 usage={k:(v-samples[0]['ns'][k])/1e6 for k,v in samples[-1]['ns'].items()}
 assert len(usage)==2 and min(usage.values())>0
 x=runpy.run_path(str(C/'kernel236/compare.py'))['row'](208,n)
 assert x['kernel']==K2 and x['calls']>0 and x['lift_mm']>=80 and x['dual']>0 and x['settled']>=1 and x['mm']<=5
 assert x['smp_sensor_restored']==x['smp_sensor_relocated']
 x['approval_s']=runpy.run_path(str(R/'approval191.py'))['sample']('v208a',n,root)['after_approval']
 x['cpu_ms']=usage
 metrics=D/'proofs'/(ticket['id']+'.json')
 exclusive(metrics,x)
 files=[metrics,cp,Path(rec['review']),F/'registration.json',order,root/'qemu-identity.json',root/'formal-start.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json',root/'design-formal.json',root/'box-01/gate-window.json',root/'box-01/scheduler-window.json']
 assert t['refs']==[[37,n,t['control']]]
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(f):sha(f)for f in files},results=[[37,n,True]])
def prepare():
 scripts,book,reg=generate()
 assert len({x['directory']for x in book['runs']})==5
 assert all(not p.exists() for p in scripts)
 for f in scripts:
  if f.suffix=='.py':assert not any(token in scripts[f] for token in ('/nl236/','v236a-','queue236.py','/idle-v236/'))
 register('single-idle',5,[U/'order.json',U/'registration.json',C/'kernel236/trial236.py',C/'kernel236/compare.py',C/'stops-239/preview-run_live_mc239a.py',R/'comparison191.py',R/'approval191.py',C/'smoke_b.py'])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];prepare()
