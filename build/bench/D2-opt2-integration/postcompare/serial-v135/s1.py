from pathlib import Path
import os,sys,runpy,traceback,time,subprocess,contextlib,hashlib
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';F=R/'s1'
base=runpy.run_path(str(R/'pair.py'));m=base['m'];read=m['read'];sha=m['sha'];put=m['put'];z=m['load']();stamp=m['now'];routed=runpy.run_path(str(R/'stage_s1.py'))['routed']
stage='abilities-idle'
def check(t,slot,archived=False):
 refs=z['roots'][slot]['refs'];rows=[];ids=set();keys=set()
 assert t.name==(slot if archived else routed(slot))
 start=read(t/'formal-start.json');k=start['kernel'];release=read(t/'exp_a/scene-release.json')
 assert release['guest_released']and release['scene_released']
 assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert 'ability-scheduler'in start['mechanisms'] and 'periodic-control-accounting'in start['mechanisms']
 if not archived:
  old=read(B/slot/'formal-start.json');assert all(old[x]==start[x]for x in ('gate','mechanisms','layout','seed','resources','ablation','load','delay_ms'))
  assert k==z['kernel']==read(t/'kernel-transition.json')['observed']
 for i,j,path in refs:
  x=t/'s1-result.json'if i==3 else t/path.split('/',1)[1]/'result.json'
  h=read(x);case=next(y['case']for y in z['cells']if y['index']==i)
  assert h['group']=='Opt1+Opt2'and h['formal'] and h['group_round']==j and h['kernel']==k
  assert h['passed']and h['status']=='succeeded' and all(v for k1,v in h.items()if k1.endswith('_ok'))
  assert h['invocation'] and h['invocation']not in ids and h['framework_task']
  ids.add(h['invocation'])
  if i==3:
   assert h['worker_verified']and h['grants']==h['finishes']==h['terminal']==1 and h['host_commands']==0 and h['max_base_mm']<=1
  else:
   assert h['ability']==case and h['trajectory_ok'];keys.add((case,j))
  rows.append(dict(index=i,ordinal=j,case=case,invocation=h['invocation'],framework=h['framework_task'],elapsed_s=h.get('elapsed_s'),passed=h['passed'],source=str(x),sha256=sha(x)))
 if 'workers'in slot:
  h=read(t/'worker-block.json');assert h['verified']and len(rows)==10
 if not archived:
  ledger=read(t/'ability-ledger.json')['formal_cells']
  assert {(h['case'],r['group_round'])for h in ledger for r in h['trials']}==keys
  assert sum(h['passed']for h in ledger)==len(keys)
 return rows
def activate(ledger):
 for name,v in read(F/'manifest.json').items():
  dest=Path(name);assert sha(v['path'])==v['digest']
  if not ledger['records']:
   with dest.open('xb')as f:f.write(Path(v['path']).read_bytes())
  assert sha(dest)==v['digest']
def execute(ticket):
 slot=ticket['slot'];n=ticket['n'];name=routed(slot);t=B/name
 with contextlib.ExitStack()as g:
  u,state=base['locked'](g);ledger=state.setdefault('ability136',dict(records=[],phase='ready'))
  assert slot==z['stages'][stage]['slots'][n-1] and len(ledger['records'])==n-1 and ledger['phase']in ('ready','reviewed')
  activate(ledger)
  guest=Path('/tmp')/('eos-'+name[3:]);assert not t.exists()and not guest.exists()
  worker='workers'in name;idx=int(name.rsplit('-r',1)[1])
  prior=read(B/slot/'seed-reuse.json');donor=Path('/tmp')/('eos-'+prior['previous'][3:])
  assert donor.is_dir()and (donor/'seed.img').stat().st_ino==prior['inode']
  args=['--formal-s1-workers']if worker else['--formal-s1-route','--reclaim-kernel']
  cmd=[sys.executable,'-Bu',str(W/'serial_v136d_s1_clock.py'),str(idx),*args,'--gate','--feedback','--reuse='+str(donor),'--combined','--cycles']
  ledger.update(phase='running',owner=os.getpid(),running=name,dispatch=ticket['id'])
  state.update(status='ability136_running',updated=stamp(),current_trial=name);u['atomic'](P/'state.json',state)
  start=stamp()
  with (F/(name+'.log')).open('x')as log:rc=u['monitor86'](cmd,log,t,F)
  rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').exists()else{}
  pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
  end=dict(directory=name,started=start,ended=stamp(),returncode=rc,released=clean)
  put(F/(name+'.end.json'),end)
  if t.is_dir():put(t/'priority-verdict.json',end)
  ledger.update(phase='audit_pending'if clean else'reconcile',running=None if clean else name,last=end)
  state.update(status='ability136_'+ledger['phase'],updated=stamp(),current_trial=None if clean else name);u['atomic'](P/'state.json',state)
  assert clean and rc==0 and read(t/'seed-reuse.json')['previous']==prior['previous']
  assert sha(guest/'starryos.elf')==z['kernel']and (guest/'seed.img').samefile(donor/'seed.img')
  import bind_fixed_v92
  boot=bind_fixed_v92.boot(t);power=runpy.run_path(str(m['J']/'register.py'))['power110'](t)
  rows=check(t,slot);ids=[r['invocation']for r in rows]
  assert not set(ids).intersection(i for x in ledger['records']for i in x['invocations'])
  assert sha(W/'formal-matrix.json')==z['matrix'] and boot['verified']and not power['count']
  proof=t/'v136d-reviewed.json'
  # Reused read-only disk. Record the donor, inode, and boot evidence without hashing an 8 GiB image during measurement.
  seed=read(t/'seed-reuse.json');assert seed['inode']==prior['inode']
  put(proof,dict(directory=name,slot=slot,rows=rows,kernel=z['kernel'],donor=seed,boot=boot,power=power,verified=True,release=sha(t/'exp_a/scene-release.json')))
  ledger['records'].append(dict(n=n,slot=slot,directory=name,invocations=ids,digest=sha(proof)))
  ledger['phase']='reviewed';state.update(status='ability136_reviewed',updated=stamp());u['atomic'](P/'state.json',state)
  put(R/'accepted'/('%s-%03d.json'%(stage,n)),dict(stage=stage,n=n,slot=slot,dispatch=ticket['id'],directory=name,seed=z['image'],seed_role='carry_reference_only',actual_donor=seed,kernel=z['kernel'],verified=True,released=True,proof=proof.name,digest=sha(proof),results=[[r['index'],r['ordinal'],True]for r in rows],continue_safe=True))
def main(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);owner=read(R/'owner.json')
 assert os.getppid()==owner['pid']and m['alive'](owner['pid'],owner['ticks'])
 p=R/'ready'/(stage+'.json');assert ticket['stage']==stage and ticket['id']==path.stem and ticket['spec']==sha(p)and all(sha(k)==v for k,v in read(p)['files'].items())
 execute(ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:main(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)