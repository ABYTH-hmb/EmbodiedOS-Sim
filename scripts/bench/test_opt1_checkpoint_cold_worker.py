"""Run with the release robot Python; uses 2 processes, actual SDK, private v1 skill and no network."""
import asyncio,json,pathlib,sqlite3,subprocess,sys,tempfile
from test_opt1_checkpoint_receipt import Cases
zip_path=pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0,str(zip_path))
from semantic_robot_skill_sdk import Observation
from semantic_robot_skill_sdk.rpc_context import RpcSkillContext
from scripts import skill,models,controller
class NoObservationBackend:
 def __init__(self):self.calls=[]
 def call(self,method,params):
  assert method=='observation.get',method
  self.calls.append(method);return None # exact nil behavior of the shipped Pilot
 def send_notification(self,method,params):assert method in ('fail',),method
def worker(kind,p):
 c=sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)
 x=json.loads(c.execute('select body from pilot_skill_executions').fetchone()[0]);o=json.loads(c.execute('select body from pilot_action_journal').fetchone()[0])['Observations'][0];c.close()
 peer=NoObservationBackend();ctx=RpcSkillContext(peer,execution_id=x['ID'],robot_ref=x['RobotID'],skill_input=x['Input'],checkpoint=x['Checkpoint'],controllers={},log_fields={})
 if kind=='warm':
  ctx._remember([Observation.model_validate(o)]);assert ctx.observation(o['id']).id==o['id'] and peer.calls==[]
 else:
  s=ctx.load_state(models.GraspObjectState,models.GraspObjectState());inp=models.GraspObjectInput.model_validate(x['Input'])
  asyncio.run(skill._observe_target(ctx,controller.DepalletizingGraspController(),inp,s));assert ctx.failure['code']=='GRASP_OBSERVATION_CHECKPOINT_MISSING' and peer.calls==['observation.get']
 print(json.dumps(dict(kind=kind,cache_items=len(ctx._observations),calls=peer.calls,failure=ctx.failure['code'] if ctx.failure else None)))
if len(sys.argv)>2:worker(sys.argv[2],pathlib.Path(sys.argv[3]))
else:
 c=Cases();c.setUp()
 try:
  a=c.invoke();assert a['code']=='HISTORICAL_RECEIPT_ONLY'
  for mode in ['warm','cold']:
   subprocess.run([sys.executable,'-B',__file__,str(zip_path),mode,str(c.p)],check=True)
  print(json.dumps(a))
 finally:c.doCleanups()
