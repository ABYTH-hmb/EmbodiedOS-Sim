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

import re
support=runpy.run_path(str(D/'grouped.py'))
sub=support['sub'];H=support['H']
stage='abilities-idle';F=D/'ability221';src=R/'s1'
old=R/'s1.py'
def route(name):
 return re.sub(r'-a\d+$','',name).replace('-opt12-cycles-','-v221d-opt12-cycles-')
def generate():
 files={}
 reg=read(R/'ready/abilities-idle.json')
 assert reg['runner']==str(old)and reg['through']==36 and reg['stage']==stage
 assert all(sha(k)==v for k,v in reg['files'].items())
 for tgt,meta in read(src/'manifest.json').items():
  source=Path(meta['path']);assert sha(source)==meta['digest']
  p=Path(tgt.replace('v136d','v221d'))
  x=source.read_text().replace('v136d','v221d')
  if p.name.endswith('s1_clock.py'):
   x=x.replace('ability136','ability221').replace('core132a','core212a')
   x=x.replace('postcompare/kernel-ack-v89a/starryos.elf','multicore-236/starryos-2.elf')
   x=sub(x,'source=w/"postcompare/kernel-ack-v89a"/name','source=w/"multicore-236/starryos-2.elf"')
   x=support['vcpu'](x)
   begin=x.index('        (guest/name).symlink_to(source.resolve(strict=True))')
   x=x[:begin]+"""        if name=="smp":
            assert source.read_text().strip()=="1"
            with (guest/name).open("x")as stream:stream.write("2"+chr(10))
        else:
    """+x[begin:]
   x=sub(x,'D2-hwaccel-verification/run_live.py','D2-hwaccel-verification/run_live_mc221.py')
   x=x.replace("run('prepare_formal_live.py'","run('mc221_prepare.py'")
   assert x.count("run('mc221_prepare.py'")==2 and x.count('if name=="smp":')==2
   assert 'kernel-ack-v89a'not in x
  elif p.suffix=='.py':
   x,n=re.subn(r'\["vcpu_handles"\]\s*==\s*\["0"\]','["vcpu_handles"]==["0","1"]',x)
   assert n==1 and 'formal-matrix.json'not in x
  files[p]=x
 x=support['boot']((W/'prepare_formal_live.py').read_text())
 x=sub(x,'with (out/"formal-start.json").open("x") as f:',"""work=Path(__file__).resolve().parent
worker=out.name.startswith('D2-formal-s1-workers-v221d-')
assert worker or out.name.startswith('D2-formal-s1-route-v221d-')
plan=json.loads((work/('serial-v221d-workers.json' if worker else 'serial-v221d-route.json')).read_text())
row,=[r for r in plan['blocks' if worker else 'runs'] if r['directory']==out.name]
assert row['group']=='Opt1+Opt2' and row['attempt']==1
if not worker:assert row['formal'] and '--s1-route'in sys.argv
state=json.loads((work/'postcompare/state.json').read_text())
assert state['current_trial']==state['ability221']['running']==out.name and state['ability221']['phase']=='running'
assert record['kernel']==state['core212a']['kernel'] and record['load']=='idle' and record['gate']=='kernel'
record.update(formal=True,scenario='S1',experiment='A/S1',registration=row['directory'])
with (out/"formal-start.json").open("x") as f:""")
 files[W/'mc221_prepare.py']=x
 x=(D/'blocks217/run_live_supp217.py').read_text()
 x=sub(x,"hw['seed_drive']['format']=='qcow2'","hw['seed_drive']['format']==('qcow2' if cfg['stage'].startswith('D2-formal-s1-workers-v221d-') else 'raw')")
 files[H/'run_live_mc221.py']=x
 for p,x in files.items():
  if p.suffix=='.py':compile(x,str(p),'exec')
  else:json.loads(x)
 return files
def engine():
 x=old.read_text().split('def main(path):')[0]
 x=sub(x,"F=R/'s1'","F=Path("+repr(str(F))+")")
 x=sub(x,"routed=runpy.run_path(str(R/'stage_s1.py'))['routed']","routed=lambda name:runpy.run_path(str(R/'stage_s1.py'))['routed'](name).replace('v136d','v221d')")
 x=x.replace("v136d-reviewed.json","v221d-reviewed.json").replace("serial_v136d_s1_clock","serial_v221d_s1_clock").replace("ability136","ability221")
 x=sub(x,"dict(vcpu=1","dict(vcpu=2")
 x=sub(x,"'layout','seed','resources','ablation'","'layout','seed','ablation'")
 x=sub(x,"  assert k==z['kernel']","  assert old['resources']==dict(start['resources'],vcpu=1)and start['registration']==t.name and start['formal']\n  assert k==z['kernel']")
 x=x.replace("z['kernel']",repr(K2))
 x=sub(x,"  put(F/(name+'.end.json'),end)","  with (F/(name+'.end.json')).open('x')as f:__import__('json').dump(end,f)")
 x=sub(x,"  put(R/'accepted'/('%s-%03d.json'%(stage,n)),dict(","  return dict(")
 x=x.rstrip();assert x.endswith('))')
 x=x[:-1]+'\n'
 compile(x,'engine.py','exec')
 return x
def prepare():
 files=generate();F.mkdir(exist_ok=True)
 paths=[old,R/'stage_s1.py',src/'manifest.json',R/'ready/abilities-idle.json',D/'grouped.py',D/'blocks217/run_live_supp217.py',D/'matrix.py',S/'current_native_trial.py',Path('scripts/democtl.sh')]
 mapping={}
 for k,v in files.items():
  p=F/k.name
  if not p.exists():
   with p.open('x')as f:f.write(v)
  assert p.read_text()==v and not k.exists()
  mapping[str(k)]=dict(path=str(p),digest=sha(p));paths.append(p)
 if not(F/'manifest.json').exists():exclusive(F/'manifest.json',mapping)
 assert read(F/'manifest.json')==mapping
 if not(F/'engine.py').exists():
  with (F/'engine.py').open('x')as f:f.write(engine())
 assert (F/'engine.py').read_text()==engine()
 paths.extend([F/'manifest.json',F/'engine.py'])
 ctl=runpy.run_path(str(F/'engine.py'))
 slots=[t for t in matrix()['slots']if t['stage']==stage]
 sensors=read(W/'s1-sensor-order.json')['route_pairs'];grippers=read(W/'s1-gripper-order.json')['route_pairs']
 assert len(slots)==36 and sum(len(t['refs'])for t in slots)==210
 assert len(set(sensors))==len(set(grippers))==6 and not set(sensors)&set(grippers)
 workers=read(F/'serial-v221d-workers.json')['blocks']
 routes=read(F/'serial-v221d-route.json')['runs']
 assert len(workers)==6 and len(routes)==30
 assert {route(t['control'])for t in slots}=={r['directory']for r in routes+workers}
 for t in slots:
  name=route(t['control']);assert name==ctl['routed'](t['control'])
  assert not(B/name).exists()and not(Path('/tmp')/('eos-'+name[3:])).exists()
  row,=[q for q in routes+workers if q['directory']==name]
  assert row['attempt']==1 and row['group']=='Opt1+Opt2'
  if 'workers'in name:assert len(t['refs'])==10
  else:
   assert len(t['refs'])==1+15*(row['pair']in sensors)+5*(row['pair']in grippers)
   assert row['formal']and [r[1]for r in t['refs']if r[0]==3]==[row['group_round']]
  record=read(B/t['control']/'seed-reuse.json');donor=Path('/tmp')/('eos-'+record['previous'][3:])
  assert (donor/'seed.img').stat().st_ino==record['inode'] and (donor/'smp').read_text().strip()=='1'
  assert (donor/'seed-format').exists()==('workers'in name)
 register(stage,36,paths)
def run(t,ticket):
 assert t['stage']==stage and t['id']==ticket['slot']and ticket['owner']==os.getpid()
 assert read(D/'pending'/(ticket['id']+'.json'))==ticket and sha(ELF)==K2
 state=read(P/'state.json')
 assert not state['current_trial'] and state['core212a']['phase']=='complete_reviewed' and state['core212a']['kernel']==K2
 assert all(sha(k)==v for k,v in read(R/'ready/abilities-idle.json')['files'].items())
 n=t['n'];slot=t['control']
 for j,r in enumerate(state.get('ability221',{}).get('records',[]),1):
  q=read(D/'accepted'/('abilities-idle-%03d.json'%j))
  assert q['seal']==ticket['seal'] and q['directory']==r['directory'] and r['digest']==q['evidence'][str(B/r['directory']/'v221d-reviewed.json')]
 sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(H.resolve())]
 receipt=runpy.run_path(str(F/'engine.py'))['execute'](dict(slot=slot,n=n,id=ticket['id']))
 root=B/receipt['directory'];proof=root/receipt['proof'];a=read(proof)
 assert receipt['directory']==route(slot) and sha(proof)==receipt['digest']and a['verified']and a['kernel']==K2
 live=read(root/'exp_a/measured-vcpus.json');actual=read(root/'qemu-identity.json')
 own=root/('worker-virtualization.json'if 'workers'in root.name else 's1-virtualization.json')
 assert read(root/'exp_a/boot-evidence.json')['guest_cpu']==2 and live['vcpu_handles']==['0','1']
 for hw in [actual,read(own)]:
  assert all(hw[k]==live[k]for k in ('pid','vcpu_handles','launch_flags','boot_id','kvm_device_open','kvm_vm_open','seed_drive'))
 assert read(root/'formal-start.json')['guest_pid']==actual['pid']
 evidence=[proof,own,root/'seed-reuse.json',root/'ability-ledger.json',root/'priority-verdict.json',root/'formal-start.json',root/'qemu-identity.json',root/'exp_a/scene-release.json',root/'exp_a/measured-vcpus.json',root/'kernel-transition.json',F/'manifest.json']
 for row in a['rows']:
  assert sha(row['source'])==row['sha256'];evidence.append(Path(row['source']))
 if 'workers'in root.name:evidence.append(root/'worker-block.json')
 return dict(formal=True,released=receipt['released'],verified=receipt['verified'],seal=ticket['seal'],slot=t['id'],kernel=K2,resources=RES,directory=root.name,dispatch=ticket['id'],evidence={str(k):sha(k)for k in evidence},results=receipt['results'])
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--prepare']
 prepare()
