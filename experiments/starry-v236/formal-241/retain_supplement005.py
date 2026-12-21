"""Archive and review the one original submitted supplement, with original failed exit and all evidence intact."""
import sys,fcntl,contextlib,shutil,runpy
from pathlib import Path
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D))
from s4_failure_coverage import *
ctl=runpy.run_path(str(D/'resume_s4_reviewed.py'))
sid='abilities-s4-005';rid=sid+'-1797801673298415039';p=D/'blocks217/supplement.json';job=read(p)
t=B/job['directory'];statepath=P/'state.json';fs=C/'正式状态.json';rev=D/'failure-review.json'
h=D/('reconcile-'+sid);pending=D/'pending'/(rid+'.json');inc=D/'incident-1797802199817506945.json';end=t/'priority-verdict.json'
specpins=['e8ae458a6a14361dface7095a69105b5c5d8cada4314e1207bac54c281501cf2','647cd222e14961050a33ed2bab90ee563df0f215b8fcd1cc501a868582daacac','85d51f7ba69032d39d71258038048a3b66a3e05aab8d65a25c78d37565038a1b','9605a6d9fa4f92b407789e9f3c8f09e15ca8567df5282a67721f193fa82917a7','0c1fa5f20edd6de5bb9ab9a5adc45c877c18dfb5856f2fba0c9e1c8f4ad8bae6','d5c19895f64fd0a0f4dab70fc1dfb7cdb15ff194701e4ae82af4e7b2b027bbe4','b4bfa230d0d8d2dcf2f5bf77dd85c509df485c27d36b6e34eb24abf718de0aee']
post='debug-948d8227-3977-4eb7-8a08-d5bd783e825c'
loc='debug-87db4306-4e8c-4b9d-86de-545a27130cde'
cand='debug-d31675bc-ff4a-476c-a551-b2da773823cc'
def main(save_receipt=False):
 assert __debug__ and ctl['clock']()<dt.datetime(2026,12,21,20)
 assert not (C/'PAUSE').exists()and not(D/'PAUSE').exists()
 assert sha(D/'resume_s4_reviewed.py')=='44cdd595022624cb13deef2df98cbb3dff3a0055ff5320be7659c247690a28b5'
 assert sha(D/'s4_failure_coverage.py')=='a4de568b745542b2ccee661ba77d8e75fa41714a8f6f7b4f17b49a2b4779da6a'
 assert sha(D/'ability_s4_supp236.py')=='addf89d12394288ca24ec1acd235b3070561ec8007e708318ce4a235a78c6adf'
 with (R/'owner.lock').open('a')as lk,contextlib.ExitStack()as scope:
  fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  u,state=runpy.run_path(str(R/'pair.py'))['locked'](scope)
  def guard():
   assert not list(u['fm'].qemu_pids())and not state['current_trial']and not(Q/'priority.active').exists()
   assert list((D/'pending').glob('*.json'))==[pending] and not list(R.glob('nl*/pending.json'))and not list((R/'pending').glob('*.json')) and not list((C/'stops-239').glob('*.pending.json'))
   assert [sha(x)for x in [pending,inc,statepath,t/'measurement.json',end,rev,p]]==specpins
   assert not M['alive'](*M['load']()['prior'])and not M['alive'](252211,21565303)
   assert not any(Path('/proc',str(pid)).exists()for pid in [252211,252324,read(t/'private-runtime.json')['pid']])
  guard()
  a=matrix();seal=read(C/'已锁版.json');key=canonical(seal);ticket=read(pending);owner=read(R/'owner.json');f=read(fs);ledger=state['blocks217']
  assert a==read(D/'matrix.json') and canonical(a)==seal['matrix']and sha(ELF)==K2==seal['kernel']and all(sha(k)==v for k,v in seal['evidence'].items())
  assert f['phase']=='running'and f['owner']==ticket['owner']==owner['pid']==252211 and owner['ticks']==f['ticks']==21565303
  assert f['dispatch']==rid==ticket['id']==ledger['dispatch'] and ticket['slot']==f['slot']==sid and ticket['seal']==key
  assert read(inc)['kind']=='AssertionError'and read(inc)['frames'][-2:]==[['grouped.py',196],['engine.py',111]]
  assert ledger['phase']=='audit_pending' and len(ledger['records'])==len(ledger['parents'])==4 and not ledger['running']
  assert state['status']=='blocks217_audit_pending'and ledger['last']==read(end)==read(D/'blocks217'/(t.name+'.end.json'))
  assert read(end)['returncode']==1 and read(end)['released']and read(end)['directory']==t.name
  stats,done=retained_coverage(a,key);slot,runner=ctl['choose'](a,done)
  assert stats==read(D/'coverage.json') and stats['reviewed']==615 and stats['passed']==561 and stats['failed']==54
  assert runner==D/'grouped.py' and ticket['runner_sha']==sha(runner) and str(runner)==ticket['runner']
  assert slot['id']==sid and slot['n']==5 and slot['control']==job['reference_trial']and t.name==slot['control'].replace('-opt12-','-v217a-opt12-')
  assert len(slot['refs'])==90 and job==read(Q/'jobs'/(t.name+'.json')) and job['formal']and job['calls']==30
  old=read(rev);assert set(old)=={k for k,q in done.items()if any(not v[2]for v in q['results'])}
  assert all(v['receipt']==canonical(done[k]) and v['analysis']and v['safe_to_continue']is True for k,v in old.items())
  assert sha(W/'formal-matrix.json')==M['load']()['matrix']
  assert all(not v.exists()for v in [h,D/'accepted'/(sid+'.json'),D/'tickets'/pending.name,t/'parent-v217a.json',t/'v217a-reviewed.json'])
  assert sha(Path('/tmp')/('eos-'+t.name[3:])/'starryos.elf')==K2==read(t/'kernel-transition.json')['observed']
  start=read(t/'formal-start.json');rel=read(t/'exp_a/scene-release.json');meas=read(t/'exp_a/measured-vcpus.json');hw=read(t/'qemu-identity.json')
  assert start['kernel']==K2==job['kernel'] and start['gate']=='kernel' and start['resources']==RES and start['load']=='S4'
  assert start['guest_pid']==rel['guest_pid']==meas['pid']==252324 and rel['scene_released']and rel['guest_released']and rel['retired_scene']==start['scene']
  assert meas['vcpu_handles']==['0','1']and all(meas[k]==hw[k]for k in ('pid','boot_id','vcpu_handles','launch_flags','seed_drive','kvm_vm_open','kvm_device_open'))
  assert read(t/'seed-storage.json')['top_sha256']==job['seed_image']
  sys.path[:0]=[str(S.resolve()),str(W.resolve())]
  import bind_fixed_v92,replay_supp217 as supp
  boot=bind_fixed_v92.boot(t);power=runpy.run_path(str(M['J']/'register.py'))['power110'](t)
  assert boot['verified']and not power['count']and sha(S/'replay_supp217.py')==sha(D/'blocks217/replay_supp217.py')=='4003946ff25cde5b25f1aa40cf820e0a13473170c3a8324c1ef309980bf67851'
  hist=supp.historical(W.resolve(),(Q/'reviews'/supp.PROTOCOL).resolve());report,items=supp.replay(W.resolve(),t.resolve(),job,hist)
  assert report['clean_clock']and len(items)==len({v['invocation']for v in items})==90
  z=read(t/'measurement.json');assert not z['passed']and not z.get('error')and all(v for k,v in z['checks'].items()if k!='all_rounds')
  assert len(z['rounds'])==30 and len(z['calls'])==120 and z['physical_commands']==90 and z['trajectory_samples']==8289
  assert z['counts']['accel_worker_grants']==z['counts']['accel_worker_finishes']==z['counts']['accel_terminal']==10276
  bad=[c for c in z['calls']if not c['load']['verified']]
  assert [(x['index'],x['task'],x['invocation'])for x in bad]==[(2,'MoveToPosture',post),(14,'LocateObject',loc)]
  for c,missing in zip(bad,['planning','buffer']):
   assert all(v['bracketed']and v['owner_stable']and (v['inside']==0)==(k==missing)for k,v in c['load']['samplers'].items())
  assert z['rounds'][13]['source']['locate_invocation']==loc
  assert [(v['group_round'],v['case'],v['invocation'],v['source_window'])for v in items if not v['passed']]==[(2,'MoveToPosture',post,True),(14,'GenerateCandidates',cand,False)]
  assert all(v['formal']and v['api_status']=='succeeded'and v['submitted']and v['functional_verified']and v['block_verified']and v['scene_released']and v['framework_task']for v in items)
  xref={(v['case'],v['group_round']):v for v in items};rows=[];results=[]
  for i,j,_ in slot['refs']:
   c=a['cells'][i]['case'];x=xref[c,j];assert x['directory']==t.name and x['kernel']==K2 and x['resources']==RES
   rows.append(dict(index=i,ordinal=j,case=c,invocation=x['invocation'],framework=x['framework_task'],passed=x['passed'],elapsed_s=x['elapsed_s'],terminal=sha(t/x['terminal_file']),submission=sha(t/x['submission_file'])))
   results.append([i,j,x['passed']])
  assert [v[:2]for v in results if not v[2]]==[[21,14],[22,2]]
  ids=[x['invocation']for x in rows];assert not set(ids).intersection(v for rec in ledger['records']for v in rec['invocations'])
  print('proof',now(),len(ids),len(z['calls']),[q[:2]for q in results if not q[2]],'clock',report['clean_clock'],'power',power['count'],'boot',boot['verified'],flush=True)
  guard();assert read(statepath)==state and read(fs)==f and read(pending)==ticket
  if not save_receipt:return
  h.mkdir(mode=0o700)
  for path in [fs,statepath,D/'coverage.json',rev,inc,pending,R/'owner.json',end,t/'measurement.json',p]:shutil.copy2(path,h/path.name)
  detail=h/'offline.json';exclusive(detail,dict(at=now(),calls=items,failed_windows=bad,summary=report,owner=owner,script=sha(__file__)))
  par=t/'parent-v217a.json';child=t/'v217a-reviewed.json'
  exclusive(par,dict(parent=t.name,boot=boot,kernel=K2,image=job['seed_image'],release=sha(t/'exp_a/scene-release.json'),power=power,verdict=read(end),data=dict(report=report,rows=rows),failed_retained=True,offline=str(detail)))
  exclusive(child,dict(directory=t.name,slot=slot['control'],parent=t.name,parent_proof=sha(par),rows=rows,kernel=K2,actual_image=job['seed_image'],passed=False,failed_retained=True))
  files=[par,child,p,inc,detail,h/pending.name,end,Q/'jobs'/(t.name+'.json'),S/'replay_supp217.py',D/'blocks217/abilities_supp217.py']
  files+=[t/n for n in ['formal-start.json','qemu-identity.json','exp_a/scene-release.json','exp_a/measured-vcpus.json','exp_a/boot-evidence.json','kernel-transition.json','seed-storage.json','measurement.json','trajectory.jsonl','navigation-trajectory.jsonl','host-command-receipts.jsonl','source-request.json','source-navigation.json','before-load.json','supplement-start.json','supplement-after.json']]
  files.extend(pth for pat in ['supplement-??/*.json','background-*/samples.jsonl','background-*/end.json']for pth in t.glob(pat))
  q=dict(formal=True,released=True,verified=True,seal=key,slot=sid,kernel=K2,resources=RES,directory=t.name,dispatch=rid,evidence={str(path):sha(path)for path in files},results=results,parent_returncode=1,block_passed=False,failed_refs=[[21,14],[22,2]])
  reviewed(a,slot,q,key)
  assert ctl['choose'](a,dict(done,**{sid:q}))==(None,None)
  guard();assert read(statepath)==state and read(fs)==f and read(pending)==ticket
  ledger['records'].append(dict(stage=slot['stage'],n=5,slot=slot['control'],directory=t.name,invocations=ids,digest=sha(child),results=results))
  ledger['parents'][t.name]=sha(par);ledger['phase']='failed_retained';state.update(status='blocks217_failed_retained',updated=now())
  u['atomic'](statepath,state);exclusive(D/'accepted'/(sid+'.json'),q);pending.rename(D/'tickets'/pending.name)
  updated=totals(a,dict(done,**{sid:q}));assert updated['reviewed']==705 and updated['passed']==649 and updated['failed']==56 and updated['remaining']==0
  ctl['record']('failure_retained',updated,slot=sid)
  print('archived',canonical(q),sha(statepath),sha(detail))
if __name__=='__main__':
 assert __debug__ and sys.argv[1:]==['--retain-005']
 main(True)
