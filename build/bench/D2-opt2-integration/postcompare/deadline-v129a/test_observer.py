from pathlib import Path
import json
s=Path('scripts/bench')
def read(p):return json.loads(Path(p).read_text())
import tempfile, ctypes, time, sys
sys.path.insert(0,str(s.resolve()))
import common
class Dummy114:
 instance_id='scene'
 robot_id='robot'
 def get_mujoco_snapshot(self):
  return dict(generation=1,instance_id=self.instance_id,robots=[dict(robot_id=self.robot_id)],objects=[dict(source_id='tote-large-smoke',pose=dict(position=[1.19,1.29,0.3]))])
 def get_robot_execution(self):
  ctypes.PyDLL(None).usleep(580000)
def check_test114(Observer):
 c=Dummy114()
 with tempfile.TemporaryDirectory()as td:
  pp=Path(td);(pp/'trajectories').mkdir()
  def check(samp,path):
   samp.start()
   time.sleep(.25)
   c.get_robot_execution()
   time.sleep(.09)
   samp.stop()
   metrics=samp.compute_metrics(t_submit_ns=1,ideal_path_m=0.1,target_slot_xy=(1.19,1.29))
   rows=[json.loads(l)for l in path.read_text().splitlines()]
   gaps=[(y['t_ns']-x['t_ns'])/1e6 for x,y in zip(rows,rows[1:])]
   return len(rows),round(max(gaps),3),metrics['sample_count']
  o=pp/'original.jsonl'
  baseline=check(common.TrajectorySampler(c,out_jsonl=o,hz=25.),o)
  time.sleep(.05)
  with Observer(c, pp) as obj:
   path=pp/'trajectories/test.jsonl'
   isolated=check(obj.bind(c,out_jsonl=path,hz=25.),path)
  print('same 580ms hold:',baseline,isolated)
  assert baseline[1]>500 and isolated[1]<150 and isolated[0]==isolated[2] and read(pp/'observer-v114.json')['child_exit']==0
  return dict(simulated_hold_ms=580,thread=baseline,process=isolated)

from fixed_trace_v114 import Observer
if __name__=='__main__':check_test114(Observer)
