# Recheck the actual r31 middleware and SDK decoder, without a network or VM.
from pathlib import Path
import json, hashlib, time
w=Path("build/bench/D2-opt2-integration")
q=w/"ce-validation"
tmp={'sdk': (q/'vision-encoding-v1/mujoco.py').read_text()}
import ast
clock=(w/'vision-encoding-v1-clock.py').read_text()
val,=[n.value for n in ast.walk(ast.parse(clock)) if isinstance(n,ast.Constant) and isinstance(n.value,str) and 'class NativeSnapshotEncoding:' in n.value]
import asyncio,zlib,gzip,types,textwrap
testbody=json.dumps(dict(scene_key="a",objects=[dict(source_id=str(i),pose=[0,0,0],state={})for i in range(110)])).encode()
mock={}
exec(textwrap.dedent(val.split("    app.add_middleware")[0]),mock)
async def run_test(enabled=True,split=False,status=200):
 parts=[]
 async def send(msg):parts.append(msg)
 async def base(scope,recv,send):
  await send(dict(type='http.response.start',headers=[(b'content-length',str(len(testbody)).encode())],status=status))
  if split:await send(dict(type='http.response.body',body=b'',more_body=True))
  await send(dict(type='http.response.body',body=testbody))
 head=[(b'accept-encoding',b'gzip')]
 if enabled:head+=[(b'x-native-vision',b'1')]
 await mock['NativeSnapshotEncoding'](base)(dict(type='http',path='/api/v1/scene-instances/demo/snapshot',headers=head,method='GET'),None,send)
 assert len(parts)==2+int(split)
 headers={k.decode().title():v.decode() for k,v in parts[0]['headers']}
 payload=parts[-1]['body']
 if enabled and not split and status==200:
  assert headers['Content-Encoding']=='gzip' and len(payload)<len(testbody)
  headers['X-Unpacked-SHA256']=headers.pop('X-Unpacked-Sha256')
  return payload,headers
 assert payload==testbody and 'Content-Encoding' not in headers
for args in [(False,), (True,True), (True,False,400)]:asyncio.run(run_test(*args))
packed,head=asyncio.run(run_test())
from time import monotonic_ns,thread_time_ns
BackendRequestError=ValueError
def decode(payload,headers):
 obj=dict(globals(),marks={},response=types.SimpleNamespace(headers=headers),payload=payload)
 sdk=tmp['sdk']
 exec(textwrap.dedent(sdk[sdk.index("        marks.update(snapshot_received="):sdk.index("        decoded = SceneSnapshot(")]),obj)
 return obj['raw']
assert decode(packed,head)==decode(testbody,{})==json.loads(testbody)
for test,hd in [(packed[:-1],head),(packed+b'x',head),(packed,dict(head,**{'X-Unpacked-SHA256':'0'})),(packed,{'Content-Encoding':'bad'})]:
 try:decode(test,hd)
 except (ValueError,zlib.error):continue
 raise RuntimeError('corruption accepted')
print("9 checks passed",len(testbody),len(packed))
