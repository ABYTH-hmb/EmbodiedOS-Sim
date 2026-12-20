from pathlib import Path
import runpy,sys,os,contextlib
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'matrix.py'))
globals().update({k:v for k,v in lib.items()if not k.startswith('_')})
def register(stage,n,files):
 a=matrix()
 assert a==read(D/'matrix.json') and len([t for t in a['slots']if t['stage']==stage])==n
 assert not (C/'已锁版.json').exists()
 spec=dict(stage=stage,through=n,matrix=canonical(a),kernel=K2,resources=RES,runner=Path(__file__).name,sha=sha(__file__),files={str(p):sha(p)for p in files})
 ready=D/'ready';ready.mkdir(exist_ok=True)
 p=ready/(stage+'.json')
 if not p.exists():exclusive(p,spec)
 assert read(p)==spec
 print(stage,n,'prepared only')

E=C/'parallel-237';engine=E/'engine.py'
tag='v237f';seed=Q/'parallel-v106a/joint/seal.json'
orig=P/'parallel-review-formal-v98.py'
def sub(x,a,b):
 assert x.count(a)==1
 return x.replace(a,b)
def review_source():
 y=orig.read_text()
 y=sub(y,"P98/'parallel-runner-v98.py'","Path(__file__).parent.parent/'parallel-237/engine.py'")
 y=sub(y,'dict(vcpu=1,','dict(vcpu=row["vcpu"],')
 y=sub(y,"  res=detailed98(t,row98)",'''  hw=read(t/'exp_a/measured-vcpus.json');obs=read(t/'qemu-identity.json')
  assert hw['pid']==obs['pid']==read(t/'formal-start.json')['guest_pid']
  assert hw['vcpu_handles']==obs['vcpu_handles']==['0','1'] and row98['vcpu']==2
  assert hw['launch_flags']==obs['launch_flags'] and obs['kvm_vm_open'] and obs['kvm_device_open']
  assert row98['iterations']==30 and row98['formal'] and row98['deadline_ms']==[1000,1000,500]
  res=detailed98(t,row98)''')
 y=sub(y,"使用 1 个虚拟处理器","使用 2 个虚拟处理器")
 y=sub(y,"cp=dc/f","cp=Path(__file__).parent/f")
 y=sub(y,"note=V/","note=Path(__file__).parent/")
 y=sub(y,'20261218.csv','formal.csv')
 y=y[:y.index("  subprocess.run([sys.executable,'-B',str(V/'report.py')],check=True)")]+"  atomic(pc/'state.json',st)\n"
 return compile(y,str(D/'review237f.py'),'exec')
def checked(e,k):
 x=runpy.run_path(str(R/'parallel.py'))
 assert x['z']['kernel']==read(R/'plan.json')['kernel']
 x['inspect'].__globals__['z']=dict(x['z'],kernel=k)
 results=x['inspect'](e,True)
 assert len(results)==60 and e['kernel']==k and e['seed']==read(seed)['top_sha256']
 return results
def run(t,ticket):
 assert t['stage']=='parallel' and t['n']==1 and len(t['refs'])==60
 evidence=read(E/'accepted.json')
 with contextlib.ExitStack()as g:
  u,s=runpy.run_path(str(R/'pair.py'))['locked'](g)
  assert evidence['review']==s['parallel98']['history'][-1] and evidence['review']['tag']=='v237q'
  assert evidence['review']['qualified'] and len(evidence['results'])==16 and all(r[2]for r in evidence['results'])
  assert not list(u['fm'].qemu_pids()) and not s['current_trial']
  for p in [engine,E/'review.py',S/'parallel_mc237.py',W/'parallel_q2_prepare_mc237.py',B/'D2-hwaccel-verification/run_live_mc237.py']:
   assert sha(p)==sha(E/('preview-'+p.name))
 x=runpy.run_path(str(engine))
 assert x['kernel98']()==K2
 x['register98'](tag,True,seed,'候选双核正式三路并发。专用镜像与资格一致。空闲、满载各 30 轮，每轮同时发送三项请求，分别计时。')
 a=read(P/'state.json')['parallel98']
 row,=read(a['order'])['runs']
 assert a['tag']==tag and a['formal'] and a['phase']=='ready'
 assert row['seed_image']==evidence['review']['seed'] and row['kernel']==K2 and row['vcpu']==2
 assert row['iterations']==30 and row['mib']==4096 and row['solver_seconds']==3 and row['deadline_ms']==[1000,1000,500]
 runpy.run_path(str(engine))['launch98'](tag)
 a=read(P/'state.json')['parallel98']
 assert a['tag']==tag and a['phase']=='audit_pending' and a['last']['passed'] and a['last']['released']
 scope=dict(__file__=str(D/'review237f.py'),__name__='formal_review')
 exec(review_source(),scope)
 scope['make98'](tag,'真实双核，无运动，分别统计业务结果与按期率。','正式试次单独计分，逾期保留。')
 a=read(P/'state.json')['parallel98'];e=a['history'][-1]
 assert a['phase']=='reviewed' and e['tag']==tag and e['directory']==row['directory']
 out=checked(e,K2)
 root=B/e['directory']
 files=[a['order'],e['summary'],e['report'],e['csv'],root/'priority-verdict.json',root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/measured-vcpus.json',root/'exp_a/scene-release.json']
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(p):sha(p)for p in files},results=out)
def prepare():
 review_source()
 u=runpy.run_path(str(E/'preview-engine.py'))
 r=u['template98'](tag,True)
 assert r['iterations']==30 and r['deadline_ms']==[1000,1000,500]
 t,=[v for v in matrix()['slots']if v['stage']=='parallel']
 assert t['control']==r['directory'] and t['refs'][0][:2]==[14,1] and t['refs'][-1][:2]==[30,30]
 previous=next(q for q in u['st']['parallel98']['history'] if q['tag']=='v135f')
 old=checked(previous,read(R/'plan.json')['kernel'])
 assert [item[:2]for item in old]==[q[:2]for q in t['refs']]
 print('old formal only',len(old),sum(v[2]for v in old))
 register('parallel',1,[orig,R/'parallel.py',seed,W/'matched-parallel-formal-order.json',Path(r['clock']),*list(E.glob('preview-*.py'))])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'];prepare()
