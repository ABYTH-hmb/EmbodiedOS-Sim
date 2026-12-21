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
F=R/'nl210';order=W/'postcompare-language-v210.json'
def route(x):
 for a in ('v','nl','chain','language','verify','queue','dualformal','dualformal-'):x=x.replace(a+'208',a+'210')
 return x
def sub(x,old,new):
 assert x.count(old)==1,(old,x.count(old))
 return x.replace(old,new)
def generate():
 scripts0,ref,reg=runpy.run_path(str(D/'single.py'))['generate']()
 scripts={}
 for p,s in scripts0.items():
  v=route(s)
  if p.name=='queue208.py':
   v=sub(v,"stage='single-idle'","stage='chain-idle'")
   v=sub(v,"'--design-single-idle'","'--design-chain-idle'")
   v=sub(v,'len(set(ids))==4','len(set(ids))==8')
   v=sub(v,"['language210','language236'","['language210','language208','chain209a','language236'")
  if p.name=='verify208.py':
   v=sub(v,'(single)-idle-v210a','(chain)-idle-v210a')
   v=sub(v,"stage=='single-idle'","stage=='chain-idle'")
  if p.name=='postcompare_language_v208_clock.py':
   v=sub(v,"and design_single and task['attempt']","and design_chain and task['boxes']==2 and task['attempt']")
  v=v.replace("single_order_sha","chain_order_sha")
  q=Path(route(str(p)));assert q!=p
  if q.suffix=='.py':compile(v,str(q),'exec')
  scripts[q]=v
 src=W/'design-native-idle-series-order.json'
 spec=read(src)['runs'];slots=M['load']()['stages']['chain-idle']['slots']
 assert len(slots)==5 and sha(src)==ref['origin']
 book=dict(origin=ref['origin'],runs=[])
 for n,slot in enumerate(slots,1):
  r,=[r for r in spec if r['directory']==slot]
  assert r['formal'] and r['mode']=='chain'and r['boxes']==2 and r['load']=='idle' and r['pair']==n
  assert r['input_condition']=='design-verbatim' and r['group']=='Opt1+Opt2'
  name=slot.replace('-opt12-cycles-','-v210a-opt12-cycles-')
  assert name!=slot and name.startswith('D2-formal-design-chain-idle-v210a-')
  book['runs'].append(dict(r,family='chain-idle',directory=name,attempt=1,kernel=K2,qualified_top_sha256=reg['actual_image'],registered=reg['created'],reference_trial=slot))
 keep={k:h for k,h in reg['files'].items()if Path(k)not in scripts0}
 keep.update({str(p):hashlib.sha256(v.encode()).hexdigest()for p,v in scripts.items()})
 assert len(keep)==len(reg['files'])
 reg.update(stage='chain-idle',files=keep,trial_role='dual236-formal: 5 fresh idle pairs')
 return scripts,book,reg
def install():
 assert not F.exists() and not order.exists() and not read(P/'state.json')['current_trial']
 scripts,book,reg=generate()
 assert sha(ELF)==K2 and all(not p.exists()for p in scripts)
 for x in book['runs']:
  assert not(B/x['directory']).exists() and not(Path('/tmp')/('eos-'+x['directory'][3:])).exists()
 for p,v in scripts.items():
  p.parent.mkdir(exist_ok=True,parents=True)
  with p.open('x')as f:f.write(v)
  if p.suffix=='.sh':p.chmod(0o700)
 exclusive(F/'order.json',book);exclusive(order,book);exclusive(F/'registration.json',reg)
 runpy.run_path(str(R/'queue210.py'))['check_plan']()
def metrics(root,rec):
 rows=[]
 for i,b in enumerate(rec['boxes'],1):
  box=root/('box-%02d'%i);g=read(box/'gate-window.json');q=read(box/'scheduler-window.json')
  f=next(x for x in g if x['task']=='LocateObject')
  r,=[x for x in q if x['invocation']==f['invocation'] and x['scope']=='reservation']
  assert (r['task_class'],r['low_ns'],r['high_ns'],r['period_ns'])==(1,2000000,3000000,33000000)
  assert r['registered'] and r['unregistered'] and f['buffer_released'] and f['post_request_locate']
  assert all(x['age_upper_ns']<=1500000000 for x in g if x['allowed'])
  a=read(box/'after.json');z=read(box/'before.json')['counters']
  delta={k:a[k]-z[k] for k in a if k.startswith('smp_sensor_')}
  assert delta['smp_sensor_frames']>0 and delta['smp_sensor_failures']==0 and delta['smp_sensor_relocated']==delta['smp_sensor_restored']
  assert b['max_lift_m']>=.08 and b['held_s']>=1 and b['settled_s']>=1 and b['final_xy_mm']<=5 and b['model_calls']>0
  rows.append(dict(box=i,result=b,first_ok=f['allowed'],ms=(f['depth_validated_ns']-f['buffer_end_ns'])/1e6,age=f['age_upper_ns']/1e6,cpu=(r['after_cpu_ns']-r['before_cpu_ns'])/1e6,exhaustions=r['after_cbs_exhaustions']-r['before_cbs_exhaustions'],**delta))
 return rows
def run(t,ticket):
 assert t['stage']=='chain-idle'
 n=t['n'];st=read(P/'state.json')
 assert len(st.get('language210',{}).get('records',[]))==n-1 and not st['current_trial']
 assert st['chain209a']['phase']=='complete_reviewed' and len(st['language208']['records'])==5
 if n==1 and not F.exists():install()
 jobs=runpy.run_path(str(R/'queue210.py'));reg=jobs['check_plan']()
 row=read(order)['runs'][n-1];root=B/row['directory']
 assert reg['kernel']==row['kernel']==K2 and reg['actual_image']==row['qualified_top_sha256']
 assert row['reference_trial']==t['control'] and row['input_condition']=='design-verbatim' and row['boxes']==2
 sample=runpy.run_path(str(C/'kernel236/trial236.py'))['sample_loop']
 samples=[];end=threading.Event()
 thread=threading.Thread(target=sample,args=(end,root,samples),daemon=True);thread.start()
 cp=D/'proofs'/(ticket['id']+'-cpu.json')
 try:jobs['one'](n)
 finally:
  end.set();thread.join(timeout=6);exclusive(cp,samples)
 state=read(P/'state.json');ledger=state['language210'];rec=ledger['records'][n-1]
 assert ledger['phase']=='reviewed' and not state['current_trial'] and not (F/'pending.json').exists()
 assert rec['passed'] and rec['directory']==root.name and len(set(rec['executions']))==8 and sha(rec['review'])==rec['review_sha']
 assert len(samples)>=2 and len(rec['boxes'])==2
 usage={k:(v-samples[0]['ns'][k])/1e6 for k,v in samples[-1]['ns'].items()}
 assert len(usage)==2 and min(usage.values())>0
 proof=D/'proofs'/(ticket['id']+'.json')
 exclusive(proof,dict(boxes=metrics(root,rec),cpu_ms=usage))
 files=[proof,cp,Path(rec['review']),F/'registration.json',order,root/'qemu-identity.json',root/'formal-start.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json',root/'design-formal.json']
 for i in [1,2]:
  for f in ['gate-window.json','scheduler-window.json']:files.append(root/('box-%02d'%i)/f)
 assert t['refs']==[[9,n,t['control']]]
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(f):sha(f)for f in files},results=[[9,n,True]])
def prepare():
 scripts,book,reg=generate()
 assert len(scripts)==12 and len(book['runs'])==5 and all(not p.exists()for p in scripts)
 assert 'chain_order_sha' in scripts[R/'verify210.py'] and 'chain_order_sha' in scripts[R/'queue210.py']
 register('chain-idle',5,[D/'single.py',W/'design-native-idle-series-order.json',R/'nl236/registration.json',C/'kernel236/trial236.py',C/'stops-239/preview-run_live_mc239a.py',C/'smoke_b.py'])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];prepare()
