"""Fresh OS process + packaged SDK. Reconstruct the exact old observation without any live ability call."""
import json,pathlib,sqlite3,subprocess,sys
from test_opt1_checkpoint_receipt import Cases
def cold(path,mode):
 from semantic_robot_skill_sdk.rpc_context import RpcSkillContext
 from opt1_durable_observation import FrozenJournalPeer,ForensicScopeError
 c=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
 d=json.loads(c.execute('select body from pilot_skill_executions').fetchone()[0]);c.close();s=d['Checkpoint'];e=d['ID'];robot=d['RobotID']
 peer=FrozenJournalPeer(path,e,robot,s['target_observation_ref'],s['target_revision'],s['plan_revision'],s['observation_attempts'])
 ctx=RpcSkillContext(peer,execution_id=e,robot_ref=robot,skill_input=d['Input'],checkpoint=s,controllers={},log_fields={})
 assert not ctx._observations
 obs=ctx.observation(s['target_observation_ref'])
 if mode=='ok':
  assert obs and obs.id==s['target_observation_ref'] and obs.revision==s['target_revision'] and obs.source=='mujoco-ground-truth://instance-A' and obs.value['pose']['position_m']==[.1,.4,.3]
 else:assert obs is None
 assert peer.answer_count==int(mode=='ok') and peer.call_count==1
 for method,p in [('observation.latest',{}),('action.start',{}),('action.result',{}),('observation.get',{'execution_id':'rex-other','observation_ref':s['target_observation_ref']})]:
  try:peer.call(method,p)
  except ForensicScopeError:pass
  else:raise AssertionError(method)
 print(json.dumps(dict(mode=mode,exact_historical_observation_resolved=bool(obs),dispatch_count=0,closed_to_four_nonpermitted_calls=True)))
if len(sys.argv)>1:cold(pathlib.Path(sys.argv[1]),sys.argv[2])
else:
 for mode in ['ok','prior_physical','mismatched_receipt']:
  t=Cases();t.setUp()
  try:
   if mode=='mismatched_receipt':t.ob['id']='obs-other'
   rows=[dict(t.loc,ID='phys',Key='grasp:approach:2:0',Physical=True,Status='interrupted',Action={'type':'motion.move_end_effector'})] if mode=='prior_physical' else []
   t.invoke(rows=rows);subprocess.run([sys.executable,'-B',__file__,str(t.p),mode],check=True)
  finally:t.doCleanups()
