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

live=P/'loaded-v74a/run_live_mc239a.py'
preview=C/'stops-239/preview-run_live_mc239a.py'
H=B/'D2-hwaccel-verification'
def sub(x,old,new):
 assert x.count(old)==1,(old[:50],x.count(old))
 return x.replace(old,new)
def vcpu(x):
 return sub(x,'        (guest/name).symlink_to(item.resolve(strict=True))','''        if name=="smp":
            assert item.read_text().strip()=="1"
            with (guest/name).open("x") as f:f.write("2"+chr(10))
        else:
            (guest/name).symlink_to(item.resolve(strict=True))''')
def boot(x):
 return sub(sub(x,'boot["guest_cpu"]==1','boot["guest_cpu"]==2'),'dict(vcpu=1','dict(vcpu=boot["guest_cpu"]')
def names(stage):
 if stage=='ambiguity':return 'v154a','v216a','blocks154','blocks216',R/'blocks154',R/'blocks154.py',10
 assert stage=='abilities-s4'
 return 'v136e','v217a','blocks136','blocks217',R/'blocks',R/'blocks153.py',5
def supplement(f,files,prior,stamp):
 job=read(prior/'supplement.json');control=read(Q/'jobs'/(job['reference_trial']+'.json'))
 assert job['vcpu']==control['vcpu']==1 and job['solver_seconds']==3 and job['mib']==4096
 assert job['calls']==30 and len(job['counted'])==3 and job['seed_image']==control['seed_image']
 assert all(sha((W if k in ('run_camera_clock.py','prepare_formal_live.py')else S)/k)==h for k,h in job['source_sha256'].items())
 assert job['reference_sources']==control['source_sha256']
 assert all(job[k]==control[k] for k in control.keys()-{'kernel','directory','registered','source_sha256'})
 assert job['kernel']==M['load']()['kernel']
 assert job['clock_sha']==sha(prior/'serial_v136e_supplement.py')
 a=(prior/'serial_v136e_supplement.py').read_text().replace('v136e','v217a').replace('blocks136','blocks217')
 a=sub(a,"w/'postcompare/serial-v135/blocks/supplement.json'",'Path('+repr(str(f/'supplement.json'))+')')
 a=sub(a,"'registered','source_sha256'}","'registered','source_sha256','vcpu'}")
 a=sub(a,"            assert spec['reference_sources']", """            assert spec['vcpu']==2 and original['vcpu']==1
            assert sha(Path(__file__))==spec['clock_sha']
            assert all(sha(repo/k)==v for k,v in spec['dual_sources'].items())
            assert spec['reference_sources']""")
 a=sub(a,'postcompare/kernel-ack-v89a/starryos.elf','multicore-236/starryos-2.elf')
 a=sub(a,"state['core132a']['kernel']","state['core212a']['kernel']")
 a=vcpu(a).replace("bench/'D2-hwaccel-verification/run_live.py'","bench/'D2-hwaccel-verification/run_live_supp217.py'")
 a=a.replace("run('prepare_formal_live.py'","run('prepare_supp217.py'").replace('scripts/bench/native_measurement.py','scripts/bench/measurement_supp217.py')
 assert 'run_live_supp217.py'in a and 'measurement_supp217.py'in a
 src={W/'serial_v217a_supplement.py':a,W/'prepare_supp217.py':boot((W/'prepare_formal_live.py').read_text())}
 x=(S/'native_measurement.py').read_text()
 src[S/'measurement_supp217.py']=sub(sub(x,'dict(vcpu=1','dict(vcpu=2'),'from native_arm_measurement import arm','from arm_supp217 import arm')
 src[S/'arm_supp217.py']=sub((S/'native_arm_measurement.py').read_text(),'from native_s4_matched_abilities import qualify','from abilities_supp217 import qualify')
 src[S/'abilities_supp217.py']=sub((S/'native_s4_matched_abilities.py').read_text(),'["vcpu_handles"]==["0"]','["vcpu_handles"]==["0","1"]')
 src[S/'replay_supp217.py']=sub((S/'run_s4_matched_supplement.py').read_text(),'dict(vcpu=1','dict(vcpu=2').replace('from native_s4_matched_abilities import TASKS,evidence','from abilities_supp217 import TASKS,evidence')
 x=(H/'run_live.py').read_text()
 x=sub(x,'            (out / "boot-evidence.json").write_text','''            from current_native_trial import qemu_runtime_identity
            hw=qemu_runtime_identity(pid)
            assert hw["pid"]==pid and hw["kvm_device_open"] and hw["kvm_vm_open"] and hw["vcpu_handles"]==["0","1"]
            assert hw["launch_flags"]=={"-machine":"q35","-accel":"kvm","-cpu":"host","-smp":"2","-m":"4G"}
            assert hw['seed_drive']['snapshot']=='on' and hw['seed_drive']['format']=='qcow2'
            with (out/'measured-vcpus.json').open('x') as f:json.dump(hw,f)
            (out / "boot-evidence.json").write_text''')

 src[H/'run_live_supp217.py']=sub(x,'guest_cpu=1','guest_cpu=len(hw["vcpu_handles"])')
 files.update(src)
 digests={str(k):hashlib.sha256(v.encode()).hexdigest() for k,v in src.items()}
 return dict(job,registered=stamp,vcpu=2,kernel=K2,directory=job['directory'].replace('v136e','v217a'),dual_sources=digests,clock_sha=digests[str(W/'serial_v217a_supplement.py')])
def generate(stage,stamp):
 old,new,oldkey,key,prior,origin,count=names(stage)
 f=D/key
 spec=read(R/'ready'/(stage+'.json'))
 assert spec['stage']==stage and spec['through']==count and spec['runner']==str(origin)
 assert all(sha(p)==h for p,h in spec['files'].items())
 files={};extra={};f4=stage=='ambiguity'
 for k,source in read(prior/'manifest.json').items():
  p=Path(k.replace(old,new));q=Path(source['path'])
  assert sha(q)==source['digest'] and q.name==Path(k).name
  if p.suffix=='.json':
   book=read(q)
   if 'registered'in book:book['registered']=stamp
   if 'block-order'in p.name:
    if not f4:book['runs']=[r for r in book['runs']if r['formal']]
    assert len(book['runs'])==(3 if f4 else 4)
    for row in book['runs']:
     assert row['formal']!=f4 and row['group']=='Opt1+Opt2'
     assert row['reference_trial']=='D2-formal-s4-fixed-v132a-opt12-cycles-r1'
     row['reference_trial']=row['reference_trial'].replace('v132a','v212a')
   else:
    if not f4:book['runs']=[]
    else:
     assert len(book['runs'])==10
     for required in book['required_qualifications']:assert read(B/required/'result.json')['passed']
   for row in book['runs']:
    row.update(registered=stamp)
    for field in ['directory','parent']:
     assert old in row[field]
     row[field]=row[field].replace(old,new)
   x=json.dumps(book,ensure_ascii=False,indent=2)
  else:
   x=q.read_text().replace(old,new).replace(oldkey,key).replace('postcompare-fixed-v132a-formal','postcompare-fixed-v212a-formal')
   if p.name.endswith('_clock.py'):
    x=vcpu(x.replace('bind_core_v132a','bind_fixed_v212a').replace('core132a','core212a'))
    x=sub(x,'run_live_v74.py','run_live_mc239a.py')
   if p.name.endswith('_prepare.py'):x=boot(x)
   if p.name.endswith('_block.py'):
    x=sub(x,'["vcpu_handles"] == ["0"]','["vcpu_handles"] == ["0","1"]')
  files[p]=x
 if not f4:extra['supplement.json']=json.dumps(supplement(f,files,prior,stamp),ensure_ascii=False,indent=2)
 # Limit the new controller to the original selection, physical audit and launch routines.
 code=origin.read_text().split('def execute(ticket):')[0]
 code=sub(code,"F=R/'"+prior.name+"'","F=Path("+repr(str(f))+")")
 code=code.replace(old,new).replace(oldkey,key).replace('dict(vcpu=1','dict(vcpu=2').replace("z['kernel']",repr(K2))
 code=code.replace('import run_s4_matched_supplement as supp','import replay_supp217 as supp')
 code=sub(code," put(F/(name+'.end.json'),end)"," with (F/(name+'.end.json')).open('x')as fp:__import__('json').dump(end,fp)")
 extra['engine.py']=code
 for p,x in files.items():
  if p.suffix=='.py':compile(x,str(p),'exec')
 compile(code,str(f/'engine.py'),'exec')
 extra['manifest.json']=json.dumps({str(p):dict(path=str(f/p.name),digest=hashlib.sha256(x.encode()).hexdigest())for p,x in files.items()},indent=2)
 return f,files,extra

def prepare(stage):
 old,new,oldkey,key,prior,origin,count=names(stage)
 dest=D/key;dest.mkdir(exist_ok=True)
 marker=dest/'created.json'
 if not marker.exists():exclusive(marker,dict(created=now()))
 f,files,extra=generate(stage,read(marker)['created'])
 proof=[marker,preview,origin,R/'ready'/(stage+'.json'),prior/'manifest.json',D/'matrix.py',D/'fixed_sources.py',S/'current_native_trial.py',P/'loaded-v74a/democtl-v74.sh',S/'bind_fixed_v92.py']
 if stage=='ambiguity':proof+=[S/'native_f4_ambiguous.py',S/'native_f4_invalid.py']
 else:proof+=[prior/'supplement.json',H/'run_live.py',Path('scripts/democtl.sh')]
 for p,x in [(f/p.name,x)for p,x in files.items()]+[(f/k,x)for k,x in extra.items()]:
  if not p.exists():
   with p.open('x')as out:out.write(x)
  assert p.read_text()==x
  proof.append(p)
 m=runpy.run_path(str(f/'engine.py'))
 assert len(m['install']())==len(files)
 for path,z in m['install']().items():
  assert sha(z['path'])==z['digest'] and Path(path)in files
  assert not Path(path).exists() or sha(path)==z['digest']
 slots=[t for t in matrix()['slots']if t['stage']==stage]
 parents=[]
 for t in slots:
  n=t['n'];slot,b,e=m['select'](stage,n)
  assert slot==t['control'] and e['directory']==slot.replace('-opt12-','-'+new+'-opt12-')
  assert all(list(a)==list(y)for a,y in zip(t['refs'],m['z']['roots'][slot]['refs']))
  name,cmd=m['command'](b)
  assert name==(b['parent'] if b else e['directory'])and new in name
  assert Path(cmd[2])in files and '--gate'in cmd and '--feedback'in cmd and '--combined'in cmd and '--cycles'in cmd
  if not parents or name!=parents[-1]:parents.append(name)
  if b:
   assert b['reference_trial']=='D2-formal-s4-fixed-v212a-opt12-cycles-r1'
   assert (b['formal'] and b['calls']==30==len(t['refs']))or (not b['formal']and stage=='ambiguity'and len(t['refs'])==1)
  else:assert stage=='abilities-s4'and n==5 and len(t['refs'])==90 and e['kernel']==K2
 assert len(set(parents))==len(parents)==(3 if stage=='ambiguity'else 5)
 register(stage,count,proof)
def run(t,ticket):
 stage=t['stage'];n=t['n'];f4=stage=='ambiguity'
 old,new,oldkey,key,prior,origin,count=names(stage)
 f=D/key
 assert ticket['slot']==t['id'] and read(D/'pending'/(ticket['id']+'.json'))==ticket and ticket['owner']==os.getpid()
 assert sha(live)==sha(preview)
 assert sha(ELF)==K2
 assert all(sha(k)==v for k,v in read(R/'ready'/(stage+'.json'))['files'].items())
 m=runpy.run_path(str(f/'engine.py'));slot,b,e=m['select'](stage,n)
 assert slot==t['control']and e['directory']==slot.replace('-opt12-','-'+new+'-opt12-')
 name,cmd=m['command'](b);root=B/name;child=B/e['directory']
 sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(H.resolve())]
 with contextlib.ExitStack()as g:
  u,state=m['base']['locked'](g)
  assert u['priority'].inherited_slot()==os.getpid() and not list(u['fm'].qemu_pids())
  fixed=state['core212a']
  assert fixed['phase']=='complete_reviewed' and fixed['kernel']==K2 and len(fixed['records'])==12
  assert all(sha(k)==v for k,v in fixed['sealed'].items())
  assert read(D/'accepted/fixed-s4-001.json')['seal']==ticket['seal']
  ledger=state.setdefault(key,dict(records=[],phase='ready',parents={}))
  assert len(ledger['records'])==n-1 and ledger['phase'] in ('ready','reviewed')
  for j,rec in enumerate(ledger['records'],1):
   prev=read(D/'accepted'/('%s-%03d.json'%(stage,j)))
   assert prev['seal']==ticket['seal'] and prev['directory']==rec['directory'] and prev['results']==rec['results']
  m['activate'](not ledger['parents'])
  if name not in ledger['parents']:
   if f4:
    import socket,ssl
    with socket.create_connection(('api.deepseek.com',443),timeout=12)as sock:
     with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as c:assert c.version()
   m['runparent'](u,state,ledger,ticket,b,e)
  else:assert f4 and n>1 and m['entries'][n-2]['parent']==name
  p=root/('parent-'+new+'.json');assert sha(p)==ledger['parents'][name]
  parent=read(p);data=parent['data'];refs=m['z']['roots'][slot]['refs']
  assert parent['verdict']['released']and not state['current_trial'] and read(P/'state.json')==state
  assert parent['kernel']==K2 and parent['boot']['verified']and parent['parent']==root.name
  assert parent['release']==sha(root/'exp_a/scene-release.json') and read(root/'priority-verdict.json')==parent['verdict']
  observed=read(root/'exp_a/measured-vcpus.json');hardware=read(root/'qemu-identity.json')
  assert observed['pid']==read(root/'formal-start.json')['guest_pid'] and observed['vcpu_handles']==['0','1']
  assert all(observed[k]==hardware[k]for k in ('pid','boot_id','vcpu_handles','launch_flags','seed_drive','kvm_vm_open','kvm_device_open'))
  files=[p,root/'priority-verdict.json',root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/scene-release.json',root/'exp_a/measured-vcpus.json',root/'exp_a/boot-evidence.json',root/'kernel-transition.json',root/'seed-storage.json']
  if b:
   files.extend([W/('serial-'+new+'-block-order.json'),Path(data['source']),B/b['directory']/'registered.json'])
   assert read(files[-1])==b and sha(files[-2])==data['digest']
  else:
   files.extend([root/'measurement.json',root/'trajectory.jsonl',f/'supplement.json',Q/'jobs'/(name+'.json')])
   assert read(files[-1])==e and e['kernel']==K2 and e['vcpu']==2
  if f4:
   row=m['f4check'](e);siblings=[v for v in m['entries'] if v['parent']==name]
   assert row['generation']==data['generation']+siblings.index(e)+1 and row['scene']==data['scene']
   files.extend([W/('serial-'+new+'-f4-order.json'),child/'f4-formal-terminal.json',root/'f4-ledger.json',child/'registration.json'])
   for cond in e['order']:
    for leaf in ['result.json','submission.json','trajectory.jsonl','executions-before.json','executions-after.json']:
     if (child/cond/leaf).exists():files.append(child/cond/leaf)
   rows=[row]
  else:rows=data['rows']
  assert len(rows)==len(refs)==len(t['refs'])
  results=[]
  for (i,j,_),row in zip(refs,rows):
   assert row['ordinal']==j and row.get('index',i)==i
   results.append([i,j,row['passed']])
  ids=[r['invocation']for r in rows if 'invocation'in r]
  assert len(ids)==len(set(ids))and not set(ids).intersection(x for rr in ledger['records']for x in rr['invocations'])
  assert sha(W/'formal-matrix.json')==m['z']['matrix']
  proof=child/(new+'-reviewed.json')
  m['put'](proof,dict(directory=child.name,slot=slot,parent=name,parent_proof=sha(p),rows=rows,kernel=K2,actual_image=parent['image'],passed=all(r[2]for r in results)))
  files.append(proof)
  result=dict(formal=True,released=True,verified=True,seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=child.name,dispatch=ticket['id'],evidence={str(k):sha(k)for k in files},results=results)
  if b:result['parent']=name
  reviewed(read(D/'matrix.json'),t,result,ticket['seal'])
  ledger['records'].append(dict(stage=stage,n=n,slot=slot,directory=child.name,invocations=ids,digest=sha(proof),results=results))
  ledger['phase']='reviewed'if all(r[2]for r in results)else'failed_retained'
  state.update(status=key+'_'+ledger['phase'],updated=now());u['atomic'](P/'state.json',state)
  return result
if __name__=='__main__':
 assert sys.argv[1:]==['--prepare'] and __debug__
 for stage in ['ambiguity','abilities-s4']:prepare(stage)
