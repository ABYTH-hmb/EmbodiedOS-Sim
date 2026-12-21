"""Supplementary wire diagnostics. Keep v190's original diagnostic result, untouched.
Re-apply the v132 joint-frame provenance requirements to staged tool depth.
A requested asyncio sleep duration is not an observed minimum interpacket delay.
"""
from pathlib import Path
import json,hashlib
def read(f):return json.loads(f.read_bytes())
def check(g,r):
 assert g['single_staged'] and g['reference']==r['command'] and g['task']in ('SetOpening','CloseUntilContact','Release')
 assert g['mode']=='kernel'and g['buffer_released']and g['allowed']and g['runtime_ack']and g['post_request_motion']
 assert g['age_upper_ns']<=1500000000 and g['generation']==g['expected_generation']
 assert all(g[k]==r[k]for k in ('sequence','size','sha256'))
 p=r['pieces']
 assert [z[:2]for z in p]==[[x,min(4096,g['size']-x)]for x in range(0,g['size'],4096)]
 assert g['host_request_ns']<=g['host_capture_ns']<=g['host_serve_ns']<=p[0][2]
 assert all(0<q[2]<=q[3] for q in p)
 gaps=[n[2]-o[3]for o,n in zip(p,p[1:])]
 assert gaps and min(gaps)>0
 w=g.get('close_wire')or{}
 return dict(task=g['task'],sequence=g['sequence'],age_ms=g['age_upper_ns']/1e6,body_ms=(w['body_ns']-w['headers_ns'])/1e6 if w else None,parts=len(p),send_ms=(p[-1][3]-p[0][2])/1e6,observed_min_gap_ms=min(gaps)/1e6,below_3_9_ms=sum(x<3900000 for x in gaps),original_gap_test=min(gaps)>=3900000)
def evidence(t):
 f=t/'tool-depth-host.json'
 assert read(f)==dict(app='da3947f5f41a294cc4b085148ab7087afcd41400801ceee0605d4296d609c747',response='e16d0f5b739849f5ce9959e571c45ae8cbdb2a1ddbf2542d2d4dd152ac8b29f9',source='91439c117d79490a6068fffdc52c868ec7ed80e6e0463f64f8788a80c0e33e73',min_bytes=16384,bytes=4096,pause_ms=4)
 rows=[json.loads(l)for l in(t/'tool-depth-v190.jsonl').read_text().splitlines()]
 by_id={r['command']:r for r in rows};seen=set();result=[]
 assert len(rows)==len(by_id)
 for b in ('box-01','box-02'):
  for g in read(t/b/'gate-window.json'):
   if not(g.get('single_staged')and ':tool:'in g['reference']and g['size']>=16384):continue
   ref=g['reference'];assert ref not in seen
   result.append(dict(check(g,by_id[ref]),box=b));seen.add(ref)
  assert sum(i['box']==b and i['task']=='Release'for i in result)==2
 assert seen==set(by_id)
 return result
def test():
 r={'command':'x:tool:0','size':16384,'sequence':12,'sha256':'ab'*32,'pieces':[[4096*i,4096,1000+3650000*i,1001+3650000*i]for i in range(4)]}
 g=dict(single_staged=True,reference=r['command'],mode='kernel',task='Release',buffer_released=True,allowed=True,runtime_ack=True,post_request_motion=True,host_request_ns=1,host_capture_ns=2,host_serve_ns=3,age_upper_ns=1500000000,generation=1,expected_generation=1,sha256=r['sha256'],sequence=12,size=16384)
 assert check(g,r)['below_3_9_ms']==3 and not check(g,r)['original_gap_test']
 bad=[(dict(g,**{k:v}),r)for k,v in dict(age_upper_ns=1500000001,reference='wrong',allowed=False,runtime_ack=False,host_capture_ns=0,generation=2,sequence=11,mode='other',buffer_released=False,sha256='00'*32).items()]
 bad.extend([(g,dict(r,pieces=r['pieces'][:-1])),(g,dict(r,pieces=[r['pieces'][0],[4096,4096,1000,1001],*r['pieces'][2:]]))])
 for a,b in bad:
  try:check(a,b)
  except AssertionError:pass
  else:raise AssertionError('invalid provenance accepted')
 print('negative cases rejected',len(bad))
if __name__=='__main__':test()
