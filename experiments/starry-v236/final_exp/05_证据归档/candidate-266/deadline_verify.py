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
  rows=[];put(dest/'start.json',dict(start=now(),format='isolated-MuJoCo-depth-HTTP-Linux',source=sha(source),sdk=sha(effective),original_app=sha(base),mujoco=mujoco.__version__,budget_ns=gate.LIMIT_NS))
  for i in range(n+1):
   before_cutoff();measured.events=[];measured.pause=1.58 if i==n+1 else 0
   typ='posture' if i<n else 'other' if i==n else 'stale'
   command='invocation-'+str(uuid.uuid4())+(':alignment' if typ=='other' else ':command')
   gate.SCOPE.set((("MoveEndEffector" if typ=="other"else "MoveToPosture"),command.split(":")[0]))
   fr,c=cli.next_motion_depth(2,command)
   assert c['scene']==scene.record.instance_id and fr.generation==2 and fr.sequence==i+1 and c['post_request_motion']
   assert fr.encoding=='png16-mm' and fr.payload==scene.payload and gate.depth_present(fr.payload,fr.width,fr.height)
   now_ns=monotonic_ns();age=(now_ns-c['capture_earliest_ns'])/1e6;events=measured.events[:]
   assert sum(z[1]for z in events)==len(fr.payload)
   r=dict(i=i,kind=typ,seq=fr.sequence,size=len(fr.payload),sha256=hashlib.sha256(fr.payload).hexdigest(),parts=len(events),peak_chunk=max(z[1]for z in events),send_ms=(events[-1][0]-events[0][0])/1e6,send_offsets_ms=[(z[0]-events[0][0])/1e6 for z in events],age_ms=age,within_limit=age<=gate.LIMIT_NS/1e6,request_ms=(c['guest_receive_ns']-c['guest_request_ns'])/1e6,host_ms=(c['host_serve_ns']-c['host_request_ns'])/1e6)
   rows.append(r);put(dest/('read-%02d.json'%i),r)
   if variant!='base' and typ=='posture':
    assert c['posture_wire']['complete'] and c['posture_wire']['read_bytes']==len(fr.payload)
   if typ=='other':assert 'posture_wire' not in c
   assert r['within_limit']==(typ!='stale')
   if typ=='other':assert len(events)==1
   
  for generation,cmd in [(2,command),(3,'invocation-'+str(uuid.uuid4())+':command')]:
   try:cli.next_motion_depth(generation,cmd)
   except (sys.modules['sdk_probe'].BackendRequestError,sys.modules['sdk_probe'].GenerationMismatch):pass
   else:raise AssertionError('duplicate/generation')
  # Delayed body after headers and the same payload, blocked only in this isolated endpoint.
  measured.pause=5.987;measured.events=[]
  gate.SCOPE.set(('MoveToPosture','invocation-local-guard'))
  gate.REPORT=str(dest/'hold.jsonl');gate.CONFIG=dest/'no-kernel-policy-config'
  holds=[];cli.hold=lambda rid:holds.append((rid,monotonic_ns()))
  cli.state=lambda rid:NS(in_hold=bool(holds))
  start=monotonic_ns()
  if variant=='base':
   fr,c=cli.next_motion_depth(2,'invocation-local-guard:command')
   assert fr.payload==scene.payload and gate.depth_present(fr.payload,fr.width,fr.height)
   duration=(monotonic_ns()-start)/1e6
   assert monotonic_ns()-c['capture_earliest_ns']>gate.LIMIT_NS
   fault=dict(stale_upper=True,received_bytes=len(fr.payload),elapsed_ms=duration)
  else:
   try:gate.authorize(cli,2,'motion','invocation-local-guard:command')
   except gate.FrameRejected as e:err=type(e.__cause__).__name__
   else:raise AssertionError('stalled frame passed')
   duration=(monotonic_ns()-start)/1e6
   record=json.loads((dest/'hold.jsonl').read_text())
   assert len(holds)==1 and record['hold_confirmed'] and not record['allowed'] and not record.get('runtime_ack')
   assert record['posture_wire']['read_bytes']==2048 and not record['posture_wire']['complete']
   assert record['posture_wire']['expired_ns']>=record['posture_wire']['end_ns']
   assert err=='PostureDepthExpired' and 1500<=duration<2400
   fault=dict(error=err,age_guard=record.get('posture_wire'),elapsed_ms=duration,hold_confirmed=True)
  put(dest/'stall.json',fault)
  vals=rows[:n];result=dict(variant=variant,n=n,size=vals[0]['size'],parts=vals[0]['parts'],peak=max(x['peak_chunk']for x in vals),age_median=statistics.median(x['age_ms']for x in vals),age_max=max(x['age_ms']for x in vals),read_median=statistics.median(x['request_ms']for x in vals),stalled_ms=duration,duplicate_refused=True,wrong_generation_refused=True,end=now())
  put(dest/'result.json',result);print(result)
 finally:
  srv.should_exit=True;thread.join(3);sock.close()
if __name__=='__main__':run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
