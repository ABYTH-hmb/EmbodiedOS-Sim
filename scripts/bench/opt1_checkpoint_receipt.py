"""Offline, read-only reconciliation of a *historical* Opt1 target-pose receipt.

Usage: python3 -B this.py FROZEN_pilot.db EXECUTION ROBOT OBS_REF TARGET_REV PLAN_REV ATTEMPT
No network, no action client, no pose returned, no dispatch ability. Use only stopped/snapshot databases.
"""
import argparse,hashlib,json,math,sqlite3
from pathlib import Path
def digest(a):return hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def values(a,n):return isinstance(a,list) and len(a)==n and all(type(x) in (int,float) and math.isfinite(x) for x in a)
def inspect(db,e,robot,ref,rev,plan,attempt,pair=None):
 def out(code,**kw):return dict(code=code,dispatch_permitted=False,replay_permitted=False,**kw)
 # sqlite immutable could ignore WAL; explicitly reject an uncheckpointed WAL, require offline immutable file.
 db=Path(db).resolve(strict=True)
 wal=Path(str(db)+'-wal')
 if wal.exists() and wal.stat().st_size:return out('FROZEN_DATABASE_REQUIRED')
 con=sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)
 try:
  con.execute('pragma query_only=on');con.execute('begin')
  row=con.execute('select body from pilot_skill_executions where id=?',(e,)).fetchone()
  if not row:return out('CHECKPOINT_MISMATCH')
  x=json.loads(row[0]);cp=x.get('Checkpoint') or {};obj=((x.get('Input') or {}).get('target') or {}).get('object_ref')
  if not all((obj,robot,ref,rev)) or x.get('ID')!=e or x.get('RobotID')!=robot or x.get('SkillName')!='grasp-object' or cp.get('stage')!='observe_target' or cp.get('target_revision')!=rev or cp.get('target_observation_ref')!=ref or not (cp.get('plan_revision')==plan==0 and cp.get('observation_attempts')==attempt==0):return out('CHECKPOINT_MISMATCH')
  if any(cp.get(k) for k in ('approach_cursor','grasp_attempts','approach_plan','selected_candidate_id','object_held','lift_completed','primary_clamped')):return out('CHECKPOINT_MISMATCH')
  bits=rev.split(':',3)
  if len(bits)!=4 or bits[0]!='scene' or not bits[1] or not bits[2].isdigit() or not bits[3]:return out('CHECKPOINT_MISMATCH')
  scene,generation=bits[1],int(bits[2]);target_key='grasp:observe:%d:%d'%(plan,attempt)
  matches=[];terminal={'succeeded','failed','cancelled','canceled','stopped'}
  # Reject issued/ambiguous physical commands in this execution, and unresolved same-robot commands elsewhere.
  # The explicit allowlist is stricter than the journal's Physical flag and excludes future/unknown action types.
  allows={'sensor.capture_rgbd','perception.locate_object','grasp.generate_candidates'}
  for oid,scope,key,body in con.execute('select id,skill_execution_id,action_key,body from pilot_action_journal'):
   a=json.loads(body)
   if scope!=e and a.get('RobotID')!=robot:continue
   if not all((a.get('ID')==oid,a.get('SkillExecutionID')==scope,a.get('Key')==key,a.get('RobotID')==robot)):return out('JOURNAL_IDENTITY_MISMATCH')
   typ=(a.get('Action') or {}).get('type')
   if (scope==e or a.get('Status') not in terminal) and (a.get('Physical') is not False or typ not in allows):return out('PHYSICAL_OR_UNKNOWN_ACTION')
   if scope!=e or key!=target_key or typ!='perception.locate_object' or a.get('Status')!='succeeded':continue
   req=json.loads(a['RequestJSON']); inp=req.get('input') or {}
   if req.get('robot_id')!=robot or (req.get('action') or {}).get('type')!=typ or inp.get('object_ref')!=obj or not 0<float(inp.get('minimum_confidence',0))<=1:continue
   for o in a.get('Observations') or []:
    v=o.get('value') or {};p=v.get('pose') or {}
    if o.get('id')!=ref or o.get('kind')!='target_pose' or o.get('revision')!=rev or o.get('subject_ref')!=obj or o.get('source')!='mujoco-ground-truth://'+scene or o.get('frame_id')!='world' or v.get('object_ref')!=obj or p.get('revision')!=rev or p.get('frame_id')!='world':continue
    if not (values(p.get('position_m'),3) and values(p.get('orientation_xyzw'),4) and values(v.get('extent_m'),3) and all(t>0 for t in v['extent_m']) and float(inp['minimum_confidence'])<=float(v.get('identity_confidence',0))<=1):continue
    if not .999<=sum(t*t for t in p['orientation_xyzw'])<=1.001:continue
    matches.append((digest(o),digest([e,robot,key,oid,ref,rev,plan,attempt])))
  if len(matches)!=1:return out('OBSERVATION_RECEIPT_MISSING')
  status='not_established'
  if pair is not None:
   keys=('scene_instance','generation','robot_id','base_pose','joint_positions_rad')
   if not isinstance(pair,list) or len(pair)!=2:return out('SNAPSHOT_INVALID')
   for w in pair:
    if not isinstance(w,dict) or not values(w.get('base_pose'),7) or not values(w.get('joint_positions_rad'),18) or not all(k in w for k in keys):return out('SNAPSHOT_INVALID')
    if w['scene_instance']!=scene or w['generation']!=generation or w['robot_id']!=robot:return out('SCENE_OR_ROBOT_CHANGED')
   if not all(pair[0][k]==pair[1][k] for k in keys):return out('SCENE_OR_ROBOT_CHANGED')
   status='matched_fields_not_live'
  # Deliberately omit angles/position values, solver inputs and any command-capable output.
  return out('HISTORICAL_RECEIPT_ONLY',observation_sha256=matches[0][0],binding_sha256=matches[0][1],historical_snapshot_comparison=status)
 finally:con.close()
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('database',type=Path)
 for k in ['execution','robot','ref','revision']:p.add_argument(k)
 p.add_argument('plan_revision',type=int);p.add_argument('attempt',type=int);p.add_argument('--historical-witness-pair',type=Path);a=p.parse_args()
 try:r=inspect(a.database,a.execution,a.robot,a.ref,a.revision,a.plan_revision,a.attempt,json.loads(a.historical_witness_pair.read_text()) if a.historical_witness_pair else None)
 except (ValueError,OSError,sqlite3.Error,TypeError,KeyError,AttributeError):r=dict(code='INCOMPLETE_OR_INVALID_JOURNAL',dispatch_permitted=False,replay_permitted=False)
 print(json.dumps(r))
