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
stage='pilot-drop'
F=D/'pilot214'
manifest=F/'pilot-drop.json'
old=R/'pilot152.py'
hw=B/'D2-hwaccel-verification'
verifier=S/'verify_matched_pilot_boot.py'
original=R/'pilot152/pilot-drop.json'
def sub(x,y,z):
 assert x.count(y)==1,(y[:70],x.count(y))
 return x.replace(y,z)
def make():
 files={}
 def create(p,x):
  assert p not in files
  if p.suffix=='.py':compile(x,str(p),'exec')
  if p.suffix=='.sh':subprocess.run(['bash','-n'],input=x.encode(),check=True)
  files[p]=x
 x=verifier.read_text()
 left,tail=x.split("    root = pc / 'serial-v135'")
 _,right=tail.split("    assert row['ordinal']")
 x=left+f"""    root = Path('{D}')
    state = read(pc/'state.json')
    live = state['pilot214']
    assert state['current_trial']==live['running']==tag
    assert live['stage']=='pilot-drop' and live['phase']=='running'
    dispatch=live['dispatch']
    assert Path(dispatch).name==dispatch
    ticket=read(root/'pending'/(dispatch+'.json'))
    assert ticket['id']==dispatch and ticket['owner']==live['owner']
    n=len(live['records'])+1
    assert 1<=n<=10 and ticket['slot']=='pilot-drop-%03d'%n
    ready=root/'ready/pilot-drop.json'
    spec=read(ready)
    assert spec['stage']=='pilot-drop' and spec['through']==10
    assert ticket['runner_sha']==spec['sha']==digest(root/spec['runner'])
    assert spec['matrix']==read(root.parent/'已锁版.json')['matrix']
    assert all(digest(REPO/key)==value for key,value in spec['files'].items())
    manifest=root/'pilot214/pilot-drop.json'
    assert digest(manifest)==live['order_sha']==spec['files'][str(manifest)]
    row=read(manifest)['runs'][n-1]
    slot,=[t for t in read(root/'matrix.json')['slots'] if t['id']==ticket['slot']]
    assert row['directory']==tag and row['reference_trial']==slot['control']
    assert (Path('/tmp')/('eos-'+tag[3:])/'smp').read_text().strip()=='2'
    assert row['ordinal']"""+right
 x=x.replace("r['directory'] == ticket['slot']","r['directory'] == slot['control']").replace("(ticket['slot'] + '.json')","(slot['control'] + '.json')")
 x=x.replace('v152a-', 'v214a-').replace("'source_sha256'}","'source_sha256','vcpu','resources'}")
 x=sub(x,"state['core132a']['kernel']","state['chain238a']['kernel']")
 x=sub(x,"spec['actual_image']","read(W/'ce-validation'/row['revision']/'joint/seal.json')['top_sha256']")
 x=sub(x,'dict(vcpu=1,',"dict(vcpu=2,")
 x=sub(x,"    return row, live['owner']","    assert row['vcpu']==2 and base['vcpu']==1 and row['resources']==dict(base['resources'],vcpu=2)\n    return row, live['owner']")
 create(S/'verify_pilot214.py',x)
 x=sub(Path('scripts/democtl.sh').read_text(),'verify_matched_pilot_boot.py','verify_pilot214.py')
 create(Path('scripts/democtl-pilot214.sh'),x)
 live=sub((hw/'run_live.py').read_text(),'scripts/democtl.sh','scripts/democtl-pilot214.sh')
 live=sub(live,'            (out / "boot-evidence.json").write_text','''            from current_native_trial import qemu_runtime_identity
            hw=qemu_runtime_identity(pid)
            assert hw["pid"]==pid and hw["kvm_device_open"] and hw["kvm_vm_open"] and hw["vcpu_handles"]==["0","1"]
            assert hw["launch_flags"]=={"-machine":"q35","-accel":"kvm","-cpu":"host","-smp":"2","-m":"4G"}
            assert hw['seed_drive']['snapshot']=='on' and hw['seed_drive']['format']=='qcow2'
            with (out/'measured-vcpus.json').open('x') as f:json.dump(hw,f)
            (out / "boot-evidence.json").write_text''')

 create(hw/'run_live_pilot214.py',sub(live,'guest_cpu=1','guest_cpu=len(hw["vcpu_handles"])'))
 x=sub((S/'native_design_prompt_idle.py').read_text(),'["vcpu_handles"]==["0"]','["vcpu_handles"]==["0","1"]')
 create(S/'pilot214_prompt.py',x)
 x=sub((S/'formal_design_s3_idle.py').read_text(),'["vcpu_handles"] == ["0"]','["vcpu_handles"] == ["0","1"]').replace('from native_design_prompt_idle import','from pilot214_prompt import')
 create(S/'pilot214_snapshot.py',x)
 x=(W/'pilot_drop_v1_native.py').read_text().replace('from native_design_prompt_idle import','from pilot214_prompt import').replace('from formal_design_s3_idle import','from pilot214_snapshot import')
 create(W/'pilot214_native.py',x)
 x=sub((W/'pilot_drop_v1_entry.py').read_text(),'dict(vcpu=1','dict(vcpu=2')
 create(W/'pilot214_entry.py',sub(x,'from pilot_drop_v1_native import','from pilot214_native import'))
 x=sub((W/'pilot_drop_v1_prepare.py').read_text(),'boot["guest_cpu"]==1','boot["guest_cpu"]==2')
 create(W/'pilot214_prepare.py',sub(x,'dict(vcpu=1','dict(vcpu=boot["guest_cpu"]'))
 x=Path(read(original)['runs'][0]['clock']).read_text()
 x=sub(x,'v152a-','v214a-')
 x=sub(x,"w/'postcompare/serial-v135/pilot152/pilot-drop.json'",'Path('+repr(str(manifest))+')')
 x=x.replace("owner['pilot152']","owner['pilot214']").replace("owner['core132a']","owner['chain238a']")
 x=sub(x,"'source_sha256','clock'}","'source_sha256','clock','resources','vcpu'}")
 x=sub(x,'postcompare/kernel-ack-v89a/starryos.elf','multicore-236/starryos-2.elf')
 x=sub(x,'        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert item.read_text().strip()=="1" and spec["vcpu"]==2
            with (guest/name).open("x") as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
 x=sub(x,'run_live.py','run_live_pilot214.py').replace('pilot_drop_v1_prepare','pilot214_prepare').replace('pilot_drop_v1_entry','pilot214_entry')
 create(W/'serial_v214a_clock.py',x)
 return files

def build():
 src=runpy.run_path(str(old))
 files=make()
 checks={str(p.resolve()):hashlib.sha256(x.encode()).hexdigest()for p,x in files.items()}
 clock=(W/'serial_v214a_clock.py').resolve()
 oldreg=read(original);rows=[]
 for t in read(D/'matrix.json')['slots']:
  if t['stage']!=stage:continue
  n=t['n'];q,oldclock,seed=src['validate'](stage,n,t['control'])
  assert q==oldreg['runs'][n-1] and q['group_round']==n and t['refs']==[[36,n,t['control']]]
  assert all(sha(k)==v for k,v in q['source_sha256'].items())
  assert Path(seed['image']).is_file() and (Path('/tmp')/('eos-'+seed['donor_trial'][3:])/'smp').read_text().strip()=='1'
  r=dict(q,directory=q['directory'].replace('-v152a-','-v214a-'),kernel=K2,resources=RES,vcpu=2,clock=str(clock),clock_sha=checks[str(clock)],source_sha256={**q['source_sha256'],**checks})
  assert r['directory']=='D2-formal-pilotdrop-v1-v214a-opt12-cycles-r'+str(n)
  assert len(r['source_sha256'])==len(q['source_sha256'])+len(checks)
  rows.append(r)
 assert len(rows)==10
 return dict(stage=stage,prior=sha(original),runs=rows),files
def prepare():
 reg,files=build()
 F.mkdir(exist_ok=True)
 ready=[old,original,R/'ready/pilot-drop.json',S/'current_native_trial.py',S/'bind_fixed_v92.py',Path('scripts/democtl.sh'),hw/'run_live.py',manifest]
 for p,x in files.items():
  q=F/p.name
  if not q.exists():
   with q.open('x')as out:out.write(x)
  assert q.read_text()==x and (not p.exists()or p.read_text()==x)
  ready.append(q)
 if not manifest.exists():exclusive(manifest,dict(reg,registered=now()))
 assert read(manifest)==dict(reg,registered=read(manifest)['registered'])
 register(stage,10,ready)
def run(t,ticket):
 assert t['stage']==stage and t['id']==ticket['slot'] and ticket['owner']==os.getpid()
 assert read(D/'pending'/(ticket['id']+'.json'))==ticket
 src=runpy.run_path(str(old));put=src['put']
 n=t['n'];slot=t['control'];namekey='pilot214'
 with contextlib.ExitStack()as scope:
  u,st=src['base']['locked'](scope)
  reg,files=build()
  assert read(manifest)==dict(reg,registered=read(manifest)['registered'])
  oldrow,_,seed=src['validate'](stage,n,slot)
  r=reg['runs'][n-1]
  ledger=st.setdefault(namekey,dict(phase='ready',records=[]))
  assert ledger['phase']in('ready','reviewed') and len(ledger['records'])==n-1
  for j,rec in enumerate(ledger['records'],1):
   prev=read(D/'accepted'/('pilot-drop-%03d.json'%j))
   assert prev['seal']==ticket['seal'] and prev['directory']==rec['directory'] and sha(rec['review'])==rec['digest']==prev['evidence'][rec['review']]
  name=r['directory'];path=B/name;guest=Path('/tmp')/('eos-'+name[3:])
  job=Q/'jobs'/(name+'.json');rcp=Q/'runs'/(name+'.json')
  assert not any(p.exists()for p in (path,guest,job,rcp,F/(name+'.log')))
  assert u['priority'].inherited_slot()==os.getpid() and not list(u['fm'].qemu_pids()) and not (Q/'priority.active').exists()
  assert sha(ELF)==r['kernel']==K2==st['chain238a']['kernel']
  for p,x in files.items():
   assert (F/p.name).read_text()==x
   if not p.exists():
    with p.open('x')as out:out.write(x)
   assert p.read_text()==x
  assert all(sha(k)==v for k,v in r['source_sha256'].items()) and sha(seed['image'])==r['seed_image']
  import socket,ssl
  with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
   with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
  with socket.socket()as sock:sock.bind(('127.0.0.1',r['relay']))
  put(job,r)
  receipt=dict(directory=name,group=r['group'],formal=True,group_round=n,design=r['design'],index=r['index'],started=now(),load=r['load'],pid=os.getpid(),phase='running')
  ledger.update(phase='running',owner=os.getpid(),running=name,order_sha=sha(manifest),stage=stage,dispatch=ticket['id'])
  st.update(status='pilot214_running',current_trial=name,updated=now());u['atomic'](P/'state.json',st)
  with (F/(name+'.log')).open('x')as log:
   child=subprocess.Popen(src['command'](r,seed),stdout=log,stderr=subprocess.STDOUT)
   receipt.update(runner_pid=child.pid);exclusive(F/(name+'.start.json'),receipt);rc=child.wait()
  release=path/'exp_a/scene-release.json'
  rel=read(release)if release.exists()else {}
  pid=read(path/'private-runtime.json').get('pid')if(path/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
  receipt.update(ended=now(),returncode=rc,passed=rc==0,phase='needs_audit')
  put(rcp,receipt)
  ledger.update(phase='audit_pending'if clean else'reconcile',last=name,running=None if clean else name)
  st.update(status='pilot214_'+ledger['phase'],current_trial=None if clean else name,updated=now());u['atomic'](P/'state.json',st)
  assert clean and rc==0 and st==read(P/'state.json') and not(path/'result.json').exists()
  start=read(path/'formal-start.json');control=read(B/slot/'formal-start.json')
  assert all(start[k]==control[k]for k in ('mechanisms','load','gate','delay_ms','ablation','scene_key','seed','layout'))
  assert start['formal'] and start['kernel']==K2==read(path/'kernel-transition.json')['observed']==sha(guest/'starryos.elf')
  assert start['resources']==RES==dict(control['resources'],vcpu=2) and control['resources']==oldrow['resources']
  stored=read(path/'seed-storage.json')
  assert stored['top_sha256']==r['seed_image']==sha(guest/'seed.img')and stored['original_solver_sha256']==r['solver_digest']
  assert read(path/'kernel-transition.json')['image_unchanged']
  boot=read(path/'exp_a/boot-evidence.json');live=read(path/'exp_a/measured-vcpus.json');end=read(path/'qemu-identity.json')
  assert boot['guest_cpu']==2 and live['pid']==start['guest_pid']==boot['guest_pid']
  assert all(live[k]==end[k]for k in ('pid','vcpu_handles','launch_flags','boot_id','seed_drive','kvm_device_open','kvm_vm_open'))
  assert end['vcpu_handles']==['0','1'] and end['launch_flags']['-smp']=='2'
  sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(hw.resolve())]
  import bind_fixed_v92,run_matched_pilot_drop_v1 as pilot
  ack=bind_fixed_v92.boot(path);assert ack['verified']
  measured=read(path/'measurement.json')
  assert measured['passed'] and measured['injected']
  detail=pilot.verify(r,path.resolve())
  assert not detail['duplicate_violations'] and len(set(detail['executions']))==4
  assert detail['model_calls']>0 and detail['max_lift_m']>=.08 and detail['final_xy_mm']<=5
  assert not set(detail['executions']).intersection(x for v in ledger['records']for x in v['executions'])
  summary=dict(measured,**detail);put(path/'result.json',summary)
  assert st==read(P/'state.json') and read(job)==r and sha(W/'formal-matrix.json')==src['z']['matrix']
  ix,j,_=t['refs'][0];assert j==n
  ex=summary['grasp'];assert ex and ex not in {k['execution']for k in ledger['records']}
  assert summary['passed'] is True
  proof=path/'v214a-reviewed.json'
  audit=dict(verified=True,slot=slot,stage=stage,case=ix,round=j,passed=True,execution=ex,directory=name,boot=ack,actual_image=stored['top_sha256'],kernel=K2,solver=r['solver_digest'],job_sha=sha(job),terminal_sha=sha(rcp),files={x.name:sha(x)for x in path.iterdir()if x.is_file()and x.suffix in ('.json','.jsonl')})
  put(proof,audit)
  ledger['records'].append(dict(stage=stage,slot=slot,n=n,passed=True,directory=name,execution=ex,executions=detail['executions'],review=str(proof),digest=sha(proof)))
  ledger.update(phase='reviewed');st.update(status='pilot214_reviewed',updated=now());u['atomic'](P/'state.json',st)
  evidence=[manifest,proof,job,rcp,release,path/'formal-start.json',path/'qemu-identity.json',path/'exp_a/measured-vcpus.json',path/'measurement.json',path/'result.json',path/'box-01/transport/round-01/s3-trajectory.jsonl']
  return dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=name,dispatch=ticket['id'],evidence={str(k):sha(k) for k in evidence},results=[[ix,j,True]])
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'] and __debug__
 prepare()
