from pathlib import Path
import json, math,sys,hashlib,statistics
import mujoco as mj
def read(p):return json.loads(p.read_bytes())
p=Path(sys.argv[1])
assets=Path(read(p/'private-runtime.json')['assets'])
xml=next(assets.rglob('r1_pro_tote_gripper.xml'))
import xml.etree.ElementTree as ET
tree=ET.parse(xml)
scene=ET.parse(next(assets.rglob('palletizing_depalletizing_tote_v1.xml')))
tree.find('asset').append(scene.find('.//material[@name="visualgeom"]'))
for part in tree.findall('.//*[@file]'):part.set('file',str((xml.parent/part.get('file')).resolve()))
model=mj.MjModel.from_xml_string(ET.tostring(tree.getroot(),encoding='unicode'))
data=mj.MjData(model)

import time,ast,textwrap,numpy as np
from types import SimpleNamespace
a,b=map(Path,sys.argv[1:3])
sys.path[:0]=['scripts/bench','build/bench/D2-opt2-integration']
import postcompare_indices_v87 as v, struct
def make(folder,optimized=False):
 src=Path(read(folder/'private-runtime.json')['imported']).read_text()
 if optimized:src=v.instrument(src)
 tree=ast.parse(src)
 ns={'np':np,'Any':object}
 for node in ast.walk(tree):
  if isinstance(node,ast.FunctionDef)and node.name in ('_drive_joint','_shoulder_term_v85','_id','_optional_id'):
   exec(textwrap.dedent(ast.get_source_segment(src,node)),ns)
 return ns
versions=[make(a),make(b,True)]
move=read(b/'placement-timeline.json')['place_commands'][1]['command']
series=[json.loads(l)for l in (b/'loaded-joint-reference.jsonl').read_text().splitlines()];series=[r for r in series if r['command']==move]
names=list(series[0]['reference'])
assert len(names)==18
ids={n:model.joint(n).id for n in names}
act={n:model.actuator(n).id for n in names}
stream=[]
step=.001
for r,q in zip(series,series[1:]):
 elapsed=q['sim']-r['sim']
 frames=int(round(elapsed/step))
 for k in range(frames):
  frac=(k+1)/frames
  stream.append([(n,ids[n],r['reference'][n]+frac*(q['reference'][n]-r['reference'][n]),r['actual'][n]+frac*(q['actual'][n]-r['actual'][n]),(q['actual'][n]-r['actual'][n])/elapsed)for n in names])
def run(side,test=False):
 ns=versions[side]
 env=SimpleNamespace(mj=mj,model=model,data=data,timestep=step,_id=lambda _,n:ids[n],_optional_id=lambda _,n:act[n],_reference_hits_v85={'left':0,'right':0},_closed_at_rest=set(),_reaction_names=set(names),_reaction_history={},_joint_robot_ids={n:'r' for n in names},_joint_control_gains={},_holding={'r':True},_load_support_latched={'r':True},_shoulder_term_v85=ns.get('_shoulder_term_v85'))
 from types import MethodType
 env._joint_addresses_v87={}
 env._address_hits_v87=0
 env._model_object_ids={}
 env._id=MethodType(ns['_id'],env)
 env._optional_id=MethodType(ns['_optional_id'],env)
 env._interior_v86=env._boundary_v86=0
 digest=hashlib.sha256()
 f=ns['_drive_joint']
 t0=time.thread_time_ns()
 for idx,frame in enumerate(stream):
  data.time=idx*step
  for n,j,ref,actual,speed in frame:
   data.qpos[j]=actual;data.qvel[j]=speed
   f(env,n,ref)
   if test:digest.update(struct.pack('d',data.ctrl[act[n]]))
 if test and side:
  assert env._address_hits_v87==len(names)*(len(stream)-1)
  assert len(env._joint_addresses_v87)==len(names)
  for n,addresses in env._joint_addresses_v87.items():
   assert addresses==(int(model.jnt_qposadr[ids[n]]),int(model.jnt_dofadr[ids[n]]),act[n])
 if test:return digest.hexdigest(),env._interior_v86,env._boundary_v86
 return (time.thread_time_ns()-t0)/1e6,env._reference_hits_v85
left=run(0,True);right=run(1,True)
assert left==right and sum(right[1:])==len(names)*len(stream)
samples=0
for low,high in list(model.actuator_ctrlrange)+[(-0.,0.),(0.,1.),(-1.,0.),(2.,-2.)]:
 for control in [np.nan,np.inf,-np.inf,0.,-0.,float(low),float(high),np.nextafter(low,-np.inf),np.nextafter(high,np.inf),np.nextafter(low,np.inf),np.nextafter(high,-np.inf),0.5*(high+low)]:
  target=float(np.clip(control,low,high))
  observed=float(control) if low < control < high else float(np.clip(control,low,high))
  assert struct.pack('d',observed)==struct.pack('d',target)
  samples+=1
run(0);run(1)
log=[[],[]]
for i in (0,1,1,0,0,1,1,0,0,1):
 ms,hits=run(i)
 log[i].append(ms)
print(json.dumps(dict(samples=len(series),frames=len(stream),n=len(names),cpu_ms=log,delta_ms=statistics.median(log[1])-statistics.median(log[0]),hits=hits,controls=right[0],interior=right[1],boundary=right[2],special=samples)))
