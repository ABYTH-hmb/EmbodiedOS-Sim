"""Separate, fail-closed accounting for a reviewed loaded emergency stop distance failure."""
from pathlib import Path
import os,runpy,contextlib,shutil,json
R=Path(__file__).resolve().parent;P=R.parent;W=P.parent;B=W.parent;X=R/'loaded142';D=P/'loaded-v134a'
L=P/'deadline-v134a-prep';E=P/'deadline-v133a-prep'
m=runpy.run_path(str(R/'relay.py'));read=m['read'];sha=m['sha'];z=m['load']();put=m['put']
def validate(i,r):
 assert __debug__ and i>0 and r['formal']and r['group_round']==i
 assert not r['accepted134']and not r['passed']and not r['strict']
 assert r['paired']and r['mechanism77']and r['rate']['consistent']
 assert 0<=r['peak_after_hold_mm']<5 and 0<=r['hold_mm']<5<=r['stop_mm']
 assert r['both']==r['carry_n']>0 and min(r['min_lift_mm'],r['final_lift_mm'])>0
 p=B/r['directory'];q=read(p/'result.json')
 assert all(q[k]for k in ('injected','hold_confirmed','stop_verified','hold_drift_pass','trigger_verified','session_verified','atomic_verified'))
 assert q['final_status']==r['final_status']=='stopped'and not q['strict_request_pass']
 assert [k for k,v in q['checks'].items()if not v]==['request_limit']
 assert runpy.run_path(str(R/'loaded_check140.py'))['inspect']()[i]==r
 assert q['execution']==r['execution']==r['executions'][-1]and q['request_to_effect_ms']==r['effect_ms']
 assert q['counts']['accel_worker_grants']==q['counts']['accel_worker_finishes']>0 and q['counts']['jobs_completed']>0
 return dict(formal=True,passed=False,ordinal=i,execution=r['execution'],distance=r['stop_mm'],peak=r['peak_after_hold_mm'],result=r['result'],review=r['review'],digest=sha(D/('confirmed-%02d.json'%i)))
def closed(i,r):
 doc=read(X/('loss-%02d.json'%i))
 assert doc['observation'] and doc['facts']==validate(i,r)
 return True
def archive(i,digest,analysis):
 assert __debug__ and 1<=i<=10 and analysis;os.umask(0o077)
 with contextlib.ExitStack()as g:
  u=runpy.run_path(str(L/'one.py'))
  for lock in [R/'owner.lock',P/'deadline-v132a/owner.lock',E/'pipeline.lock',E/'owner.lock',L/'owner.lock']:u['locked'](g,lock)
  v=runpy.run_path(str(P/'parallel-runner-v98.py'));v['lease98'](g)
  st=v['st'];o=st['loaded134'];owner=read(R/'owner.json')
  assert read(R/'status.json')['phase']=='needs_codex'and not m['alive'](owner['pid'],owner['ticks'])
  assert not m['alive'](*z['prior'])and not list((R/'pending').glob('*.json'))and not m['tickets'](z)
  assert st==read(P/'state.json')and not st['current_trial']and st['status']=='loaded134_failed_retained'
  assert o['phase']=='failed_retained'and len(o['records'])==i+1
  tail=m['tail'](L/'events.jsonl');assert tail['phase']=='halted'and tail['ordinal']==i and tail['code']==2
  assert sha(o['order'])==o['order_sha']==sha(D/'registration.json')=='ceda0461266e3051d851753cc16eb562783bc4e91de3754b19e736e42a2011fe'
  assert all(sha(k)==val for k,val in read(R/'stop138/schedule.json')['affected'].items())
  u['verify_inputs']();u['ready'](st);order=read(o['order']);rows=order['qualification']+order['runs']
  used=u['previous'](st)
  for n,e in enumerate(o['records']):
   if e['accepted134']:u['check_record'](rows[n],e,n,used)
   else:
    if n<i:closed(n,e)
    assert not used.intersection(e['executions']);used.update(e['executions'])
  r=o['records'][i];facts=validate(i,r);assert facts['digest']==digest
  d=runpy.run_path(str(L/'loaded_driver_v134.py'))
  assert d['inspect134'](rows[i])==r and not list(v['fm'].qemu_pids())
  for row in rows[i+1:]:
   paths=d['paths'](row)
   assert not any(p.exists()for p in (*paths,paths[2].with_suffix('.log'),Path('/tmp')/('eos-'+row['directory'][3:])))
  arc=X/('incident-%02d'%i);arc.mkdir(mode=0o700)
  for k in [P/'state.json',R/'owner.json',R/'status.json',L/'events.jsonl',D/('confirmed-%02d.json'%i)]:
   shutil.copyfile(k,arc/k.name);assert sha(arc/k.name)==sha(k)
  put(X/('loss-%02d.json'%i),dict(facts=facts,observation=analysis,time=m['now']()))
  assert closed(i,r)and st==read(P/'state.json')
  o.update(phase='loss_reviewed'if i<10 else 'complete_pending',failed_ordinals=[n for n,e in enumerate(o['records'])if not e['accepted134']])
  st.update(status='loaded134_'+o['phase'],updated=m['now']())
  v['atomic'](P/'state.json',st)
  print('loss retained',i,r['stop_mm'],r['peak_after_hold_mm'],r['carry_n'],o['phase'])
