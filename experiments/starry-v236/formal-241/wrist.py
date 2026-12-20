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

support=runpy.run_path(str(D/'grouped.py'))
sub=support['sub'];H=support['H']
stage='wrist';stage_dir=D/'wrist219';install=R/'typed219';prior=R/'typed'
source=R/'typed.py'
origin=runpy.run_path(str(source))
clock=W/'serial_v219a_formal_wrist_clock_v1.py'
def transform(stamp):
 files={}
 control=read(origin['order'](stage))
 prefix='postcompare/serial-v135/typed'
 x=(prior/'serial_v136a_formal_wrist_clock_v1.py').read_text()
 x=x.replace('v136a','v219a').replace('serial136','serial219').replace('core132a','core212a')
 x=sub(x,'serial-v135/typed"','serial-v135/typed219"')
 x=sub(x,'formal_wrist_measure_v1.py','formal_wrist_measure219.py')
 x=sub(x,'"source_sha256","clock"}','"source_sha256","clock","vcpu"}')
 x=sub(x,'postcompare/kernel-ack-v89a/starryos.elf','multicore-236/starryos-2.elf')
 x=sub(x,'formal_wrist_prepare_v1.py','formal_wrist_prepare219.py')
 x=sub(x,'D2-hwaccel-verification/run_live.py','D2-hwaccel-verification/run_live_mc219.py')
 files[clock]=support['vcpu'](x)
 files[H/'run_live_mc219.py']= (D/'blocks217/run_live_supp217.py').read_text()
 files[W/'formal_wrist_prepare219.py']=support['boot']((W/'formal_wrist_prepare_v1.py').read_text())
 files[W/'formal_wrist_measure219.py']=sub((W/'formal_wrist_measure_v1.py').read_text(),'dict(vcpu=1','dict(vcpu=2')
 x=sub((R/'typed_review.py').read_text(),'-v136a-','-v219a-')
 x=sub(x,"  p=W/'formal_wrist_finish.py';src=p.read_text();func='finish'", """  p=W/'formal_wrist_finish.py';src=p.read_text();func='finish'
  assert src.count("if k!='calls'")==1
  src=src.replace("if k!='calls'","if k not in ('calls','clock')")""")
 x=sub(x," if r['passed']:return prepare('wrist',None)[0](row)",""" from audit_trajectory_clock import inspect
 assert r['clock']==inspect(t/('round-%02d.jsonl'%row['group_round']))
 assert row['clock']==str((W/'serial_v219a_formal_wrist_clock_v1.py').resolve())
 assert sha(row['clock'])==row['source_sha256'][row['clock']]==row['clock_sha']==r['clock_sha']
 assert read(R/'typed219/wrist.json')['runs'][row['ordinal']-1]==row
 if r['passed']:return prepare('wrist',None)[0](row)""")
 files[install/'review219.py']=sub(x,"if k!='calls')","if k not in ('calls','clock'))")
 for p,src in files.items():compile(src,str(p),'exec')
 keys={str(k.resolve()):hashlib.sha256(v.encode()).hexdigest()for k,v in files.items()}
 rows=[]
 for t in read(D/'matrix.json')['slots']:
  if t['stage']!=stage:continue
  n=t['n'];r=control['runs'][n-1]
  assert r['ordinal']==n and r['reference_trial']==t['control'] and r['family']==stage and r['vcpu']==1
  assert r['kernel']==origin['z']['kernel'] and r['solver_seconds']==3 and r['mib']==4096
  assert len(t['refs'])==1 and t['refs'][0][1]==r['group_round']
  assert not set(keys).intersection(r['source_sha256'])
  clock0=r['clock'];refclock=prior/Path(clock0).name
  assert sha(refclock)==r['source_sha256'][clock0]==r['clock_sha']
  row=dict(r,registered=stamp,directory=r['directory'].replace('-v136a-','-v219a-'),vcpu=2,kernel=K2,clock=str(clock.resolve()),clock_sha=keys[str(clock.resolve())],source_sha256={**r['source_sha256'],**keys})
  assert row['directory']==t['control'].replace('-opt12-cycles-','-v219a-opt12-cycles-')
  row['source_sha256'][str(refclock.resolve())]=row['source_sha256'].pop(clock0)
  rows.append(row)
 assert len(rows)==30
 return files,dict(runs=rows,registered=stamp,stage=stage,origin=sha(origin['order'](stage)))
def make_engine():
 x=source.read_text().split('def main(path):')[0]
 x=x[:x.index('def validate(')]+x[x.index('def command('):]
 x=sub(x,"F=R/'typed'","F=R/'typed219'").replace('serial136','serial219').replace('v136a','v219a')
 x=sub(x,'def execute(ticket):','def execute(ticket,validate,accepted):')
 x=sub(x,"  accepted=m['tickets'](z)","  assert len(ledger['records'])==n-1==len(accepted)")
 x=sub(x,"P/'kernel-ack-v89a/starryos.elf'","W/'multicore-236/starryos-2.elf'")
 x=sub(x,"('resources','mechanisms'","('mechanisms'")
 x=sub(x,"  assert start['resources']==dict(vcpu=1","  assert start['resources']==dict(control['resources'],vcpu=2) and control['resources']['vcpu']==1\n  assert start['resources']==dict(vcpu=2")
 x=sub(x,"R/'typed_review.py'","F/'review219.py'")
 x=x[:x.index("  put(R/'accepted'")]+"  return receipt\n"
 compile(x,'engine.py','exec')
 return x
def prepare():
 stage_dir.mkdir(exist_ok=True)
 p=stage_dir/'stamp.json'
 if not p.exists():exclusive(p,dict(stamp=now()))
 files,order=transform(read(p)['stamp'])
 paths=[p,source,R/'typed_review.py',origin['order'](stage),R/'ready/wrist.json',W/'formal_wrist_finish.py',S/'audit_trajectory_clock.py',D/'grouped.py',D/'blocks217/run_live_supp217.py',D/'matrix.py',S/'current_native_trial.py',Path('scripts/democtl.sh')]
 assert not install.exists()
 for k,v in list(files.items())+[(install/'wrist.json',json.dumps(order,ensure_ascii=False,indent=2)),(install/'engine.py',make_engine())]:
  dst=stage_dir/k.name
  if not dst.exists():
   with dst.open('x')as fp:fp.write(v)
  assert dst.read_text()==v and not k.exists()
  paths.append(dst)
 old={}
 for n,r in enumerate(order['runs'],1):
  ref,tmp,seed=origin['validate'](stage,n,r['reference_trial'])
  assert all(ref[k]==r[k]for k in ref.keys()-{'kernel','directory','registered','vcpu','source_sha256','clock','clock_sha'})
  assert all(r['source_sha256'][k]==v for k,v in ref['source_sha256'].items()if k!=ref['clock'])
  assert Path(seed['image']).is_file()
  old.update({k:v for k,v in ref['source_sha256'].items() if k!=ref['clock']})
 assert all(sha(k)==v for k,v in old.items())
 engine=runpy.run_path(str(stage_dir/'engine.py'))
 runpy.run_path(str(stage_dir/'review219.py'))['prepare']('wrist',None)
 for row in order['runs']:
  cmd=engine['command'](row,seed)
  assert cmd[2]==str(clock.resolve()) and cmd[4:6]==['--measure=motion','--motion-label='+row['load']+'-'+row['design']]
 register(stage,30,paths)

def run(t,ticket):
 n=t['n'];slot=t['control']
 assert t['stage']==stage and ticket['slot']==t['id'] and read(D/'pending'/(ticket['id']+'.json'))==ticket and ticket['owner']==os.getpid()
 files,reg=transform(read(stage_dir/'stamp.json')['stamp'])
 assert reg==read(stage_dir/'wrist.json')
 assert sha(ELF)==K2 and read(P/'state.json')['core212a']['phase']=='complete_reviewed'
 if n==1:
  assert not install.exists() and not read(P/'state.json')['current_trial']
  assert all(not k.exists() for k in files)
  install.mkdir()
  for path,text in files.items():
   assert (stage_dir/path.name).read_text()==text
   with path.open('x')as f:f.write(text)
  exclusive(install/'wrist.json',reg)
 assert read(install/'wrist.json')==reg
 assert all(sha(k)==sha(stage_dir/k.name)for k in files)
 accepted={}
 for j in range(1,n):
  prev=read(D/'accepted'/('wrist-%03d.json'%j))
  assert prev['seal']==ticket['seal'] and prev['directory']==reg['runs'][j-1]['directory']
  accepted[reg['runs'][j-1]['reference_trial']]=prev
 def validate(st,i,sl):
  assert st==stage and i==n and sl==slot
  old,_,seed=origin['validate'](st,i,sl)
  r=reg['runs'][i-1]
  assert all(old[k]==r[k]for k in old.keys()-{'kernel','directory','registered','vcpu','source_sha256','clock','clock_sha'})
  assert all(r['source_sha256'][k]==v for k,v in old['source_sha256'].items() if k!=old['clock'])
  assert r['vcpu']==2 and r['kernel']==K2 and r['clock_sha']==sha(clock)
  return r,dict(path=str(clock),tmp=str(stage_dir/clock.name)),seed
 sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(H.resolve())]
 eng=runpy.run_path(str(stage_dir/'engine.py'))
 job=eng['execute'](dict(id=ticket['id'],stage=stage,n=n,slot=slot),validate,accepted)
 root=B/job['directory']
 proof=root/job['proof']
 assert job['directory']==reg['runs'][n-1]['directory']and job['digest']==sha(proof) and job['kernel']==K2
 q=read(root/'qemu-identity.json');start=read(root/'formal-start.json');live=read(root/'exp_a/measured-vcpus.json')
 assert start['guest_pid']==q['pid']==live['pid'] and read(root/'exp_a/boot-evidence.json')['guest_cpu']==2
 assert all(q[k]==live[k]for k in ('vcpu_handles','boot_id','seed_drive','launch_flags','kvm_vm_open','kvm_device_open'))
 measure=read(root/'measurement.json')
 assert job['released'] and job['verified'] and measure['passed']==job['results'][0][2]
 assert read(root/'wrist-raw.json')['debug_id']==read(proof)['execution']
 evidence=[install/'wrist.json',proof,root/'measurement.json',root/'result.json',root/'formal-start.json',root/'qemu-identity.json',root/'kernel-transition.json',root/'exp_a/scene-release.json',root/'exp_a/measured-vcpus.json',root/('round-%02d.jsonl'%n),root/'wrist-raw.json',root/'wrist-events.json',root/'wrist-before.json',root/'wrist-after.json',root/'host-command-receipts.jsonl',Q/'jobs'/(root.name+'.json'),Q/'runs'/(root.name+'.json')]
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(k):sha(k)for k in evidence},results=job['results'])
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--prepare']
 prepare()
