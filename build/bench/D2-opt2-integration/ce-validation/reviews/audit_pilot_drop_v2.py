from pathlib import Path
import json,datetime,os,subprocess,sys
sys.dont_write_bytecode=True
w=Path('build/bench/D2-opt2-integration');b=w.parent;q=w/'ce-validation';d=Path('scripts/bench');sys.path.insert(0,str(d))
def read(f):return json.loads(f.read_text())if f.is_file()else {}
s=read(q/'state.json');p=b/s['directory'];guest=Path('/tmp')/('eos-'+p.name[3:]);reviews=q/'reviews'
def recs(f):return [json.loads(z)for z in f.read_bytes().splitlines()if z.endswith(b'}')]if f.is_file()else []
def status():
 print(datetime.datetime.now(),s['directory'],s['phase'],read(p/'exp_a/scene-release.json').get("guest_released"))
 for bx in sorted(p.glob("box-??")):
  rd=bx/'transport/round-01'
  a=read(rd/'result.json').get("s3_live_ai",{})
  obs=recs(rd/'active-observations.jsonl')
  print(bx.name,'status',a.get("status"),a.get("e2e_wct_s"),read(bx/'design-qualification.json').get('passed'),(bx/'feedback-window.json').is_file())
  if obs:print([(e["skill_name"],e['status'],e['execution_id'])for e in obs[-1]['subtasks']])
  f=rd/'s3-trajectory.jsonl'
  if f.is_file()and f.stat().st_size:
   with f.open('rb')as h:
    h.seek(max(0,h.seek(0,2)-8192))
    t=[json.loads(l)for l in h.read().splitlines()if l.startswith(b'{"t_ns":')and l.endswith(b'}')][-1]
   print(datetime.datetime.fromtimestamp(f.stat().st_mtime),t['in_hold'],t['left_contact'],t['right_contact'],[round(v,4)for v in t['base_pos']+t['tote_pos']],len([r for r in recs(p/'host-command-receipts.jsonl') if r['generation']==t['generation']]))

from audit_carry_windows import persist,periods
from audit_expiry_trial import audit_box
from audit_trajectory_clock import inspect as trajectory_clock
from audit_design_s3_milestones import audit as milestones
from audit_jaw_transport import audit as jaw
from audit_lift_stream import audit as lift
from audit_load_preflight import audit as preflight
from stage_load_probe import sha
sys.path.insert(0,str(b/'D2-hwaccel-verification'))
from checkpoint_map import verify_checkpoint_trace
if len(sys.argv)==2:
 assert sys.argv[1].startswith("D2-qual-pilotdrop-")and "/" not in sys.argv[1]
 p=b/sys.argv[1]
job=read(q/"jobs"/(p.name+".json"));result=read(p/"measurement.json")
assert job['kind']=='pilotdrop' and job['experiment']=='F2' and not job['formal']
assert read(q/'runs'/(p.name+'.json'))['phase']in ('verified','needs_review')
assert all(read(p/'exp_a/scene-release.json').get(z)for z in ('guest_released','scene_released'))
box=p/'box-01'
raw=read(box/'design-qualification.json')
fault=read(p/'pilot-reconnect.json')
r=box/'transport/round-01'
ids=raw["execution_ids"]
joint=job["group"]=="Opt1+Opt2"
if joint and not (box/'control-period-verification.json').exists():
 for filename,target in (('feedback-during-transport.json','feedback-window.json'),('scheduler-during-transport.json','scheduler-window.json'),('natural-box.json','design-qualification.json')):
  dest=box/filename
  if not dest.exists():dest.symlink_to(target)
  assert dest.samefile(box/target)
 mechanism=box/'transport-mechanisms.json'
 if not mechanism.exists():persist(mechanism,dict(before=read(box/'before.json')['counters'],after=read(box/'after.json')))
 # The existing flag selects the four-skill schema. This F2 scenario has idle load.
 subprocess.run([sys.executable,'-B',str(w/'verify_control_periods.py'),str(box),'--s4-natural'],check=True,stdout=subprocess.DEVNULL)
rate=periods(box,joint)
m=milestones(p,box)
host=recs(p/'host-command-receipts.jsonl')
physical=audit_box(box,host,recs(p/'clearance-commit-receipts.jsonl'),dict(job,release_depth=True))
traj=r/'s3-trajectory.jsonl'
check=dict(fault)
verify_checkpoint_trace(check,traj)
assert all(check.get(key)==fault.get(key)for key in ('checkpoint_xyz_errors_mm','grasp_checkpoint_correlated','alignment_status','checkpoint_sample_gaps_ms'))
jaws={kind:jaw(box,kind)['verified'] for kind in ('CloseUntilContact','LiftHeldObject','SetOpening','Release')}
lifts=lift(box);loads=preflight(box)
verifies=[e for e in loads["observations"]if e['task']=='VerifyGrasp']
stable=[e for e in loads['preflights']if e["status"]=="succeeded"]
commands=[e['command']for e in host if e['generation']==fault['generation']and e['scene']==fault['scene_instance_id']]
d=physical['delta']
criteria=dict(measurement=result['passed'],workflow=raw["physical_success"]and m['status']=='completed',
              same=fault["execution_id"]==ids[1]and fault['workflow_id']==m["workflow"]and fault["same_execution_completed"],
              unique=len(set(ids))==len(ids)==4 and fault['execution_rows']==read(p/'execution-rows-after.json')['ids']==[ids[1]],
              distinct_motion=bool(commands)and len(commands)==len(set(commands)),
              reconnect=fault['before_status']=='running' and fault['reconnected'] and fault['previous_connection']+1==fault['next_connection']==fault['final_connection'],
              checkpoint=fault['map_revision_advanced']and fault['grasp_checkpoint_correlated']and max(fault['checkpoint_xyz_errors_mm'])<=5,
              clock=not trajectory_clock(traj)['requires_review'] and 20<=physical['hz']<=50,
              input=physical['input_verified'] and raw['model']=='deepseek-flash' and raw['live_plan_verified'],
              periodic=rate['consistent'],accel=d['accel_worker_grants']==d['accel_worker_finishes']>0,
              vision=d["buffer_imported_objects"]>0 and d["vision_frame_accepts"]>0,
              actual=physical['dual_above_80mm']>0 and physical['both_clear_after_last_dual']>0,
              jaw=all(jaws.values()) and lifts["transport_verified"],
              preflight=len(stable)>=2 and all(z["safe_admission"]and z["confirmed_window"] and z["state_window"]for z in stable),
              verify_grasp=bool(verifies)and all(z["confirmed_window"]and z["state_span_ms"]>=500 for z in verifies))
before_reset=read(box/'before-reset.json')
verified_generation=read(box/'before.json')
assert before_reset['counters']==verified_generation['counters']and before_reset['generation']+1==fault["generation"]==verified_generation['generation']
pilot=read(reviews/(p.name+"-pilot-binaries.json"))
assert pilot["verified"] and pilot["sha256"]==read(p/"seed-storage.json")["modules"]["semantic-pilot"]["after"]
stream=read(box/'offline-events-window.json')
events=recs(box/'ability-invocations.jsonl')
notices=[(a["execution"],a["event"],a["action"],a["invocation"])for a in stream]
seen=[(a["execution"],a["event"],a["action_id"],a["invocation_id"])for a in events]
vision=read(box/"vision-window.json")
valid={a["invocation_id"]for a in events}
missing=[z['invocation']for z in vision if z["invocation"]not in valid]
criteria["vision_linkage"]=bool(vision) and not missing
criteria["offline_notices"]=bool(len(notices)==len(set(notices))and all(seen.count(v)==1 and v[0]==ids[1]for v in notices) and all(z["written"]for z in stream))
criteria["tool_stream"]=all(z.get('verify_transport',{}).get('verified',False)for z in loads["observations"]if z['task']=="VerifyToolLoad")
print("events",len(notices),len(vision),len(missing),before_reset['generation'],fault["generation"])
review=dict(offline_events=len(notices),vision_events=len(vision),missing_vision=missing,trial=p.name,group=job["group"],formal=False,scenario="S5",experiment="F2",revision=job['revision'],passed=all(criteria.values()),checks=criteria,
            source=sha(reviews/"pilot-drop-v2-source.json"),trajectory=sha(traj),executions=ids,connection=[fault["previous_connection"],fault['next_connection']],
            reconnect_seconds=fault['reconnect_s'],checkpoint_errors_mm=fault['checkpoint_xyz_errors_mm'],checkpoint_gaps_ms=fault['checkpoint_sample_gaps_ms'],
            physical=physical,timing=m,control_periods=rate,jaws=jaws,stable_lifts=len(stable),verify_grasp_ms=[z["state_span_ms"]for z in verifies],
            next="Compare same-spec other group only after proof review. Keep original execution, input, physical and fault windows separate from formal counts.")
dest=reviews/(p.name+"-f2.json")
if not dest.is_file():persist(dest,review)
else:assert read(dest)==review
print(p.name,review['passed'],[k for k,v in criteria.items()if not v],ids)
print(review["connection"],review["reconnect_seconds"],review["checkpoint_errors_mm"],review["checkpoint_gaps_ms"])
print('stats',[(key,physical.get(key))for key in ('model','model_calls','terminal','elapsed_s','final_xy_mm','peak_lift_m','hz','dual_contact','both_clear_after_last_dual','physical_commands','delta')])
print('periods',rate,'verify_ms',review['verify_grasp_ms'],m['first_references'],m['first_plan_approved'])
