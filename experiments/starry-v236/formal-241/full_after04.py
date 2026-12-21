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

import socket,ssl
F=P/'chain-v209a';N=R/'nl209';A=W/'postcompare-chain-v209a.json'
def route(x):
 for token in ('v238a','chain238a','mc238','observer238','run238','check238','nl238'):
  x=x.replace(token,token.replace('238','209'))
 return x
def generate():
 s=read(P/'state.json')
 a=s['chain238a']
 assert a['phase']=='complete_reviewed' and a['released'] and len(a['records'])==5 and a['kernel']==K2
 assert all(r['passed'] and r['strict']==2 for r in a['records'])
 assert sha(a['order'])==a['order_sha']
 # Keep the qualification ledger separate from the original five-slot
 # source template. Every retry must retain the resources and input contract.
 original=s['chain238a_r2_failed'];initial=read(R/'nl238/armed.json')
 assert original['phase']=='failed_retained' and a['continuation']=='v242a'
 assert original['kernel']==a['kernel'] and original['seed']==a['seed']
 assert sha(original['order'])==initial['order']==original['order_sha']
 assert initial['source']==original['sealed'] and all(a['sealed'][p]==h for p,h in original['sealed'].items())
 failed=read(original['archive']);assert sha(original['archive'])==original['receipt'] and not failed['strict_pair']
 excluded={eid for box in failed['boxes'] for eid in box['execution_ids']}
 assert len(excluded)==8 and not excluded.intersection(x for r in a['records']for x in r['executions'])
 book=read(original['order']);retry=read(a['order']);assert len(book['runs'])==len(retry['runs'])==5
 for n,(u,v)in enumerate(zip(book['runs'],retry['runs'])):
  assert all(v[k]==w for k,w in u.items() if k not in ('directory','protocol','registered','supplementary'))
  assert v['directory']==a['records'][n]['directory']==(u['directory'] if n==0 else u['directory'].replace('v238a','v242a'))
 book.update(version='v209a',registered=now());scripts={}
 for k,h in original['sealed'].items():
  f=Path(k);p=Path(route(k))
  if p==f:continue
  assert sha(f)==h and f.suffix in ('.py','.sh','.json')
  src=route(f.read_text()) if f.suffix!='.json' else f.read_text()
  if f.name=='run_live_v238a.py':
   ref=(C/'stops-239/preview-run_live_mc239a.py').read_text()
   i=ref.index('            from current_native_trial import qemu_runtime_identity')
   j=src.index('            (out / "boot-evidence.json").write_text')
   src=src[:j]+ref[i:ref.index('            emit(',i)]+src[src.index('            emit(',j):]
  if f.name=='postcompare_chain_v238a_prepare.py':
   assert src.count('boot["guest_cpu"]==1')==1
   src=src.replace('boot["guest_cpu"]==1','boot["guest_cpu"]==2')
  if f.name=='check238.py':
   assert src.count("'language236','chain209a'")==1
   assert src.count("  proof['frames']=")==1
   src=src.replace("  proof['frames']=", "  assert not set(ids).intersection(i for b in read(P/'chain-v242a/failure-r2.json')['boxes'] for i in b['execution_ids'])\n  proof['frames']=")
   src=src.replace("'language236','chain209a'","'language236','chain238a','language208','chain209a'")
  if p.suffix=='.py':compile(src,str(p),'exec')
  scripts[p]=src
 assert len(scripts)==19 and F/'audit_pair.py'in scripts and R/'run209.py'in scripts and N/'expected-wire.json'in scripts
 for n,r in enumerate(book['runs'],1):
  assert r['formal'] and r['load']=='S4' and r['pair']==n and r['strict_s4_requested'] and r['input_condition']=='design-verbatim'
  assert r['resources']==RES and r['seed_image']==a['seed'] and r['kernel']==K2 and r['solver_seconds']==3
  r.update(registered=book['registered'],directory=route(r['directory']),protocol=route(r['protocol']),supplementary='dual236-formal-v209a')
  assert r['directory']=='D2-postcompare-chain-s4-v209a-opt12-cycles-r%d'%n
 return scripts,book
def install():
 scripts,book=generate()
 assert not F.exists() and not N.exists() and not A.exists() and all(not p.exists()for p in scripts)
 with contextlib.ExitStack()as g:
  u,st=runpy.run_path(str(R/'pair149.py'))['locked'](g)
  a=st['chain238a']
  assert not st['current_trial'] and not list(u['fm'].qemu_pids()) and 'chain209a' not in st
  assert len(st['language208']['records'])==5 and st['language208']['phase']=='reviewed'
  assert all(sha(k)==v for k,v in a['sealed'].items()) and sha(ELF)==K2
  seed=runpy.run_path(str(R/'image177.py'))['verify'](W)
  assert seed['top_sha256']==a['seed'] and seed['fixed_parent']==a['parent']
  assert all(not(B/r['directory']).exists() and not (Path('/tmp')/('eos-'+r['directory'][3:])).exists()for r in book['runs'])
  F.mkdir();N.mkdir()
  for p,src in scripts.items():
   with p.open('x')as f:f.write(src)
   if p.suffix=='.sh':p.chmod(0o700)
  exclusive(A,book);exclusive(F/'registration.json',book)
  assert sha(A)==sha(F/'registration.json')
  sealed=dict(a['sealed']);sealed.update({str(p):sha(p)for p in scripts})
  info={k:a[k]for k in ('seed','parent','hardware','kernel')}
  st['chain209a']=dict(info,tag='v209a',phase='ready',sealed=sealed,order=str(A),order_sha=sha(A),records=[],running=None)
  exclusive(N/'armed.json',dict(source=sealed,created=now(),order=sha(A)))
  u['atomic'](P/'state.json',st)
def metrics(t,rec):
 rows=[]
 for i,b in enumerate(rec['boxes'],1):
  box=t/('box-%02d'%i);g=read(box/'gate-window.json');f=next(x for x in g if x['task']=='LocateObject')
  a=read(box/'after.json');before=read(box/'before.json')['counters'];delta={k:a[k]-before[k]for k in a if k.startswith('smp_sensor_')}
  assert delta['smp_sensor_eligible']>0 and delta['smp_sensor_frames']>0 and delta['smp_sensor_failures']==0
  assert delta['smp_sensor_relocated']==delta['smp_sensor_restored'] and delta['smp_sensor_primary']>0
  assert all(x['age_upper_ns']<=1500000000 for x in g if x['allowed'])
  q=read(t/'v209a-reviewed.json')['boxes'][i-1];obs=q['observables']
  rows.append(dict(pair=rec['pair'],box=i,passed=q['passed'],ms=(f['depth_validated_ns']-f['buffer_end_ns'])/1e6,first_ok=f['allowed'],xy=b['final_xy_mm'],seconds=b['elapsed_s'],lift=b['max_lift_m']*1000,dual=obs['dual_above_80mm'],clear=obs['clear'],held=b['held_s'],settled=b['settled_s'],calls=b['model_calls'],ids=b['execution_ids'],**delta))
 return rows

def run(t,ticket):
 assert t['stage']=='chain-s4' and t['n']==5 and sha(D/'run209_after04.py')=='faa7a6e7243b3c14e4e328984be5d55421d5405082a1cd0c6199f28bd2a7afe5'
 n=t['n']
 if n==1 and not N.exists():install()
 st=read(P/'state.json');a=st['chain209a']
 assert not st['current_trial'] and not list(R.glob('nl*/pending.json'))
 assert a['phase'] in ('ready','reviewed') and len(a['records'])==n-1 and not a['running'] and (n==1 or a['released'])
 assert sha(A)==sha(F/'registration.json')==a['order_sha']==read(N/'armed.json')['order']
 assert all(sha(k)==v for k,v in a['sealed'].items())
 row=read(A)['runs'][n-1];root=B/row['directory']
 assert row['pair']==n and row['baseline']==t['control'] and t['refs']==[[25,n,t['control']]]
 assert not root.exists() and not (Path('/tmp')/('eos-'+root.name[3:])).exists() and not list((Q/'reviews').glob(root.name+'-egress.jsonl'))
 with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
  with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
 rid=ticket['id']
 exclusive(N/'pending.json',dict(id=rid,n=n,directory=root.name,order=sha(A)))
 runpy.run_path(str(R/'observer209.py'))['run_with_observer'](root,[sys.executable,'-Bu',str(D/'run209_after04.py'),str(n)])
 rec=runpy.run_path(str(R/'check209.py'))['finish'](root,n)
 assert rec['passed'] and rec['physical']==2 and rec['prefix']==8 and rec['strict']==2
 assert sha(root/'v209a-reviewed.json')==rec['review_sha']and sha(root/'design-s4-chain.json')==rec['result']
 records=read(P/'state.json')['chain209a']['records']
 assert len(records)==n and [v['pair'] for v in records]==list(range(1,n+1))
 assert records[2]==read(D/'proofs'/'chain-s4-003-1797734630431513306.json')['review']
 assert not records[2]['passed'] and len(records[2]['executions'])==4
 assert records[3]==read(D/'proofs'/'chain-s4-004-1797735753298665645.json')['review']
 assert not records[3]['passed'] and records[3]['strict']==1 and len(records[3]['executions'])==8
 assert all(v['passed'] and len(v['executions'])==8 for v in records if v['pair'] not in (3,4))
 assert len({i for v in records for i in v['executions']})==8*(n-1)+4
 rows=metrics(root,rec)
 assert all(x['lift']>=80 and x['held']>=1 and x['settled']>=1 and x['xy']<=5 and x['calls']>0 and x['dual']>0 and x['clear']>0 for x in rows)
 proof=D/'proofs'/(rid+'.json')
 exclusive(proof,dict(boxes=rows,review=rec))
 (N/'pending.json').rename(N/(rid+'.json'))
 files=[proof,A,N/'armed.json',root/'v209a-reviewed.json',root/'design-s4-chain.json',root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json']
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=rid,evidence={str(f):sha(f)for f in files},results=[[25,n,True]])
def prepare():
 scripts,book=generate()
 assert all(not p.exists() for p in scripts)
 a=read(P/'state.json')['chain238a']
 assert all(x['baseline']==y['control'] for x,y in zip(book['runs'],[v for v in matrix()['slots']if v['stage']=='chain-s4']))
 register('chain-s4',5,[Path(a['order']),R/'nl238/armed.json',W/'postcompare-chain-v238a.json',P/'chain-v242a/failure-r2.json',C/'stops-239/preview-run_live_mc239a.py',R/'nl238/completed.json',R/'image177.py',R/'pair149.py'])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];prepare()
