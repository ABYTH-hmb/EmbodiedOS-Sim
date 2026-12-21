"""Read-only audit of signed trial files, paired motion and lift in loaded stops."""
from pathlib import Path
import runpy,json,statistics,sys
R=Path(__file__).parent
m=runpy.run_path(str(R/'relay.py'));B=m['B'];P=m['P'];W=P.parent;read=m['read'];sha=m['sha'];z=m['load']()
D=P/'loaded-v134a'
def inspect():
 st=read(P/'state.json');sub=st['loaded134'];order=Path(sub['order']);seen=set()
 assert sha(order)==sub['order_sha']==sha(D/'registration.json')
 plan=read(order);req=plan['qualification']+plan['runs'];assert len(req)==11
 out=[]
 for i,r in enumerate(sub['records']):
  assert r==read(D/('confirmed-%02d.json'%i))
  t=B/r['directory'];p=t/'loaded-stop';res=read(t/'result.json');proof=D/(t.name+'-reviewed.json')
  job=read(W/'ce-validation/jobs'/(t.name+'.json'))
  assert job==req[i]and job['formal']==res['formal']==r['formal']==bool(i)
  assert job['directory']==r['directory'] and sha(t/'result.json')==r['result'] and sha(proof)==r['review']
  assert all(sha(t/k)==v for k,v in read(proof)['files'].items())
  assert res['kernel']==job['kernel']==z['kernel']==read(t/'kernel-transition.json')['observed']==read(t/'exp_a/boot-evidence.json')['kernel_sha256']
  assert job['seed_image']==res['seed_image']==z['image']==read(t/'seed-storage.json')['top_sha256']
  assert job['sample_hz']==30 and job['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
  assert job['slide_limit_mm']==job['motion_threshold_mm']==5
  release=read(t/'exp_a/scene-release.json')
  assert release['scene_released']and release['guest_released']
  ids=[read(p/('step-%d-ack.json'%j))['execution']for j in [1,2,3]]
  assert len(set(ids))==3 and ids==r['executions']==res['executions']and ids[-1]==res['execution']==r['execution']
  assert not seen.intersection(ids);seen.update(ids)
  assert read(p/'preparation.json')==[dict(execution=k,status='completed')for k in ids[:2]]
  assert read(p/'stop-intent.json')['execution']==read(p/'stop-response.json')['execution']==ids[2]
  assert res['injected'] and res['hold_confirmed']and res['stop_verified'] and res['final_status'] in ('stopped','interrupted')
  carry=[json.loads(q)for q in (p/'carry.jsonl').read_text().splitlines()if q.strip()]
  h=read(p/'before.json')['initial_z'];lifts=[(f['tote_pos'][2]-h)*1000 for f in carry]
  assert len(carry)==r['carry_n']and sum(bool(x['left_contact']and x['right_contact'])for x in carry)==r['both']
  assert abs(min(lifts)-r['min_lift_mm'])<1e-6 and abs(lifts[-1]-r['final_lift_mm'])<1e-6
  assert res['request_to_settle_mm']==r['stop_mm']and res['peak_after_hold_mm']==r['peak_after_hold_mm']
  assert r['rate']['consistent'] and r['mechanism77']and r['paired']and r['counts']==res['counts']
  assert r['accepted134']==bool(r['strict']and r['passed']and r['both']==r['carry_n']and min(lifts)>0 and max(r['stop_mm'],r['peak_after_hold_mm'],r['hold_mm'])<5)
  assert r['strict']==bool(res['passed']and all(res['checks'].values())and max(r['stop_mm'],r['peak_after_hold_mm'],r['hold_mm'])<5)
  out.append(r)
 return out
if __name__=='__main__':
 for i,r in enumerate(inspect()):
  print(i,r['formal'],r['accepted134'],*[round(r[q],6)for q in ['stop_mm','peak_after_hold_mm','ack_ms','effect_ms','both','carry_n','min_lift_mm','final_lift_mm']],r['final_status'],r['execution'])
