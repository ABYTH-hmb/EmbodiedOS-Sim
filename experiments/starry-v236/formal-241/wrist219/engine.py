"""One actual A/C/E slot. Publish after a clean release and the original evidence checks."""
from pathlib import Path
import sys,os,runpy,datetime as dt,json,hashlib,contextlib,subprocess,traceback,time
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';Q=W/'ce-validation';R=P/'serial-v135';F=R/'typed219'
base=runpy.run_path(str(R/'pair.py'));m=base['m'];read=m['read'];sha=m['sha'];put=m['put'];z=m['load']()
stamp=lambda:dt.datetime.now().astimezone().isoformat()
def order(stage):
 assert stage in ('motion','vision','wrist')
 return F/(stage+'.json')
def command(r,seed):
 variant=r.get('variant')
 label=r['load']+'-'+r['design']+('-'+variant if variant in ('user','kernel')else '')
 donor=Path('/tmp')/('eos-'+seed['donor_trial'][3:])
 return [sys.executable,'-Bu',r['clock'],str(r['group_round']),'--measure=motion','--motion-label='+label,'--gate','--feedback','--reuse='+str(donor),'--combined','--cycles']
def execute(ticket,validate,accepted):
 stage=ticket['stage'];n=ticket['n'];slot=ticket['slot']
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g)
  r,clock,seed=validate(stage,n,slot)
  ledger=st.setdefault('serial219',dict(phase='ready',records=[]))
  assert ledger['phase'] in ('reviewed','ready')
  assert len(ledger['records'])==n-1==len(accepted)
  assert slot not in accepted and all(k in accepted for k in z['stages'][stage]['slots'][:n-1])
  name=r['directory'];t=B/name
  trial=Path('/tmp')/('eos-'+name[3:])
  job=Q/'jobs'/(name+'.json');rcp=Q/'runs'/(name+'.json')
  assert not any(p.exists()for p in (t,trial,job,rcp,F/(name+'.log')))
  path=Path(clock['path'])
  if not path.exists():
   with path.open('xb')as f:f.write(Path(clock['tmp']).read_bytes())
  assert sha(path)==r['clock_sha'] and all(sha(k)==v for k,v in r['source_sha256'].items())
  assert u['priority'].inherited_slot()==os.getpid() and not list(u['fm'].qemu_pids())
  assert not (Q/'priority.active').exists()
  assert sha(W/'multicore-236/starryos-2.elf')==r['kernel']
  assert sha(seed['image'])==r['seed_image']
  put(job,r)
  run=dict(directory=name,group=r['group'],formal=True,group_round=r['group_round'],design=r['design'],index=r['index'],started=stamp(),load=r['load'],pid=os.getpid(),phase='running')
  ledger.update(phase='running',owner=os.getpid(),running=name,order_sha=sha(order(stage)),stage=stage,dispatch=ticket['id'])
  st.update(status='serial219_'+stage+'_running',current_trial=name,updated=stamp());u['atomic'](P/'state.json',st)
  with (F/(name+'.log')).open('x')as log:
   child=subprocess.Popen(command(r,seed),stdout=log,stderr=subprocess.STDOUT)
   run.update(runner_pid=child.pid);put(F/(name+'.start.json'),run);rc=child.wait()
  rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').is_file()else {}
  pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
  run.update(ended=stamp(),returncode=rc,passed=rc==0,phase='needs_review'if stage=='wrist'else'needs_audit')
  put(rcp,run)
  ledger.update(phase='audit_pending' if clean else'reconcile',last=name,running=None if clean else name)
  st.update(status='serial219_'+ledger['phase'],current_trial=None if clean else name,updated=stamp());u['atomic'](P/'state.json',st)
  assert clean and st==read(P/'state.json') and not (t/'result.json').exists()
  start=read(t/'formal-start.json');control=read(B/slot/'formal-start.json')
  assert all(start[k]==control[k]for k in ('mechanisms','load','gate','delay_ms','ablation','scene_key','seed','layout'))
  assert start['formal'] and start['kernel']==r['kernel']==read(t/'kernel-transition.json')['observed']==sha(trial/'starryos.elf')
  assert start['resources']==dict(control['resources'],vcpu=2) and control['resources']['vcpu']==1
  assert start['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
  stored=read(t/'seed-storage.json')
  assert stored['top_sha256']==r['seed_image']==sha(trial/'seed.img')and stored['original_solver_sha256']==r['solver_digest']
  assert read(t/'kernel-transition.json')['image_unchanged']
  import bind_fixed_v92
  boot=bind_fixed_v92.boot(t);assert boot['verified']
  summary=runpy.run_path(str(F/'review219.py'))['review'](r)
  assert st==read(P/'state.json') and read(job)==r and sha(W/'formal-matrix.json')==z['matrix']
  ix,j,_=z['roots'][slot]['refs'][0];assert j==r['group_round']
  ex=summary['raw']['debug_id'] if stage=='wrist'else summary['execution']
  assert ex and ex not in {k['execution'] for k in ledger['records']}
  proof=t/'v219a-reviewed.json';passed=summary['passed']
  assert type(passed)==bool
  audit=dict(verified=True,slot=slot,stage=stage,case=ix,round=j,passed=passed,execution=ex,directory=name,boot=boot,actual_image=stored['top_sha256'],kernel=start['kernel'],solver=r['solver_digest'],job_sha=sha(job),terminal_sha=sha(rcp),files={x.name:sha(x)for x in t.iterdir()if x.is_file()and x.suffix in ('.json','.jsonl')},release=sha(t/'exp_a/scene-release.json'),result=summary)
  put(proof,audit)
  ledger['records'].append(dict(stage=stage,slot=slot,n=n,passed=passed,directory=name,execution=ex,review=str(proof),digest=sha(proof)))
  ledger.update(phase='reviewed');st.update(status='serial219_reviewed',updated=stamp());u['atomic'](P/'state.json',st)
  receipt=dict(stage=stage,n=n,dispatch=ticket['id'],slot=slot,kernel=start['kernel'],seed=z['image'],seed_role='carry_reference_only',actual_image=stored['top_sha256'],image_seal_sha=r['seed_seal'],released=True,verified=True,directory=name,proof=proof.name,digest=sha(proof),results=[[ix,j,passed]],continue_safe=passed)
  return receipt
