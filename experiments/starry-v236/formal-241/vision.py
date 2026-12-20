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
stage='vision';stage_dir=D/'vision220';install=R/'typed220';prior=R/'typed'
source=R/'typed.py'
origin=runpy.run_path(str(source))
templates={'fresh_c1_clock.py':('fresh_c1_prepare.py','fresh_c1_measure.py'),'stale_c1_clock.py':('stale_c1_prepare.py','stale_c1_measure.py'),'formal_none_s4_v1_clock.py':('formal_vision_prepare_none_v1.py','formal_none_s4_v1_measure.py'),'formal_none_idle_v1_clock.py':('formal_vision_prepare_none_v1.py','formal_none_idle_v1_measure.py')}
def transform(stamp):
 files={}
 control=read(origin['order'](stage))
 assert set(control['clocks'])==set(templates)
 for template,(prep,measure) in templates.items():
  entry=control['clocks'][template]
  assert sha(entry['tmp'])==entry['digest'] and Path(entry['path']).name=='serial_v136a_'+template
  x=Path(entry['tmp']).read_text().replace('v136a','v220a').replace('serial136','serial220').replace('core132a','core212a')
  x=sub(x,'serial-v135/typed"','serial-v135/typed220"')
  x=sub(x,'"source_sha256","clock"}','"source_sha256","clock","vcpu"}')
  x=sub(x,'postcompare/kernel-ack-v89a/starryos.elf','multicore-236/starryos-2.elf')
  x=sub(x,'D2-hwaccel-verification/run_live.py','D2-hwaccel-verification/run_live_mc220.py')
  x=sub(x,prep,'mc220_'+prep)
  x=sub(x,measure,'mc220_'+measure)
  files[W/('serial_v220a_'+template)]=support['vcpu'](x)
  files[W/('mc220_'+prep)]=support['boot']((W/prep).read_text())
  files[W/('mc220_'+measure)]=sub((W/measure).read_text(),'dict(vcpu=1','dict(vcpu=2')
 files[H/'run_live_mc220.py']=(D/'blocks217/run_live_supp217.py').read_text()
 for name in ['stale_c1_audit.py','fresh_c1_audit.py']:
  x=(W/name).read_text()
  files[W/('mc220_'+name)]=sub(x,'(3,1,4096,24)','(3,2,4096,24)')
 x=sub((R/'typed_review.py').read_text(),'-v136a-','-v220a-')
 x=sub(x,"  assert code.count(' and not list(qemu_pids())')==1","""  assert code.count(' and not list(qemu_pids())')==1
  assert code.count('dict(vcpu=1')==1
  code=code.replace('dict(vcpu=1','dict(vcpu=2')
  if mode in ('fresh','stale'):
   assert code.count("importlib.import_module(row['audit_module'])")==1
   code=code.replace("importlib.import_module(row['audit_module'])","importlib.import_module('mc220_'+row['audit_module'])")""")
 files[install/'review220.py']=x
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
  clock=W/refclock.name.replace('v136a','v220a')
  assert clock in files
  row=dict(r,registered=stamp,directory=r['directory'].replace('-v136a-','-v220a-'),vcpu=2,kernel=K2,clock=str(clock.resolve()),clock_sha=keys[str(clock.resolve())],source_sha256={**r['source_sha256'],**keys})
  assert row['directory']==t['control'].replace('-opt12-cycles-','-v220a-opt12-cycles-')
  row['source_sha256'][str(refclock.resolve())]=row['source_sha256'].pop(clock0)
  rows.append(row)
 assert len(rows)==80
 return files,dict(runs=rows,registered=stamp,stage=stage,origin=sha(origin['order'](stage)))
def make_engine():
 x=source.read_text().split('def main(path):')[0]
 x=x[:x.index('def validate(')]+x[x.index('def command('):]
 x=sub(x,"F=R/'typed'","F=R/'typed220'").replace('serial136','serial220').replace('v136a','v220a')
 x=sub(x,'def execute(ticket):','def execute(ticket,validate,accepted):')
 x=sub(x,"  accepted=m['tickets'](z)","  assert len(ledger['records'])==n-1==len(accepted)")
 x=sub(x,"P/'kernel-ack-v89a/starryos.elf'","W/'multicore-236/starryos-2.elf'")
 x=sub(x,"('resources','mechanisms'","('mechanisms'")
 x=sub(x,"  assert start['resources']==dict(vcpu=1","  assert start['resources']==dict(control['resources'],vcpu=2) and control['resources']['vcpu']==1\n  assert start['resources']==dict(vcpu=2")
 x=sub(x,"R/'typed_review.py'","F/'review220.py'")
 x=x[:x.index("  put(R/'accepted'")]+"  return receipt\n"
 compile(x,'engine.py','exec')
 return x
def prepare():
 stage_dir.mkdir(exist_ok=True)
 p=stage_dir/'stamp.json'
 if not p.exists():exclusive(p,dict(stamp=now()))
 files,order=transform(read(p)['stamp'])
 paths=[p,source,R/'typed_review.py',origin['order'](stage),R/'ready/vision.json',S/'run_formal_vision_stale.py',S/'run_formal_vision_fresh.py',S/'run_formal_vision_none.py',S/'audit_trajectory_clock.py',D/'grouped.py',D/'blocks217/run_live_supp217.py',D/'matrix.py',S/'current_native_trial.py',Path('scripts/democtl.sh')]
 assert not install.exists()
 for k,v in list(files.items())+[(install/'vision.json',json.dumps(order,ensure_ascii=False,indent=2)),(install/'engine.py',make_engine())]:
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
 reviewer=runpy.run_path(str(stage_dir/'review220.py'))
 for variant in ('standard','kernel','user','none'):reviewer['prepare']('vision',variant)
 for row in order['runs']:
  cmd=engine['command'](row,seed)
  variant=row['variant'];mode=variant if variant in ('user','kernel')else ''
  label=row['load']+'-C'+('-'+mode if mode else '')
  assert cmd[2]==row['clock'] and cmd[4:6]==['--measure=motion','--motion-label='+label]
  assert row['delay_ms']==(0 if variant=='standard'else 2200) and row['controls']==['kernel' if variant=='standard'else variant]
  assert Path(row['clock']).name=='serial_v220a_'+({'standard':'fresh_c1','user':'stale_c1','kernel':'stale_c1','none':'formal_none_'+row['load'].lower()+'_v1'}[variant])+'_clock.py'
 register(stage,80,paths)

def sameframe(root,row,result):
 fs=read(root/'vision-window.json');gates=read(root/'gate-window.json');m=read(root/'measurement.json')
 variant=row['variant']
 if variant=='none':
  assert m['sar'] is None and m['checks']['capture'] and m['checks']['stall']
  frame,=[f for f in fs if f['sensor']=='camera.depth' and f['sequence']==m['depth_sequence']and f['sha256']==m['depth_sha256']]
  assert frame['invocation']==result['capture']
  return
 frame,=[f for f in fs if f['sensor']=='camera.depth']
 g,=gates
 assert g['invocation']==result['execution'] and g['capture_invocation']==frame['invocation']==result['capture']
 assert g['published_sha256']==frame['sha256'] and g['published_artifact']==frame['artifact']
 assert all(g[k]==frame[k]for k in ('scene','robot','generation','sequence'))
 assert g['allowed']==(0<=g['age_upper_ns']<=1500000000)
 if variant in ('user','kernel'):
  assert not g['allowed']and g['hold_confirmed']and g['mode']==variant and result['status']=='failed'
  assert result['rejects']==int(variant=='kernel') and not result['accepts']
 else:assert g['mode']=='kernel'and result['status']==('succeeded' if g['allowed']else'failed')
def run(t,ticket):
 n=t['n'];slot=t['control']
 assert t['stage']==stage and ticket['slot']==t['id'] and read(D/'pending'/(ticket['id']+'.json'))==ticket and ticket['owner']==os.getpid()
 files,reg=transform(read(stage_dir/'stamp.json')['stamp'])
 assert reg==read(stage_dir/'vision.json')
 assert sha(ELF)==K2 and read(P/'state.json')['core212a']['phase']=='complete_reviewed'
 if n==1:
  assert not install.exists() and not read(P/'state.json')['current_trial']
  assert all(not k.exists() for k in files)
  install.mkdir()
  for path,text in files.items():
   assert (stage_dir/path.name).read_text()==text
   with path.open('x')as f:f.write(text)
  exclusive(install/'vision.json',reg)
 assert read(install/'vision.json')==reg
 assert all(sha(k)==sha(stage_dir/k.name)for k in files)
 accepted={}
 for j in range(1,n):
  prev=read(D/'accepted'/('vision-%03d.json'%j))
  assert prev['seal']==ticket['seal'] and prev['directory']==reg['runs'][j-1]['directory']
  accepted[reg['runs'][j-1]['reference_trial']]=prev
 def validate(st,i,sl):
  assert st==stage and i==n and sl==slot
  old,_,seed=origin['validate'](st,i,sl)
  r=reg['runs'][i-1]
  assert all(old[k]==r[k]for k in old.keys()-{'kernel','directory','registered','vcpu','source_sha256','clock','clock_sha'})
  assert all(r['source_sha256'][k]==v for k,v in old['source_sha256'].items() if k!=old['clock'])
  clock=Path(r['clock'])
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
 result=read(root/'result.json')
 assert result['execution']==read(proof)['execution'] and result['review']==sha(root/'original-audit.json')
 evidence=[install/'vision.json',proof,root/'measurement.json',root/'result.json',root/'formal-start.json',root/'qemu-identity.json',root/'kernel-transition.json',root/'exp_a/scene-release.json',root/'exp_a/measured-vcpus.json',root/'original-audit.json',root/'trajectory.jsonl',root/'gate-window.json',root/'vision-window.json',root/'scheduler-window.json',Q/'jobs'/(root.name+'.json'),Q/'runs'/(root.name+'.json')]
 if (root/'host-command-receipts.jsonl').exists():evidence.append(root/'host-command-receipts.jsonl')
 sameframe(root,reg['runs'][n-1],result)
 return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(k):sha(k)for k in evidence},results=job['results'])
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--prepare']
 prepare()
