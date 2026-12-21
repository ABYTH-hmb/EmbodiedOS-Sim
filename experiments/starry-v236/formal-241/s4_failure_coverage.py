"""Verify fully submitted S4 blocks whose parent returned failure. Never convert an exit to success."""
from pathlib import Path
import runpy,sys
D=Path(__file__).resolve().parent
H=runpy.run_path(str(D/'matrix.py'))
globals().update({k:v for k,v in H.items() if not k.startswith('_')})
def retained(a,t,q,seal):
 assert __debug__ and sha(D/'matrix.py')=='3b83351ac1112756279aa19cd054787ae49412ad67a89caf16c9b7842525d84f'
 assert t['stage']=='abilities-s4' and 1<=t['n']<=4 and t['id']==q['slot']
 assert q['retained_block_failure'] is True and q['parent_returncode']==1 and q['block_passed'] is False
 assert q['seal']==seal and q['formal']is True and q['verified']is True and q['released']is True and q['kernel']==K2 and q['resources']==RES
 assert all(sha(k)==v for k,v in q['evidence'].items())
 assert q['directory']==t['control'].replace('-opt12-','-v217a-opt12-') and q['directory'].startswith('D2-formal-') and Path(q['directory']).name==q['directory']
 r=B/q['parent'];c=B/q['directory'];assert r.name==q['parent'] and r.name.startswith('D2-formal-s4-')
 order=W/'serial-v217a-block-order.json';spec,=[v for v in read(order)['runs']if v['directory']==c.name]
 assert spec==read(c/'registered.json') and spec['parent']==r.name and spec['group']=='Opt1+Opt2'and spec['formal']is True and spec['calls']==30
 start=read(r/'formal-start.json');boot=read(r/'exp_a/boot-evidence.json');hw=read(r/'qemu-identity.json');obs=read(r/'exp_a/measured-vcpus.json')
 assert start['formal']is True and start['ability']==spec['ability'] and start['load']=='S4' and start['gate']=='kernel'and start['delay_ms']==0
 assert start['kernel']==K2==read(r/'kernel-transition.json')['observed']==boot['kernel_sha256']and start['resources']==RES
 assert boot['guest_cpu']==2 and boot['guest_pid']==start['guest_pid']==obs['pid']==hw['pid'] and hw['launch_flags']['-smp']=='2' and hw['vcpu_handles']==['0','1']and hw['kvm_device_open'] and hw['kvm_vm_open']
 assert all(obs[k]==hw[k]for k in ('launch_flags','vcpu_handles','seed_drive','boot_id','kvm_device_open','kvm_vm_open'))
 rel=read(r/'exp_a/scene-release.json');end=read(r/'priority-verdict.json')
 assert rel['guest_released']and rel['scene_released']and rel['guest_pid']==start['guest_pid'] and rel['retired_scene']==start['scene']
 assert end['released']and end['returncode']==1 and end['directory']==r.name
 file,=c.glob('*-block.json');report,=r.glob('*-only-result.json');z=read(file);raw=read(report)
 assert raw['submitted']and raw['calls']==30 and raw['block_directory']==c.name and not raw.get('error') and raw['passed']is False and z['passed']is False
 assert all(z[k]for k in ('formal','api_verified','queue_balanced','drained','browser_closed','stable_physical_trace')) and z['common_block_overlap']['verified']
 assert z['host_motion']==0 and z['max_base_displacement_mm']<=1 and z['background_jobs']>0 and z['ability']==spec['ability'] and z['group']==spec['group']
 assert len(z['calls'])==len(z['call_pressure_windows'])==len(q['results'])==len(t['refs'])==30
 assert sha(S/'register_s4_route.py')=='49a4e51a89c4a78f3603da3fc6de322c03516ba68af627d42a59fc9c3113de8d'
 sys.path[:0]=[str(S.resolve()),str(W.resolve())]
 from register_s4_route import rows_for
 rows=rows_for(r,c,spec,z,True)
 parent=read(r/'parent-v217a.json');child=read(c/'v217a-reviewed.json')
 assert parent['verdict']==end and parent['kernel']==K2 and parent['boot']['verified']and not parent['power']['count']
 assert parent['parent']==r.name and parent['data']['source']==str(file)and parent['data']['digest']==sha(file)
 assert parent['release']==sha(r/'exp_a/scene-release.json') and parent['data']['rows']==child['rows'] and not child['passed']
 assert child['parent_proof']==sha(r/'parent-v217a.json')and child['directory']==c.name and child['slot']==t['control']and child['kernel']==K2
 assert len(rows)==len(child['rows'])==len({x['invocation']for x in rows})==30
 files=[order,r/'formal-start.json',r/'qemu-identity.json',r/'exp_a/scene-release.json',r/'exp_a/measured-vcpus.json',r/'exp_a/boot-evidence.json',r/'priority-verdict.json',r/'parent-v217a.json',r/'kernel-transition.json',r/'seed-storage.json',c/'registered.json',c/'v217a-reviewed.json',c/'trajectory.jsonl',file,report,S/'register_s4_route.py']
 failed=[]
 for n,(ref,result,x,y,w)in enumerate(zip(t['refs'],q['results'],rows,child['rows'],z['call_pressure_windows']),1):
  assert ref[1]==x['group_round']==y['ordinal']==n and result==[ref[0],n,x['passed']]and type(result[2])is bool
  assert x['invocation']==y['invocation']==w['invocation']and x['framework_task']==y['framework']and x['elapsed_s']==y['elapsed_s']
  assert x['submitted'] and x['api_status']=='succeeded'and x['functional_verified']and x['block_verified']and x['scene_released']
  assert x['passed']==y['passed']==w['verified']==all(h['inside']>0 and h['bracketed'] and h.get('owner_stable')for h in w['samplers'].values())
  sub=c/f'submission-{n:02}.json';call=c/f'call-{n:02}.json';files.extend([sub,call])
  assert sha(sub)==y['submission']and sha(call)==y['terminal']and read(call)['response']['debug_id']==x['invocation']
  if not x['passed']:failed.append(n)
 assert failed and failed==q['failed_ordinals'] and all(q['evidence'][str(p)]==sha(p)for p in files)
 return failed
def retained_coverage(a,seal):
 valid={}
 for t in a['slots']:
  p=D/'accepted'/(t['id']+'.json')
  if not p.exists():continue
  q=read(p)
  if q.get('retained_block_failure'):retained(a,t,q,seal)
  else:reviewed(a,t,q,seal)
  valid[t['id']]=q
 assert len(valid)==len(list((D/'accepted').glob('*.json')))
 return totals(a,valid),valid
