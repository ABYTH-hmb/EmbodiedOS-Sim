from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')


import shutil,contextlib,fcntl
D=C/'formal-241'; h=D/'reconcile-motion024'
sid='motion-024';rid='motion-024-1797766659161115881';name='D2-formal-motion-S4-E-v218a-opt12-cycles-r4'
t=B/name;pending=D/'pending'/(rid+'.json');inc=D/'incident-1797766941172153278.json'
job=Q/'jobs'/(name+'.json');rcp=Q/'runs'/(name+'.json')
startfile=t/'formal-start.json';release=t/'exp_a/scene-release.json'
pr=P/'state.json';fs=C/'正式状态.json';engine=D/'motion218/engine.py';runner=D/'resume_fixed_cpu01.py'
def qemus():
 out=[]
 for p in Path('/proc').glob('[0-9]*'):
  try:
   if (p/'comm').read_text().startswith('qemu-system'):
    out.append((int(p.name),int((p/'stat').read_text().split()[21])))
  except FileNotFoundError:continue
 return out
def guard():
 assert __debug__ and dt.datetime.now()<dt.datetime(2026,12,21,20)
 assert not(C/'PAUSE').exists()and not(D/'PAUSE').exists()and not(Q/'priority.active').exists()
 assert list((D/'pending').glob('*.json'))==[pending]and not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json')) and not list((C/'stops-239').glob('*.pending.json'))
 assert not (D/'accepted'/(sid+'.json')).exists()and not (D/'tickets'/pending.name).exists()
 assert sha(pending)=='d53d69d30b18a82aeca933e164c44c1b7522c713dccb6952699180fc0533e346'
 assert sha(engine)=='66a62b674e728b004719b44c3327847f824b44a01977d21e15342a916ba09f1b'
 assert sha(D/'motion.py')==read(pending)['runner_sha']=='a1bfc058c12e4f891b427a66b7df4750ffb0c27bfa41699bf1330debe9d80a05'
 assert sha(runner)=='846ac481a992b5607d6b480e2578314990aca36aa638d32e15e20faf89a24e9f'
 assert sha(inc)=='a1cae7f8f4b4700fcd4b412c54fbd850b22485cf0b3cbbda34d941a49ca7ce6a'
 assert read(inc)['frames'][-1]==['engine.py',50]and read(inc)['kind']=='AssertionError'
 assert sha(rcp)=='1bbb954ee820c7db4ef9f2f6bd5203b92987ff946583016dc9d8dc0eb31b6433'
 assert sha(t/'measurement.json')=='b80feb4dd1f2f6b19cde35d8da830572c0955396175d1dda7f30937d8f584fc0'
 f=read(fs);o=read(R/'owner.json');ticket=read(pending);rec=read(rcp);rel=read(release);start=read(startfile)
 assert f['reviewed']==158 and f['failed']==10 and f['slot']==sid and f['dispatch']==ticket['id']==rid
 assert o['pid']==ticket['owner']==rec['pid']==f['owner']==203230 and o['ticks']==f['ticks']==17438833
 assert rec['runner_pid']==212610 and rec['returncode']==0 and rec['passed'] and rec['phase']=='needs_audit'
 assert rec['directory']==name and rec['formal'] and rec['design']=='E' and rec['group_round']==4
 assert rel['guest_released'] and rel['scene_released'] and rel['retired_scene']==start['scene']==rel['original_scene']
 assert rel['guest_pid']==start['guest_pid']==read(t/'qemu-identity.json')['pid']==212727
 assert read(t/'private-runtime.json')['pid']==212651
 assert not any(Path('/proc',str(i)).exists()for i in (203230,212727,212651,212610))
 assert not (t/'result.json').exists() and not (t/'v218a-reviewed.json').exists()
def inspect024():
 guard()
 st=read(pr);a=st['serial218'];r=read(job);v=read(t/'measurement.json');raw=read(t/'motion-raw.json')
 assert st['status']=='serial218_reconcile' and a['phase']=='reconcile' and a['dispatch']==rid and a['running']==st['current_trial']==name and a['owner']==203230
 assert sha(pr)=='fb0a97f20f7413c3da13ada8655fd793ef7a4869d749108db3d349de3332f902'
 assert len(a['records'])==23 and r==read(R/'typed218/motion.json')['runs'][23] and r['directory']==name
 assert v['metric']==raw and v['passed'] and all(v['checks'].values()) and v['original_passed'] and not v['clock']['requires_review']
 assert v['kernel']==read(C/'已锁版.json')['kernel']==read(startfile)['kernel']==read(t/'kernel-transition.json')['observed']
 assert read(startfile)['resources']==read(C/'已锁版.json')['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert read(t/'qemu-identity.json')['vcpu_handles']==['0','1'] and read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
 pressure=read(t/'pressure-check.json');assert pressure['verified'] and all(pressure['checks'].values())
 fi=read(t/'motion-identifiers.json');ex=fi['execution_id'];assert ex=='rex-cb79b2a3-9513-4a5b-b121-32b22fd19c74' and ex not in {i['execution']for i in a['records']}
 assert fi['execution_status']=='completed'and fi==v['audit']
 acts=fi['abilities'];assert [x['task']for x in acts]==['SetOpening','MoveToPosture'] and all(x['status']=='succeeded'for x in acts)
 traj=[json.loads(x)for x in(t/v['trace']).read_text().splitlines()]
 assert len(traj)==v['clock']['samples']==1238 and all(x['generation']==fi['generation'] and x['instance_id']==readscene for readscene in [read(startfile)['scene']]for x in traj)
 assert all(b['t_ns']>=a['t_ns']for a,b in zip(traj,traj[1:]))
 endpoint=1000*math.dist(traj[-1]['base_pos'][:2],[0,.5])
 assert abs(endpoint-v['endpoint_mm'])<1e-6 and math.dist(traj[0]['base_pos'],traj[-1]['base_pos'])>.45
 before=read(t/'motion-before.json')['counters'];after=read(t/'motion-after.json');stream=after['streams']
 delta={k:after['counters'][k]-x for k,x in before.items() if k.startswith(('jobs_','sc_pf_','smp_ai_','smp_sensor_'))or k in v['counter_delta']}
 assert all(delta[k]==x for k,x in v['counter_delta'].items())
 calls=[json.loads(x) for x in(t/'host-command-receipts.jsonl').read_text().splitlines()]
 gates=[x for x in stream['gate']if x['boundary']=='motion']
 assert len(calls)==len(gates)==v['physical_commands']==4 and {x['command']for x in calls}=={x['reference']for x in gates}
 assert all(g['mode']=='kernel' and g['allowed']and g['runtime_ack'] and g['buffer_released']and g['generation']==fi['generation'] for g in gates)
 cycles=runpy.run_path(str(D/'motor_report236.py'))['periods'](t,after)
 assert v['periods']['verified']and len(cycles)==v['periods']['jobs']==delta['jobs_completed']==delta['jobs_cpu_caliber']==8
 assert sum(z['total_ms']>20 for z in cycles)==v['periods']['over_20ms']==8
 keep=[job,rcp,startfile,release,inc,t/'measurement.json',t/'motion-raw.json',t/'motion-identifiers.json',t/'motion-before.json',t/'motion-after.json',t/v['trace'],t/'host-command-receipts.jsonl',t/'pressure-check.json',t/'qemu-identity.json',t/'kernel-transition.json',R/'typed218'/(name+'.log'),R/'typed218'/(name+'.start.json')]
 return dict(directory=name,execution=ex,terminal=fi['execution_status'],verified_checks=v['checks'],pressure=pressure['checks'],elapsed_s=raw['total_s'],first_s=raw['ttfm_s'],samples=len(traj),endpoint_mm=endpoint,commands=[z['command'] for z in calls],gate_ages_ms=[z['age_upper_ns']/1e6 for z in gates],delta=delta,periods=cycles,release=read(release),incident=read(inc),evidence={str(p):sha(p)for p in keep},timing_caveat='Other QEMU detected during reconciliation. Exclusive host use during the measurement cannot be certified. Report this attempt separately in sensitivity checks.')

def exclusive(p,o):
 with p.open('x')as fp:json.dump(o,fp,ensure_ascii=False,indent=2)
def prepared():
 original=engine.read_text()
 assert sha(engine)=='66a62b674e728b004719b44c3327847f824b44a01977d21e15342a916ba09f1b'
 check=original[original.index("  start=read(t/'formal-start.json')"):original.index('  put(proof,audit)')]
 assert 'Popen' not in check and 'review218.py'in check and 'assert boot' in check
 check=compile(__import__('textwrap').dedent(check),str(engine)+'[51:68]','exec')
 return check
def snapshot():
 with (R/'owner.lock').open('a')as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  detail=inspect024();prepared()
  if h.exists():
   assert read(h/'offline.json')==detail and sha(h/'state.json')==sha(pr) and sha(h/pending.name)==sha(pending)
  else:
   h.mkdir(mode=0o700)
   for p in [fs,pr,D/'coverage.json',D/'failure-review.json',inc,pending,R/'owner.json']:shutil.copy2(p,h/p.name)
   exclusive(h/'offline.json',detail)
   exclusive(h/'observation.json',dict(at=now(),qemu=qemus(),guest_released=True,experiment_processes_alive=False,previous_owner=read(R/'owner.json'),script_sha=sha(__file__)))
  f=read(fs)
  if f['phase']=='running':
   f.update(phase='reconcile',updated=now(),reason='motion-024 released, awaiting exclusive host for original audit',previous_owner=f['owner'])
   save(fs,f)
  print(now(),'pending after release',detail['execution'],qemus(),flush=True)
def free():
 return not qemus()and not (Q/'priority.active').exists()
def archive():
 guard();assert free() and inspect024()==read(h/'offline.json')and sha(h/'state.json')==sha(pr)
 assert sha(__file__)==read(h/'observation.json')['script_sha']
 ctl=runpy.run_path(str(runner));matrix=ctl['matrix']();seal=read(C/'已锁版.json');key=ctl['canonical'](seal)
 assert matrix==read(D/'matrix.json')and key==read(pending)['seal']and ctl['canonical'](matrix)==seal['matrix']
 mo=runpy.run_path(str(D/'motion.py'))
 slot,=[x for x in matrix['slots'] if x['id']==sid]
 control=slot['control']; assert slot['refs']==[[31,4,control]]and slot['n']==24
 summary,done=ctl['coverage'](matrix,key);assert summary['reviewed']==158 and summary['failed']==10 and ctl['choose'](matrix,done)==(slot,D/'motion.py')
 assert not ctl['M']['alive'](*ctl['M']['load']()['prior']) and not ctl['M']['alive'](203230,17438833)
 assert sha(ctl['ELF'])==seal['kernel']and all(sha(k)==v for k,v in seal['evidence'].items())
 r=read(job);trial=Path('/tmp')/('eos-'+name[3:]);reg=read(D/'motion218/motion.json')
 assert read(R/'typed218/motion.json')==reg and reg['runs'][23]==r
 old,_,seed=mo['origin']['validate']('motion',24,control)
 assert all(old[k]==r[k]for k in old.keys()-{'kernel','directory','registered','vcpu','source_sha256','clock','clock_sha'})
 assert all(r['source_sha256'][k]==v for k,v in old['source_sha256'].items()) and r['vcpu']==2 and r['clock_sha']==sha(r['clock'])
 assert all(sha(p)==v for p,v in r['source_sha256'].items())and sha(seed['image'])==r['seed_image']
 assert sha(trial/'starryos.elf')==r['kernel']==seal['kernel']and sha(trial/'seed.img')==r['seed_image']
 sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(mo['H'].resolve())]
 eng=runpy.run_path(str(engine));base=eng['base'];ticket=read(pending)
 for j,record in enumerate(read(pr)['serial218']['records'],1):
  prev=done['motion-%03d'%j]
  assert record['n']==j and prev['directory']==record['directory']==reg['runs'][j-1]['directory']and prev['seal']==key
  assert sha(record['review'])==record['digest']
 check=prepared()
 with (R/'owner.lock').open('a')as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  # Only clear the stale pointer after the original guest, host subprocess and all QEMU instances have exited.
  with contextlib.ExitStack()as scope:
   raw=runpy.run_path(str(P/'parallel-runner-v98.py'))
   fcntl.flock(scope.enter_context((P/'postcompare.lock').open('r')),fcntl.LOCK_EX|fcntl.LOCK_NB)
   raw['fm'].full_lock(scope)
   guard();assert free()and read(pr)==read(h/'state.json') and read(pending)==ticket
   s=read(pr);a=s['serial218']
   assert s['current_trial']==a['running']==name and a['phase']=='reconcile'and len(a['records'])==23
   a.update(phase='audit_pending',running=None);s.update(current_trial=None,status='serial218_audit_pending',updated=now())
   raw['atomic'](pr,s)
  with contextlib.ExitStack()as scope:
   u,st=base['locked'](scope)
   guard();assert st==s and free() and not list(u['fm'].qemu_pids())and u['priority'].inherited_slot()==os.getpid()
   ledger=st['serial218']
   env=dict(eng,stage='motion',slot=control,n=24,name=name,t=t,trial=trial,job=job,rcp=rcp,r=r,u=u,st=st,ledger=ledger,ticket=ticket)
   exec(check,env)
   audit=env['audit'];proof=env['proof'];ex=env['ex']
   assert audit['passed'] is True and audit['verified']and audit['case']==31 and audit['round']==4 and ex==read(h/'offline.json')['execution']
   assert proof==t/'v218a-reviewed.json' and not proof.exists() and (t/'result.json').exists()
   assert free()and st==read(pr)and read(pending)==ticket and read(job)==r
   start=read(startfile);live=read(t/'exp_a/measured-vcpus.json');q=read(t/'qemu-identity.json')
   assert start['guest_pid']==q['pid']==live['pid']and read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
   assert all(q[k]==live[k] for k in ('vcpu_handles','boot_id','seed_drive','launch_flags','kvm_vm_open','kvm_device_open'))
   eng['put'](proof,audit)
   files=[R/'typed218/motion.json',proof,t/'measurement.json',t/'result.json',startfile,t/'qemu-identity.json',t/'kernel-transition.json',release,t/'exp_a/measured-vcpus.json',t/'motion-identifiers.json',t/read(t/'measurement.json')['trace'],t/'host-command-receipts.jsonl',job,rcp,inc,h/'offline.json',h/'observation.json',Path(__file__)]
   res=dict(formal=True,released=True,verified=True,seal=key,slot=sid,kernel=seal['kernel'],resources=seal['resources'],directory=name,dispatch=rid,evidence={str(p):sha(p)for p in files},results=[[31,4,audit['passed']]],host_exclusivity='unconfirmed at cleanup; retain with caveat')
   ctl['reviewed'](matrix,slot,res,key)
   assert res['directory']not in {x['directory']for x in done.values()}and free() and st==read(pr)
   assert ctl['choose'](matrix,dict(done,**{sid:res}))[0]['id']=='motion-025'
   ledger['records'].append(dict(stage='motion',slot=control,n=24,passed=audit['passed'],directory=name,execution=ex,review=str(proof),digest=sha(proof)))
   ledger.update(phase='reviewed');st.update(status='serial218_reviewed',updated=now())
   u['atomic'](pr,st);ctl['exclusive'](D/'accepted'/(sid+'.json'),res)
   assert read(pending)==ticket
   pending.rename(D/'tickets'/pending.name)
   stats,done=ctl['coverage'](matrix,key);assert stats['reviewed']==159 and stats['passed']==149 and stats['failed']==10
   ctl['record']('reviewed',stats,slot=sid)
   print(now(),'original audit complete',ex,flush=True)
def wait_idle():
 # One pending receipt only. Leave every other session alone.
 idle=None;last=None
 while True:
  assert dt.datetime.now()<dt.datetime(2026,12,21,20)and not (C/'PAUSE').exists()and not (D/'PAUSE').exists()
  guests=qemus();busy=bool(guests)or(Q/'priority.active').exists()
  if last!=guests:print(now(),'QEMU',guests,flush=True);last=guests
  if busy:idle=None
  elif idle is None:idle=time.monotonic()
  elif time.monotonic()-idle>=105:return
  time.sleep(3)
def main():
 assert __debug__ and sys.argv[1:] in (['--snapshot'],['--finish-once'])
 if sys.argv[1:] == ['--snapshot']:snapshot();return
 with (h/'finish.lock').open('a')as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  guard();assert sha(__file__)==read(h/'observation.json')['script_sha']
  me=dict(pid=os.getpid(),ticks=int(Path('/proc/self/stat').read_text().split()[21]),at=now(),role='motion024_once',dispatch=rid)
  exclusive(h/'waiter.json',me)
  wait_idle();archive()
  if not free():wait_idle()
  assert free()and read(fs)['reviewed']==159 and not list((D/'pending').glob('*.json'))and not read(pr)['current_trial']
  assert sha(runner)=='846ac481a992b5607d6b480e2578314990aca36aa638d32e15e20faf89a24e9f'
  print(now(),'handoff to original controller',flush=True)
  os.execv(sys.executable,[sys.executable,'-Bu',str(runner),'--resume'])
if __name__=='__main__':main()
