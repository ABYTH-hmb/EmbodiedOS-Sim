"""Run unprivileged: a worker process exits; a distinct process reads a frozen SQLite journal."""
from pathlib import Path
import hashlib,json,sqlite3,subprocess,sys,tempfile,unittest
TOOL=Path(__file__).with_name('opt1_checkpoint_receipt.py')
class Cases(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup);self.p=Path(self.t.name)/'pilot.db'
  self.c=sqlite3.connect(str(self.p));self.addCleanup(self.c.close)
  self.c.executescript("create table pilot_skill_executions(id text primary key,status text,body blob);create table pilot_action_journal(id text primary key,skill_execution_id text,action_key text,body blob);")
  self.e='rex-a';self.rob='robot-A';self.rev='scene:instance-A:2:2026-12-08T20:00:00Z';self.ref='obs-a'
  self.cp=dict(stage='observe_target',plan_revision=0,observation_attempts=0,target_observation_ref=self.ref,target_revision=self.rev,approach_cursor=0,grasp_attempts=0,object_held=False,lift_completed=False,primary_clamped=False,approach_plan=[],selected_candidate_id=None)
  self.ob=dict(id=self.ref,kind='target_pose',source='mujoco-ground-truth://instance-A',subject_ref='tote',frame_id='world',revision=self.rev,value=dict(object_ref='tote',identity_confidence=.99,extent_m=[.6,.4,.34],pose=dict(frame_id='world',revision=self.rev,position_m=[.1,.4,.3],orientation_xyzw=[0.,0.,0.,1.])))
  self.ex=dict(ID=self.e,RobotID=self.rob,SkillName='grasp-object',Checkpoint=self.cp,Input={'target':{'object_ref':'tote'}})
  self.loc=dict(ID='act-a',SkillExecutionID=self.e,Key='grasp:observe:0:0',RobotID=self.rob,Physical=False,Status='succeeded',Action={'type':'perception.locate_object'},RequestJSON=json.dumps(dict(robot_id=self.rob,action={'type':'perception.locate_object'},input={'object_ref':'tote','minimum_confidence':.65})),Observations=[self.ob])
  self.w=dict(scene_instance='instance-A',generation=2,robot_id=self.rob,base_pose=[0.,0.,0.,0.,0.,0.,1.],joint_positions_rad=[0.]*18)
 def invoke(self,rows=None,w=None,ref=None,rev=None,execution=None):
  self.c.execute("insert or replace into pilot_skill_executions values (?,?,?)",(self.e,'failed',json.dumps(self.ex)))
  for a in [self.loc]+(rows or []):self.c.execute("insert or replace into pilot_action_journal values (?,?,?,?)",(a['ID'],a['SkillExecutionID'],a['Key'],json.dumps(a)))
  self.c.commit();before=hashlib.sha256(self.p.read_bytes()).hexdigest();cmd=[sys.executable,'-B',str(TOOL),str(self.p),execution or self.e,self.rob,ref or self.ref,rev or self.rev,'0','0']
  if w is not None:
   f=self.p.with_suffix('.json');f.write_text(json.dumps(w));cmd+=['--historical-witness-pair',str(f)]
  r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(0,r.returncode,r.stderr);self.assertEqual(before,hashlib.sha256(self.p.read_bytes()).hexdigest());d=json.loads(r.stdout);self.assertIs(d['dispatch_permitted'],False);return d
 def test_worker_exit_persisted_journal_no_service(self):
  # Upstream Pilot has no observation backend; worker 1 cache is gone with its process.
  p=subprocess.run([sys.executable,'-c','print("obs-a")'],capture_output=True,text=True); self.assertEqual(p.stdout.strip(),self.ref)
  self.assertEqual(self.invoke()['code'],'HISTORICAL_RECEIPT_ONLY')
 def test_matching_independent_snapshots_never_authorizes(self):
  d=self.invoke(w=[self.w,self.w]);self.assertEqual(d['code'],'HISTORICAL_RECEIPT_ONLY');self.assertEqual(d['historical_snapshot_comparison'],'matched_fields_not_live')
 def test_scene_or_generation_changed(self):
  for k,v in [('scene_instance','other'),('generation',3)]:
   with self.subTest(k=k):
    w=dict(self.w);w[k]=v;self.assertEqual(self.invoke(w=[self.w,w])['code'],'SCENE_OR_ROBOT_CHANGED')
 def test_robot_moved(self):
  for k,n in [('joint_positions_rad',18),('base_pose',7)]:
   with self.subTest(k=k):
    w=dict(self.w);w[k]=[.1]*n;self.assertEqual(self.invoke(w=[self.w,w])['code'],'SCENE_OR_ROBOT_CHANGED')
 def test_checkpoint_identity(self):
  for kw in [dict(execution='rex-b'),dict(ref='obs-b'),dict(rev=self.rev+'x')]:
   with self.subTest(kw=kw):self.assertEqual(self.invoke(**kw)['code'],'CHECKPOINT_MISMATCH')
 def test_stage_or_attempt_changed(self):
  for k,v in [('stage','approach'),('plan_revision',1),('observation_attempts',1),('approach_cursor',2)]:
   with self.subTest(k=k):
    old=self.cp[k];self.cp[k]=v;self.assertEqual(self.invoke()['code'],'CHECKPOINT_MISMATCH');self.cp[k]=old
 def test_issued_and_uncertain_physical(self):
  for i,status in enumerate(['succeeded','running','interrupted','failed']):
   with self.subTest(status=status):
    a=dict(self.loc,ID='p'+str(i),Key='grasp:approach:2:0',Status=status,Physical=True,Action={'type':'arm.move_end_effectors'})
    self.assertEqual(self.invoke(rows=[a])['code'],'PHYSICAL_OR_UNKNOWN_ACTION')
    self.c.execute('delete from pilot_action_journal where id=?',(a['ID'],))
 def test_foreign_robot_action_uncertain(self):
  a=dict(self.loc,ID='p2',SkillExecutionID='rex-foreign',Key='anything',Status='unknown',Physical=True);self.assertEqual(self.invoke(rows=[a])['code'],'PHYSICAL_OR_UNKNOWN_ACTION')
 def test_different_receipt_rejected(self):
  self.ob['id']='obs-wrong';self.assertEqual(self.invoke()['code'],'OBSERVATION_RECEIPT_MISSING')
 def test_malformed_provenance_not_pose_authority(self):
  self.cp['target_pose']={'always':'untrusted'};self.ob['source']='other-machine';self.assertEqual(self.invoke()['code'],'OBSERVATION_RECEIPT_MISSING')
 def test_duplicate_receipt_quarantined(self):
  a=dict(self.loc,ID='second');self.assertEqual(self.invoke(rows=[a])['code'],'OBSERVATION_RECEIPT_MISSING')
 def test_pending_planner_never_replayed(self):
  a=dict(self.loc,ID='plan1',Key='grasp:candidates:some',Status='interrupted',Action={'type':'grasp.generate_candidates'},Observations=[])
  d=self.invoke(rows=[a]);self.assertEqual(d['code'],'HISTORICAL_RECEIPT_ONLY');self.assertNotIn('target_pose',d)
if __name__=='__main__':unittest.main(verbosity=2)
