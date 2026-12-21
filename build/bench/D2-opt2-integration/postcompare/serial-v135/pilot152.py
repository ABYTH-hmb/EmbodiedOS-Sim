"""One native S5 F2 disconnect and reconnect. Publish after a clean release and the original evidence checks."""
from pathlib import Path
import sys,os,runpy,datetime as dt,json,hashlib,contextlib,subprocess,traceback,time
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';Q=W/'ce-validation';R=P/'serial-v135';F=R/'pilot152'
base=runpy.run_path(str(R/'pair.py'));m=base['m'];read=m['read'];sha=m['sha'];put=m['put'];z=m['load']()
stamp=lambda:dt.datetime.now().astimezone().isoformat()
def order(stage):
 assert stage in ('pilot-drop',)
 return F/(stage+'.json')
def validate(stage,n,slot):
 spec=read(R/'ready'/(stage+'.json'));reg=read(order(stage));rows=reg['runs']
 assert spec['stage']==stage and spec['runner']==str(R/'pilot152.py')and spec['plan']==sha(R/'plan.json')
 assert all(sha(k)==h for k,h in spec['files'].items())
 assert len(rows)==len(z['stages'][stage]['slots'])==spec['through']and 1<=n<=len(rows)
 r=rows[n-1];assert r['ordinal']==n and r['family']==stage and r['kind']=='pilotdrop' and r['reference_trial']==slot
 assert slot==z['stages'][stage]['slots'][n-1]and r['kernel']==z['kernel']
 assert r['directory']==slot.replace('-opt12-cycles-','-v152a-opt12-cycles-')and r['directory']!=slot
 src=read(Q/'jobs'/(slot+'.json'))
 assert src['kernel']==r['parent_kernel'] and all(src[k]==r[k] for k in src.keys()-{'registered','directory','kernel','source_sha256','clock'})
 assert r['formal']and r['group']=='Opt1+Opt2'and r['side']=='joint'
 assert (r['solver_seconds'],r['vcpu'],r['mib'])==(3,1,4096) and r['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
 path=Q/r['revision']/'joint/seal.json';seed=read(path)
 assert sha(path)==r['seed_seal']and seed['top_sha256']==r['seed_image']and seed['kernel']==src['kernel']
 assert seed['original_solver_sha256']==r['solver_digest']==read(Q/'stream-pair-v120/joint/seal.json')['original_solver_sha256']
 clock,=[p for p in reg['clocks'].values()if Path(p['path']).resolve()==Path(r['clock'])]
 assert sha(clock['tmp'])==clock['digest']==r['clock_sha']
 return r,clock,seed
def command(r,seed):
 variant=r.get('variant')
 label=r['load']+'-'+r['design']+('-'+variant if variant in ('user','kernel')else '')
 donor=Path('/tmp')/('eos-'+seed['donor_trial'][3:])
 return [sys.executable,'-Bu',r['clock'],str(r['group_round']),'--measure=pilotdrop','--gate','--feedback','--reuse='+str(donor),'--combined','--cycles']
def execute(ticket):
 stage=ticket['stage'];n=ticket['n'];slot=ticket['slot']
 with contextlib.ExitStack()as g:
  u,st=base['locked'](g)
  r,clock,seed=validate(stage,n,slot)
  ledger=st.setdefault('pilot152',dict(phase='ready',records=[]))
  assert ledger['phase'] in ('reviewed','ready')
  accepted=m['tickets'](z)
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
  assert sha(P/'kernel-ack-v89a/starryos.elf')==r['kernel']
  assert sha(seed['image'])==r['seed_image']
  import socket,ssl
  with socket.create_connection(('api.deepseek.com',443),timeout=12) as sock:
   with ssl.create_default_context().wrap_socket(sock,server_hostname='api.deepseek.com')as tls:assert tls.version()
  with socket.socket()as sock:sock.bind(('127.0.0.1',r['relay']))
  put(job,r)
  run=dict(directory=name,group=r['group'],formal=True,group_round=r['group_round'],design=r['design'],index=r['index'],started=stamp(),load=r['load'],pid=os.getpid(),phase='running')
  ledger.update(phase='running',owner=os.getpid(),running=name,order_sha=sha(order(stage)),stage=stage,dispatch=ticket['id'])
  st.update(status='pilot152_'+stage+'_running',current_trial=name,updated=stamp());u['atomic'](P/'state.json',st)
  with (F/(name+'.log')).open('x')as log:
   child=subprocess.Popen(command(r,seed),stdout=log,stderr=subprocess.STDOUT)
   run.update(runner_pid=child.pid);put(F/(name+'.start.json'),run);rc=child.wait()
  rel=read(t/'exp_a/scene-release.json')if(t/'exp_a/scene-release.json').is_file()else {}
  pid=read(t/'private-runtime.json').get('pid')if(t/'private-runtime.json').exists()else None
  clean=bool(rel.get('guest_released')and rel.get('scene_released')and not list(u['fm'].qemu_pids())and(not pid or not Path('/proc',str(pid)).exists()))
  run.update(ended=stamp(),returncode=rc,passed=rc==0,phase='needs_review'if stage=='wrist'else'needs_audit')
  put(rcp,run)
  ledger.update(phase='audit_pending' if clean else'reconcile',last=name,running=None if clean else name)
  st.update(status='pilot152_'+ledger['phase'],current_trial=None if clean else name,updated=stamp());u['atomic'](P/'state.json',st)
  assert clean and st==read(P/'state.json') and not (t/'result.json').exists()
  start=read(t/'formal-start.json');control=read(B/slot/'formal-start.json')
  assert all(start[k]==control[k]for k in ('resources','mechanisms','load','gate','delay_ms','ablation','scene_key','seed','layout'))
  assert start['formal'] and start['kernel']==r['kernel']==read(t/'kernel-transition.json')['observed']==sha(trial/'starryos.elf')
  assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
  stored=read(t/'seed-storage.json')
  assert stored['top_sha256']==r['seed_image']==sha(trial/'seed.img')and stored['original_solver_sha256']==r['solver_digest']
  assert read(t/'kernel-transition.json')['image_unchanged']
  import bind_fixed_v92
  boot=bind_fixed_v92.boot(t);assert boot['verified']
  sys.path[:0]=[str(Path('scripts/bench').resolve()),str(W.resolve()),str((B/'D2-hwaccel-verification').resolve())]
  import run_matched_pilot_drop_v1 as pilot
  measured=read(t/'measurement.json')
  assert rc==0 and measured['passed']and measured['injected']and clean and run['passed']
  detail=pilot.verify(r,t.resolve());assert not detail['duplicate_violations'] and len(set(detail['executions']))==4
  assert detail['model_calls']>0 and detail['max_lift_m']>=.08 and detail['final_xy_mm']<=5
  assert not set(detail['executions']).intersection(x for v in ledger['records']for x in v['executions'])
  summary=dict(measured,**detail);put(t/'result.json',summary)
  assert st==read(P/'state.json') and read(job)==r and sha(W/'formal-matrix.json')==z['matrix']
  ix,j,_=z['roots'][slot]['refs'][0];assert j==r['group_round']
  ex=summary['grasp']
  assert ex and ex not in {k['execution'] for k in ledger['records']}
  proof=t/'v152a-reviewed.json';passed=summary['passed']
  assert type(passed)==bool
  audit=dict(verified=True,slot=slot,stage=stage,case=ix,round=j,passed=passed,execution=ex,directory=name,boot=boot,actual_image=stored['top_sha256'],kernel=start['kernel'],solver=r['solver_digest'],job_sha=sha(job),terminal_sha=sha(rcp),files={x.name:sha(x)for x in t.iterdir()if x.is_file()and x.suffix in ('.json','.jsonl')},release=sha(t/'exp_a/scene-release.json'),result=summary)
  put(proof,audit)
  ledger['records'].append(dict(stage=stage,slot=slot,n=n,passed=passed,directory=name,execution=ex,executions=detail['executions'],review=str(proof),digest=sha(proof)))
  ledger.update(phase='reviewed');st.update(status='pilot152_reviewed',updated=stamp());u['atomic'](P/'state.json',st)
  receipt=dict(stage=stage,n=n,dispatch=ticket['id'],slot=slot,kernel=start['kernel'],seed=z['image'],seed_role='carry_reference_only',actual_image=stored['top_sha256'],image_seal_sha=r['seed_seal'],released=True,verified=True,directory=name,proof=proof.name,digest=sha(proof),results=[[ix,j,passed]],continue_safe=passed)
  put(R/'accepted'/('%s-%03d.json'%(stage,n)),receipt)
  assert passed
def main(path):
 assert __debug__ and path.parent==R/'pending'
 ticket=read(path);owner=read(R/'owner.json')
 assert os.getppid()==owner['pid'] and m['alive'](owner['pid'],owner['ticks'])
 assert ticket['id']==path.stem and ticket['spec']==sha(R/'ready'/(ticket['stage']+'.json'))
 execute(ticket)
if __name__=='__main__':
 os.umask(0o077)
 try:main(Path(sys.argv[1]))
 except BaseException as e:
  put(R/'dispatch'/('error-'+str(time.time_ns())+'.json'),dict(error=type(e).__name__,frames=[(Path(x.filename).name,x.lineno)for x in traceback.extract_tb(e.__traceback__)]));sys.exit(2)