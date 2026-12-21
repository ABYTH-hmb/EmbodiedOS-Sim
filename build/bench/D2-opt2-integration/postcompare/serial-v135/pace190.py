from pathlib import Path
import hashlib,asyncio,os,tempfile,json,sys
S=Path('scripts/bench')
src=S/'runtime_joint_depth_v132.py'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def code():
 assert sha(src)=='91439c117d79490a6068fffdc52c868ec7ed80e6e0463f64f8788a80c0e33e73'
 return src.read_text().replace('JointFrameResponse','ToolFrameResponse').replace('EMBODIED_JOINT_FRAME_TIMING','EMBODIED_TOOL_FRAME_TIMING').replace('staged joint','staged tool')
def patch(p):
 assert sha(p)=='3806e6ba2d2fe11b6d6371eded704b9ec8b0a9e5722012d08a9d47a2e7911f20'
 text=p.read_text()
 anchor='        return response_type(\n            content=frame.payload,'
 assert text.count(anchor)==1
 updated=text.replace(anchor,'''        elif staged is not None and ":tool:" in motion_command and len(frame.payload) >= 16384:
            from functools import partial
            from plugin_mujoco.runtime_tool_depth_v190 import ToolFrameResponse
            response_type = partial(ToolFrameResponse, motion_command, metadata.sequence)
'''+anchor)
 compile(updated,str(p),'exec')
 return updated
def stage(overlay):
 root=overlay/'plugin_mujoco';p=root/'api/app.py';mod=root/'runtime_tool_depth_v190.py';source=S/mod.name
 assert source.read_text()==code()
 updated=patch(p)
 with mod.open('xb')as h:h.write(source.read_bytes())
 p.write_text(updated)
 assert p.read_text()==updated and sha(mod)==sha(source)
 return dict(app=sha(p),response=sha(mod),source=sha(src),min_bytes=16384,bytes=4096,pause_ms=4)
def test():
 env={};exec(code(),env)
 # No persistent environment change and no network in this byte-for-byte test.
 for length in (0,16384,36430,36718,40961):
  data=bytes((i*11)%251 for i in range(length));payload=[];heads=[]
  async def send(ev):
   if ev['type']=='http.response.start':heads.append(ev)
   else:payload.append((ev['body'],ev['more_body']))
  obj=env['ToolFrameResponse']('probe:tool:0',744,content=data,headers={'X-Test':'ABC'},media_type='image/png')
  asyncio.run(obj({},None,send))
  assert b''.join(piece for piece,_ in payload)==data and not payload[-1][1] and all(m for _,m in payload[:-1])
  assert dict(heads[0]['headers'])[b'content-length']==str(length).encode() and dict(heads[0]['headers'])[b'x-test']==b'ABC'
 print('unchanged body and length in 5 cases')
def evidence(t):
 rows=[json.loads(l)for l in(t/'tool-depth-v190.jsonl').read_text().splitlines()]
 v={r['command']:r for r in rows};out=[]
 seen=set()
 for b in ('box-01','box-02'):
  gs=__import__('json').loads((t/b/'gate-window.json').read_text())
  for g in gs:
   if not(g.get('single_staged')and ':tool:'in g['reference']and g['size']>=16384):continue
   k=g['reference'];row=v[k];parts=row['pieces']
   assert k not in seen and g['allowed']and g['age_upper_ns']<=1500000000
   assert all(row[key]==g[key]for key in ('size','sequence','sha256'))
   assert [p[:2]for p in parts]==[[off,min(4096,g['size']-off)] for off in range(0,g['size'],4096)]
   assert all(a[2]<=a[3]for a in parts)and all(b[2]-a[3]>=3900000 for a,b in zip(parts,parts[1:]))
   w=g.get('close_wire',{})
   out.append(dict(box=b,task=g['task'],sequence=g['sequence'],age_ms=g['age_upper_ns']/1e6,body_ms=(w['body_ns']-w['headers_ns'])/1e6 if w else None))
   seen.add(k)
 assert len(rows)==len(seen)and sum(o['task']=='Release'for o in out)==4
 return out
