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
D=C/'formal-241'; h=D/'reconcile-wrist026'
sid='wrist-026';rid='wrist-026-1797793179298043729';name='D2-formal-wrist-v219a-opt12-cycles-r26'
t=B/name;pending=D/'pending'/(rid+'.json');inc=D/'incident-1797793328263760178.json'
job=Q/'jobs'/(name+'.json');rcp=Q/'runs'/(name+'.json')
startfile=t/'formal-start.json';release=t/'exp_a/scene-release.json'
pr=P/'state.json';fs=C/'正式状态.json';engine=D/'wrist219/engine.py';runner=D/'resume_fixed_cpu01.py'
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
 assert sha(pending)=='8b4d39fea4d02636d973ebdec2dcd82fd63baf5718f0032d4d2c04942c017f48'
 assert sha(engine)=='fd9b097d3045a6814b57f47f3a0aa43005499e6e6c3c537dd392619b03fad111'
 assert sha(D/'wrist.py')==read(pending)['runner_sha']=='58d33fc084e867541bae9680c2e308064201cc98cc3f31b330699c1023d23a41'
 assert sha(runner)=='846ac481a992b5607d6b480e2578314990aca36aa638d32e15e20faf89a24e9f'
 assert sha(inc)=='5fe3466d7b276662f38aa6dd005542e4f4dc18fb63bb382693b4d44535603061'
 assert read(inc)['frames'][-3:]==[['engine.py',61],['review219.py',65],['review219.py',50]]and read(inc)['kind']=='AssertionError'
 assert sha(rcp)=='4365135f57dfedc01643a00e6fc51168fb92353eb0df7356e3c841d8eb382c39'
 assert sha(t/'measurement.json')=='83a2f45aacf6995b343373384b9d7c6c6bbdb5b37d32bbc71c3b7deb3fc970a7'
 f=read(fs);o=read(R/'owner.json');ticket=read(pending);rec=read(rcp);rel=read(release);start=read(startfile)
 assert f['reviewed']==280 and f['failed']==37 and f['slot']==sid and f['dispatch']==ticket['id']==rid
 assert o['pid']==ticket['owner']==rec['pid']==f['owner']==241402 and o['ticks']==f['ticks']==20716247
 assert rec['runner_pid']==241403 and rec['returncode']==1 and not rec['passed'] and rec['phase']=='needs_review'
 assert rec['directory']==name and rec['formal'] and rec['design']=='E' and rec['group_round']==26
 assert rel['guest_released'] and rel['scene_released'] and rel['retired_scene']==start['scene']==rel['original_scene']
 assert rel['guest_pid']==start['guest_pid']==read(t/'qemu-identity.json')['pid']==241506
 assert read(t/'private-runtime.json')['pid']==241435
 assert not any(Path('/proc',str(i)).exists()for i in (241402,241506,241435,241403))
 assert not (t/'result.json').exists() and not (t/'v219a-reviewed.json').exists()

def inspect026():
 guard();assert free()
 st=read(pr);a=st['serial219'];r=read(job);v=read(t/'measurement.json');raw=read(t/'wrist-raw.json')
 assert st['status']=='serial219_audit_pending' and a['phase']=='audit_pending' and a['dispatch']==rid and a['running']==st['current_trial']==None and a['last']==name and a['owner']==241402
 assert sha(pr)=='50bdee48b8685ccb4c021575e46f7cdc12d87bdf36170b509b78f65bc0eccfed'
 assert len(a['records'])==25 and r==read(R/'typed219/wrist.json')['runs'][25] and r['directory']==name
 assert v['original']==raw and not v['passed'] and [k for k,h in v['checks'].items()if not h]==['calls','loads'] and not v['clock']['requires_review']
 assert v['kernel']==read(C/'已锁版.json')['kernel']==read(startfile)['kernel']==read(t/'kernel-transition.json')['observed']
 assert read(startfile)['resources']==read(C/'已锁版.json')['resources']==dict(vcpu=2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert read(t/'qemu-identity.json')['vcpu_handles']==['0','1'] and read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
 ex=raw['debug_id'];assert ex=='debug-9d7b7d72-cf77-41c3-a6c3-e2c6c25a50dd' and ex not in {i['execution'] for i in a['records']}
 evt=read(t/'wrist-events.json');cmd=ex+':command';b,e=evt['begin_ns'],evt['end_ns']
 assert raw['physical_success'] and raw['ability_status']==evt['terminal']['status']=='succeeded' and evt['terminal']['command_id']==cmd
 traj=[json.loads(x)for x in(t/'round-26.jsonl').read_text().splitlines()]
 assert len(traj)==v['clock']['samples']==86 and all(y['generation']==raw['generation'] and y['instance_id']==raw['instance_id']==read(startfile)['scene'] and not y['left_contact'] and not y['right_contact'] for y in traj)
 assert all(y['t_ns']>=x['t_ns']for x,y in zip(traj,traj[1:]))
 angles=[q['joints']['left_arm_joint7']for q in traj];assert raw['requested_offset_rad']==-.03 and max(angles)-min(angles)>=.026 and abs(angles[-1])<.002 and raw['other_joint_max_abs_rad']<.002
 assert max(math.dist(x['base_pos'],traj[0]['base_pos'])for x in traj)<=.001
 before=evt['before'];after=read(t/'wrist-after.json');stream=after['streams']
 delta={k:after['counters'][k]-x for k,x in before.items()if k.startswith(('jobs_','sc_pf_','smp_ai_','smp_sensor_'))or k in v['counts']}
 assert all(delta[k]==x for k,x in v['counts'].items())and delta['accel_worker_grants']==delta['accel_worker_finishes']==576
 assert all(before[k]==after['counters'][k]for k in ('buffer_closing_bytes','buffer_used_sensor','buffer_objects','registered','accel_used_slots','sc_pf_errors','smp_sensor_failures','smp_ai_failed'))
 calls=[json.loads(x)for x in(t/'host-command-receipts.jsonl').read_text().splitlines()]
 assert len(calls)==2 and [q['command']for q in calls if b<=q['received_ns']<=e]==[cmd]
 g,=stream['gate'];task,=stream['accel'];fb,=stream['feedback']
 assert g['mode']=='kernel'and g['allowed'] and g['buffer_released'] and g['reference']==cmd==fb['command']==task['command_id']
 assert task['reaped']and task['terminal']==3 and task['callback_cpu_ns']>0 and 0<=g['age_upper_ns']<=1500000000
 periods=v['calls'][0]['periods'];assert periods['verified'] and periods['executed']==len(fb['samples'])==delta['jobs_completed']==delta['jobs_cpu_caliber']==3
 assert all(read(t/('background-'+k)/'end.json')['released'] for k in ('cpu','buffer','planning'))
 assert read(t/'background-browser/end.json')['closed'] and read(t/'background-browser/host-power-event.json')['uninterrupted']
 assert v['common']['samples']==dict(buffer=3,planning=27,cpu=7,browser=7) and not v['common']['verified']
 probe=read(D/'wrist026-exit-timing.json')
 assert probe['dispatch']==rid and any(not row['qemu']and not row['runtime']and not row['runner']and not row['receipt']for _,row in probe['events'])
 c,=v['calls'];assert c['api_verified'] and not c['verified'] and not c['load']['verified']
 assert [n for n,x in c['load']['samplers'].items()if not x['owner_stable']]==['browser']and all(x['bracketed'] for x in c['load']['samplers'].values())
 browser=t/'background-browser'
 rows=[json.loads(y)for y in (browser/'samples.jsonl').read_text().splitlines()]
 assert len(rows)==22 and all(x['ok']and x['sample']['errors']==dict(status_TypeError=1)for x in [read(browser/'start.json'),*rows,read(browser/'end.json')])
 assert read(browser/'end.json')['closed']and read(browser/'end.json')['process_exit']==0
 assert rows[13]['sample']['status']==26 and rows[19]['sample']['status']==33 and rows[19]['sample']['streamBytes']==20910618
 assert sha(R/'typed219/review219.py')==sha(D/'wrist219/review219.py')=='5e1b8fe2d028d04a7290e14ca09f83756e46a9972099a072b54d83f637a29e44'
 keep=[D/'wrist026-exit-timing.json',R/'typed219/review219.py',browser/'start.json',browser/'end.json',job,rcp,startfile,release,inc,t/'measurement.json',t/'wrist-raw.json',t/'wrist-events.json',t/'wrist-before.json',t/'wrist-after.json',t/'round-26.jsonl',t/'host-command-receipts.jsonl',t/'qemu-identity.json',t/'kernel-transition.json',R/'typed219'/(name+'.log'),R/'typed219'/(name+'.start.json'),t/'physics.log']+[t/('background-'+k)/'samples.jsonl'for k in v['common']['samples']]
 return dict(directory=name,execution=ex,terminal=raw['ability_status'],checks=v['checks'],common=v['common'],samples=len(traj),end_angle=angles[-1],gate_age_ms=g['age_upper_ns']/1e6,delta=delta,periods=periods,release=read(release),incident=read(inc),evidence={str(p):sha(p)for p in keep},failure_details='Preserve calls and loads failures. Browser status_TypeError cumulative count 1 from start, only 3 buffer observations. Cleanup passed.')

def exclusive(p,o):
 with p.open('x')as fp:json.dump(o,fp,ensure_ascii=False,indent=2)
def prepared():
 original=engine.read_text()
 assert sha(engine)=='fd9b097d3045a6814b57f47f3a0aa43005499e6e6c3c537dd392619b03fad111'
 check=original[original.index("  start=read(t/'formal-start.json')"):original.index('  put(proof,audit)')]
 assert 'Popen' not in check and 'review219.py'in check and 'assert boot' in check
 check=check.replace("summary=runpy.run_path(str(F/'review219.py'))['review'](r)","summary=manual_failure_only(r,True)")
 check=compile(__import__('textwrap').dedent(check),str(engine)+'[51:68]','exec')
 return check
def manual_failure_only(row,archive):
 # Preserve every original condition except the failure classifier, which had only handled loads alone.
 assert row==read(job) and read(t/'measurement.json')['passed']is False
 m0=runpy.run_path(str(R/'typed219/review219.py'))
 source=(R/'typed219/review219.py').read_text()
 strict="assert [k for k,v in r['checks'].items()if not v]==['loads'] and not r['common']['verified'] and not r['clock']['requires_review']"
 assert source.count(strict)==1
 check=source[source.index('def wrist(row):'):source.index('def review(row,archive=False):')]
 check=check.replace(strict,strict.replace("['loads']","['calls','loads']"))
 check=check.replace('S4 common window below requirement','S4: persistent browser status_TypeError in call witnesses and buffer below four samples')
 exec(compile(check,'wrist026-failure-only','exec'),m0)
 v=read(t/'measurement.json');c,=v['calls']
 tools=runpy.run_path(str(D/'wrist_report236.py'))
 streams=tools['pressure_streams'](t)
 from native_s4_route_block import call_pressure_windows
 assert call_pressure_windows([c],streams)==[c['load']]
 assert tools['common_activity'](dict(execution_id=t.name,skill_name='MoveToPosture',submit_monotonic_ns=c['begin_ns'],terminal_observed_monotonic_ns=c['end_ns']),streams)['samples']==v['common']['samples']
 res=m0['wrist'](row)
 assert res['passed'] is False and read(rcp)['returncode']==1 and not (t/'result.json').exists()
 res.update(failed_checks=['calls','loads'],browser=c['load']['samplers']['browser'],archive_note='Failure only. Original audit halted at review219.py:50. Same ticket and raw data.')
 if archive:m0['persist'](t/'result.json',res)
 return res
def snapshot():
 with (R/'owner.lock').open('a')as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  detail=inspect026();prepared()
  if h.exists():
   assert read(h/'offline.json')==detail and sha(h/'state.json')==sha(pr) and sha(h/pending.name)==sha(pending)
  else:
   h.mkdir(mode=0o700)
   for p in [fs,pr,D/'coverage.json',D/'failure-review.json',inc,pending,R/'owner.json']:shutil.copy2(p,h/p.name)
   exclusive(h/'offline.json',detail)
   exclusive(h/'observation.json',dict(at=now(),qemu=qemus(),guest_released=True,experiment_processes_alive=False,previous_owner=read(R/'owner.json'),script_sha=sha(__file__)))
  f=read(fs)
  if f['phase']=='running':
   f.update(phase='reconcile',updated=now(),reason='wrist-026 released, pending manual failure-only review of calls and loads',previous_owner=f['owner'])
   save(fs,f)
  print(now(),'pending after release',detail['execution'],qemus(),flush=True)
def free():
 return not qemus()and not (Q/'priority.active').exists()
def archive():
 guard();assert free() and inspect026()==read(h/'offline.json')and sha(h/'state.json')==sha(pr)
 assert sha(__file__)==read(h/'observation.json')['script_sha']
 ctl=runpy.run_path(str(runner));matrix=ctl['matrix']();seal=read(C/'已锁版.json');key=ctl['canonical'](seal)
 assert matrix==read(D/'matrix.json')and key==read(pending)['seal']and ctl['canonical'](matrix)==seal['matrix']
 mo=runpy.run_path(str(D/'wrist.py'))
 slot,=[x for x in matrix['slots'] if x['id']==sid]
 control=slot['control']; assert slot['refs']==[[32,26,control]]and slot['n']==26
 summary,done=ctl['coverage'](matrix,key);assert summary['reviewed']==280 and summary['failed']==37 and ctl['choose'](matrix,done)==(slot,D/'wrist.py')
 assert read(fs)['phase']=='reconcile'
 assert not ctl['M']['alive'](*ctl['M']['load']()['prior']) and not ctl['M']['alive'](241402,20716247)
 assert sha(ctl['ELF'])==seal['kernel']and all(sha(k)==v for k,v in seal['evidence'].items())
 r=read(job);trial=Path('/tmp')/('eos-'+name[3:]);reg=read(D/'wrist219/wrist.json')
 files,registered=mo['transform'](read(D/'wrist219/stamp.json')['stamp'])
 assert registered==reg and all(sha(k)==sha(D/'wrist219'/k.name)for k in files)
 assert read(R/'typed219/wrist.json')==reg and reg['runs'][25]==r
 old,_,seed=mo['origin']['validate']('wrist',26,control)
 assert all(old[k]==r[k]for k in old.keys()-{'kernel','directory','registered','vcpu','source_sha256','clock','clock_sha'})
 assert all(r['source_sha256'][k]==v for k,v in old['source_sha256'].items() if k!=old['clock']) and r['vcpu']==2 and r['clock_sha']==sha(r['clock'])
 assert all(sha(p)==v for p,v in r['source_sha256'].items())and sha(seed['image'])==r['seed_image']
 assert sha(trial/'starryos.elf')==r['kernel']==seal['kernel']and sha(trial/'seed.img')==r['seed_image']
 sys.path[:0]=[str(S.resolve()),str(W.resolve()),str(mo['H'].resolve())]
 eng=runpy.run_path(str(engine));base=eng['base'];ticket=read(pending)
 for j,record in enumerate(read(pr)['serial219']['records'],1):
  prev=done['wrist-%03d'%j]
  assert record['n']==j and prev['directory']==record['directory']==reg['runs'][j-1]['directory']and prev['seal']==key
  assert sha(record['review'])==record['digest']
 check=prepared()
 assert manual_failure_only(r,False)['passed'] is False
 assert not (t/'result.json').exists() and not (t/'original-audit.json').exists()
 if sys.argv[1:]==['--verify']:
  print('original unchanged, ready for audit',name,flush=True);return
 with (R/'owner.lock').open('a')as lk:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  s=read(pr);assert s==read(h/'state.json') and s['serial219']['phase']=='audit_pending' and s['current_trial'] is None
  with contextlib.ExitStack()as scope:
   u,st=base['locked'](scope)
   guard();assert st==s and free() and not list(u['fm'].qemu_pids())and u['priority'].inherited_slot()==os.getpid()
   ledger=st['serial219']
   env=dict(eng,manual_failure_only=manual_failure_only,stage='wrist',slot=control,n=26,name=name,t=t,trial=trial,job=job,rcp=rcp,r=r,u=u,st=st,ledger=ledger,ticket=ticket)
   exec(check,env)
   audit=env['audit'];proof=env['proof'];ex=env['ex']
   assert audit['passed'] is False and audit['verified']and audit['case']==32 and audit['round']==26 and ex==read(h/'offline.json')['execution']
   assert proof==t/'v219a-reviewed.json' and not proof.exists() and (t/'result.json').exists()
   assert free()and st==read(pr)and read(pending)==ticket and read(job)==r
   start=read(startfile);live=read(t/'exp_a/measured-vcpus.json');q=read(t/'qemu-identity.json')
   assert start['guest_pid']==q['pid']==live['pid']and read(t/'exp_a/boot-evidence.json')['guest_cpu']==2
   assert all(q[k]==live[k] for k in ('vcpu_handles','boot_id','seed_drive','launch_flags','kvm_vm_open','kvm_device_open'))
   eng['put'](proof,audit)
   files=[R/'typed219/wrist.json',proof,t/'measurement.json',t/'result.json',startfile,t/'qemu-identity.json',t/'kernel-transition.json',release,t/'exp_a/measured-vcpus.json',t/'round-26.jsonl',t/'wrist-raw.json',t/'wrist-events.json',t/'wrist-before.json',t/'wrist-after.json',t/'host-command-receipts.jsonl',job,rcp,inc,h/'offline.json',h/'observation.json',Path(__file__)]
   res=dict(formal=True,released=True,verified=True,seal=key,slot=sid,kernel=seal['kernel'],resources=seal['resources'],directory=name,dispatch=rid,evidence={str(p):sha(p)for p in files},results=[[32,26,audit['passed']]],failure_archive='calls and loads failed, no change to physical or strict outcome')
   ctl['reviewed'](matrix,slot,res,key)
   assert res['directory']not in {x['directory']for x in done.values()}and free() and st==read(pr)
   assert ctl['choose'](matrix,dict(done,**{sid:res}))[0]['id']=='wrist-027'
   ledger['records'].append(dict(stage='wrist',slot=control,n=26,passed=audit['passed'],directory=name,execution=ex,review=str(proof),digest=sha(proof)))
   ledger.update(phase='reviewed');st.update(status='serial219_reviewed',updated=now())
   u['atomic'](pr,st);ctl['exclusive'](D/'accepted'/(sid+'.json'),res)
   assert read(pending)==ticket
   pending.rename(D/'tickets'/pending.name)
   stats,done=ctl['coverage'](matrix,key);assert stats['reviewed']==281 and stats['passed']==243 and stats['failed']==38
   ctl['record']('failure_retained',stats,slot=sid)
   print(now(),'original audit complete',ex,flush=True)

if __name__=='__main__':
 assert __debug__ and sys.argv[1:]in (['--snapshot'],['--verify'],['--retain-once'])
 if sys.argv[1:]==['--snapshot']:snapshot()
 else:archive()
