from pathlib import Path
import os,sys,runpy,time,json,csv,hashlib,collections,math,statistics,datetime as dt
C=Path(__file__).resolve().parent.parent;B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';Q=W/'ce-validation';S=Path('scripts/bench');Doc=Path('docs');K=P/'kernel-ack-v89a';A=K/'tgoskits'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def csvr(f):
 with f.open(encoding='utf-8-sig')as h:return list(csv.DictReader(h))
def savecsv(f,rows):
 with f.open("w",encoding="utf-8-sig",newline='')as fp:
  writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def save(f,obj):
 tmp=f.with_suffix(f.suffix+'.new');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(f)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')

import ast,os,time,sys,runpy,contextlib,urllib.request,urllib.error,ssl,difflib,re
D=C/'candidate-266';src=R/'nl172/src/platform/semantic/internal/tool/builtin/plan_suggest.go';sdk=Q/'fixed-locate-channel-v92/joint/mujoco.py'
def put(p,x):
 with Path(p).open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,indent=2)
def before_cutoff():
 assert dt.datetime.now()<dt.datetime(2026,12,20,16,30)
def low():
 os.nice(16)
 os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
 os.umask(0o077)
low()

import asyncio,threading,socket,importlib.util,types,uuid
from types import SimpleNamespace as NS
from time import monotonic_ns
import mujoco,numpy as np,uvicorn
from fastapi import FastAPI,Request,Response
from plugin_mujoco.imaging import encode_depth_png16
t=B/'D2-postcompare-chain-s4-v209a-opt12-cycles-r3';overlay=Path(read(t/'private-runtime.json')['overlay'])
base=overlay/'plugin_mujoco/api/app.py'
assert sha(base)==read(t/'tool-depth-host.json')['app']
seal=read(Q/'nl-v177/joint/seal.json')
def module(name,p):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
package=types.ModuleType('r1pro_abilities');package.__path__=[];sys.modules[package.__name__]=package
for leaf,p in [('managed_sensor',Q/'joint/managed_sensor.py'),('managed_gate',Q/'placement-entry-v96/joint/managed_gate.py'),('managed_clearance_transport',Q/'stream-pair-v120/joint/managed_clearance_transport.py')]:
 if leaf!='managed_sensor':assert sha(p)==seal['measurement_modules'][leaf]['after']
 if leaf=='managed_gate' and sys.argv[1]!='base':p=D/sys.argv[1]/'managed_gate.py'
 module('r1pro_abilities.'+leaf,p)
gate=sys.modules['r1pro_abilities.managed_gate']
assert sha(sdk)==seal['measurement_modules']['mujoco']['after'] and gate.LIMIT_NS==1500000000
candidate=sys.argv[1]
effective=sdk if candidate=='base'else D/candidate/'mujoco.py'
backend=module('sdk_probe',effective).MujocoBackend
model=mujoco.MjModel.from_xml_string("""<mujoco><worldbody>
<geom type="plane" size="4 4 .1"/>
<geom type="box" pos="-.17 -.15 .18" size=".23 .35 .17" euler="4 1 12"/>
<geom type="sphere" pos=".37 .29 .21" size=".21"/>
<geom type="cylinder" pos=".37 -.23 .19" size=".18 .19" euler="5 8 30"/>
</worldbody></mujoco>""")
data=mujoco.MjData(model);mujoco.mj_forward(model,data)
H,Wd=540,720;yy,xx=np.mgrid[-.54:.54:complex(0,H),-.72:.72:complex(0,Wd)]
rays=np.stack([xx,yy,-np.ones_like(xx)],axis=-1).reshape(-1,3);rays/=np.linalg.norm(rays,axis=1)[:,None]
def capture():
 n=H*Wd;dd=np.empty(n);ids=np.empty(n,dtype=np.int32)
 mujoco.mj_multiRay(model,data,np.array([0.,0.,1.]),rays.flatten(),None,1,-1,ids,dd,n,5.)
 return encode_depth_png16((-rays[:,2]*dd).reshape(H,Wd))
class Scene:
 record=NS(instance_id='local-motion-sensor',generation=2)
 seq=0
 def encoded_sensor_frame(self,*args,**kw):
  self.seq+=1;stamp=monotonic_ns();self.payload=capture()
  meta=NS(generation=2,sequence=self.seq,media_type='image/png',encoding='png16-mm',frame='camera',width=Wd,height=H,observed_at=dt.datetime.now(dt.timezone.utc))
  return NS(captured_mono_ns=stamp,metadata=meta,payload=self.payload)
scene=Scene();clearance=NS(lock=threading.Lock(),frames={},bind_single_observation=lambda *a:None)
class ConflictError(Exception):pass
def _active(req):return scene
def create(src):
 func,=[n for n in ast.walk(ast.parse(src.read_text())) if isinstance(n,ast.FunctionDef)and n.name=='latest_sensor_content']
 func.decorator_list=[];env=dict(globals());exec(compile(ast.Module(body=[func],type_ignores=[]),str(src),'exec'),env)
 api=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
 api.get('/api/v1/robots/{robot_id}/sensors/{sensor_id}/frames/latest/content')(env[func.name])
 @api.exception_handler(ConflictError)
 async def err(_,exc):return Response(status_code=409)
 return api
class Measure:
 def __init__(self,api):self.api=api;self.events=[];self.pause=0;self.latency=0;self.drop=False
 async def __call__(self,scope,receive,send):
  async def timed(m):
   if m['type']=='http.response.start' and self.latency:await asyncio.sleep(self.latency)
   if m['type']=='http.response.body':
    if self.pause and not self.events:
     partial=m['body'][:2048]
     await send(dict(m,body=partial,more_body=True))
     self.events.append((monotonic_ns(),len(partial)))
     await asyncio.sleep(self.pause)
     m=dict(m,body=m['body'][2048:])
    self.events.append((monotonic_ns(),len(m.get('body',b''))))
   await send(m)
  await self.api(scope,receive,timed)
def run(variant,tag,n):
 before_cutoff()
 dest=D/'wire-tests'/tag;dest.mkdir(parents=True)
 source=base if variant=='base' else D/variant/'app.py'
 source=base
 measured=Measure(create(source));sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen()
 srv=uvicorn.Server(uvicorn.Config(measured,interface='asgi3',loop='asyncio',http='h11',lifespan='off',access_log=False,log_level='critical'))
 thread=threading.Thread(target=lambda:srv.run(sockets=[sock]),daemon=True);thread.start()
 try:
  for _ in range(100):
   if srv.started:break
   time.sleep(.01)
  assert srv.started
  cli=object.__new__(backend);cli.endpoint='http://127.0.0.1:'+str(sock.getsockname()[1]);cli.robot_id='r1_pro_tote_gripper-1';cli._scene_instance_id=scene.record.instance_id;cli.timeout_seconds=10;cli._stop_opener=None
  rows=[];put(dest/'start.json',dict(created=now(),sdk=sha(effective),base=sha(base),mode='posture-recovery-loopback'))
  def read_one(name,body=0,head=0,role='MoveToPosture'):
   measured.events=[];measured.pause=body;measured.latency=head
   inv='invocation-'+str(uuid.uuid4());gate.SCOPE.set((role,inv));start=monotonic_ns()
   fr,cl=cli.next_motion_depth(2,inv+':command')
   assert gate.depth_present(fr.payload,fr.width,fr.height) and scene.payload==fr.payload and cl['scene']==scene.record.instance_id and fr.generation==2
   age=(monotonic_ns()-cl['capture_earliest_ns'])/1e6
   row=dict(name=name,sequence=fr.sequence,age_ms=age,guard=('posture_wire'in cl),read_ms=(monotonic_ns()-start)/1e6,sha=hashlib.sha256(fr.payload).hexdigest())
   assert (role=='MoveToPosture')==row['guard']
   if role=='MoveToPosture':assert cl['posture_wire']['complete']
   rows.append(row);put(dest/(name+'.json'),row)
   return row
  good=read_one('within',body=1.05);assert good['age_ms']<1500
  measured.pause=2.05;measured.latency=0;measured.events=[]
  inv='invocation-'+str(uuid.uuid4());gate.SCOPE.set(('MoveToPosture',inv));gate.REPORT=str(dest/'held.jsonl');gate.CONFIG=dest/'kernel-policy'
  held=[];cli.hold=lambda rid:held.append(rid);cli.state=lambda rid:NS(in_hold=len(held)==1)
  try:gate.authorize(cli,2,'motion',inv+':command')
  except gate.FrameRejected as e:assert type(e.__cause__).__name__=='PostureDepthExpired'
  else:raise AssertionError('unexpected allowance')
  rejected=json.loads(Path(gate.REPORT).read_text());assert held==[cli.robot_id] and rejected['hold_confirmed'] and not rejected['allowed'] and not rejected.get('runtime_ack')
  failseq=scene.seq;assert len(clearance.frames)==2
  fresh=read_one('fresh_after_hold');assert fresh['sequence']>failseq and fresh['age_ms']<1500 and len(clearance.frames)==3
  other=read_one('unrelated',role='MoveEndEffector');assert other['age_ms']<1500
  measured.events=[];measured.pause=0;measured.latency=1.65;inv='invocation-'+str(uuid.uuid4());gate.SCOPE.set(('MoveToPosture',inv));begin=monotonic_ns()
  try:cli.next_motion_depth(2,inv+':command')
  except sys.modules['sdk_probe'].PostureDepthExpired as e:
   assert not e.posture_wire['read_bytes'] and e.posture_wire['headers_ns']>=e.posture_wire['end_ns']
   delay=(monotonic_ns()-begin)/1e6
  else:raise AssertionError('stale headers were accepted')
  result=dict(in_budget_ms=good['age_ms'],fresh_after_hold_ms=fresh['age_ms'],unrelated_guard=other['guard'],hold_calls=len(held),received_first_partial=rejected['posture_wire']['read_bytes'],late_header_ms=delay,new_seq=fresh['sequence'],rejected_seq=failseq,finished=now())
  put(dest/'result.json',result);print(result)
 finally:
  srv.should_exit=True;thread.join(3);sock.close()
if __name__=='__main__':run(sys.argv[1],sys.argv[2],0)
