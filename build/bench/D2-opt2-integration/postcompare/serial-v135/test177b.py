"""Fresh load reads use the real middleware, unchanged force data and original timestamps."""
import asyncio,ast,sys,runpy,hashlib,json,zlib,types
from pathlib import Path
R=Path(__file__).resolve().parent.relative_to(Path.cwd());W=R.parent.parent;Q=W/'ce-validation';S=Path('scripts/bench')
old=Q/'verify-entry-v112/joint/tool_load.py'
def test(source):
 fresh=next(x for x in ast.walk(ast.parse(source)) if isinstance(x,ast.FunctionDef) and x.name=='fresh')
 import textwrap
 body=textwrap.dedent(''.join(source.splitlines(True)[fresh.lineno-1:fresh.end_lineno]))
 assert 'X-Embodied-Load-State' in body and 'sha256' in body and 'wire_bytes' in body
 middleware=runpy.run_path(str(S/'exp_d_state_wire.py'))['LoadEncoding']
 raw=json.dumps(dict(robot_id='r',generation=78,observed_at='2026-12-19T03:00:00Z',state=[1.5,2.31,0.0]*300)).encode()
 async def collect(enabled=True,method='GET',status=200):
  sent=[]
  async def serve(scope,recv,send):
   await send(dict(type="http.response.start",status=status,headers=[(b"content-length",str(len(raw)).encode())]))
   await send(dict(type="http.response.body",body=raw))
  async def emit(msg):sent.append(msg)
  headers=[(b'x-embodied-load-state',b'1'),(b'accept-encoding',b'gzip')] if enabled else []
  await middleware(serve)(dict(type='http',path='/api/v1/robots/r/state',method=method,headers=headers),None,emit)
  return {k.decode().lower():v.decode() for k,v in sent[0]['headers']},sent[-1]['body']
 hdr,wire=asyncio.run(collect())
 assert zlib.decompress(wire,31)==raw and len(wire)<len(raw)
 for args in [(False,),(True,'POST'),(True,'GET',409)]:assert asyncio.run(collect(*args))[1]==raw
 a=body.index('    response, wire =');b=body.index('    current = ')
 check='def unpack(channel,path):\n    timings={}\n'+body[a:b]+'    return raw\n'
 env=dict(BackendUnavailable=ValueError,monotonic=lambda:1)
 exec(check,env)
 def probe(h,p):
  class Channel:
   def request(self,method,path,body,extra_headers,timings):
    assert (method,path,body)==('GET','/robots/r/state',None) and extra_headers=={'Accept-Encoding':'gzip','X-Embodied-Load-State':'1'}
    return types.SimpleNamespace(getheader=lambda k:h.get(k.lower())),p
  return env['unpack'](Channel(),'/robots/r/state')
 assert probe(hdr,wire)==raw
 for h,p in [({},wire),(dict(hdr,**{'x-load-sha256':'0'*64}),wire),(dict(hdr,**{'x-load-bytes':'42'}),wire),(hdr,wire[:-3]),(hdr,wire+b'garbage')]:
  try:probe(h,p)
  except (ValueError,zlib.error):continue
  raise AssertionError("corrupt state accepted")
 print("lossless test; unmodified, POST and error passthrough; five corruption cases rejected")
if __name__=='__main__':test(old.read_text())
