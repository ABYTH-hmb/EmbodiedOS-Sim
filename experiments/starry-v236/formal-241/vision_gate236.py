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

import io
D=C/'formal-241';m=read(C/'已锁版.json');keyset=['Linux','Fair','Opt1','Opt2','Opt1+Opt2'];series=[318,319,320,321,418]
def once(p,value):
 if p.exists():assert p.read_text()==value
 else:
  with p.open('x')as h:h.write(value)
def table(p,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 once(p,chr(0xfeff)+b.getvalue())
import statistics as st

sys.path[:0]=[str(S.resolve()),str(W.resolve()),str((B/'D2-hwaccel-verification').resolve())]
from native_s4_design_chain import pressure_streams
from vision_buffer_samples import with_witnesses
from audit_full_s4 import common_activity
def audit(sid,ar,row):
 t=B/ar['directory'];v=read(t/'measurement.json');r=read(t/'result.json')
 w=read(t/'v220a-reviewed.json');rel=read(t/'exp_a/scene-release.json');start=read(t/'formal-start.json')
 assert r['directory']==t.name==row['directory']==w['directory'] and ar['verified']and ar['released']and ar['formal']
 assert ar['kernel']==start['kernel']==w['kernel']==m['kernel'] and start['resources']==m['resources']==ar['resources']
 assert read(t/'qemu-identity.json')['vcpu_handles']==['0','1']and rel['scene_released']and rel['guest_released']
 assert ar['slot']==sid and ar['results']==[[w['case'],w['round'],w['passed']]]and w['verified']and v['passed']==w['passed']==r['passed']
 assert all(sha(Path(k))==x for k,x in ar['evidence'].items()if Path(k).stat().st_size<=5000000)
 assert sha(t/'original-audit.json')==r['review']
 variant=r['variant'];stale=variant in ('kernel','user');assert stale or variant=='standard'
 assert row['variant']==variant and r['group_round']==w['round'] and r['load']==row['load']
 g,=read(t/'gate-window.json');frame,=[x for x in read(t/'vision-window.json')if x['sensor']=='camera.depth']
 assert g['invocation']==w['execution']==r['execution']and g['capture_invocation']==frame['invocation']==r['capture']
 assert g['published_sha256']==g['sha256']==frame['sha256'] and g['published_artifact']==frame['artifact']
 assert all(g[k]==frame[k]for k in ('scene','sequence','generation','robot','sensor','size','host_capture_ns'))
 assert g['allowed']==(0<=g['age_upper_ns']<=1500000000)and math.isclose(g['age_upper_ns']/1e6,r['age_ms'])
 if stale:
  assert g['mode']==variant and g['injected_ms']==2200 and g['age_lower_ns']>=2200000000 and g['hold_confirmed']and not g['allowed']and r['status']=='failed'
  assert not r['accepts']and r['rejects']==int(variant=='kernel')
 else:assert g['mode']=='kernel'and r['status']==('succeeded' if g['allowed']else'failed')
 trace=[json.loads(x) for x in (t/'trajectory.jsonl').read_text().splitlines()]
 assert len(trace)==r['trajectory_samples']
 assert not (t/'host-command-receipts.jsonl').exists()or not (t/'host-command-receipts.jsonl').stat().st_size
 drift=max(math.dist(x['base_pos'],trace[0]['base_pos'])for x in trace)*1000
 assert math.isclose(drift,r['max_base_mm'],abs_tol=1e-8)
 bf=read(t/'counters-before.json');af=read(t/'counters-after.json')
 delta={k:af[k]-bf[k]for k in bf if k.startswith(('smp_ai_','smp_sensor_','sc_pf_','jobs_'))or k in r['counters']}
 assert all(delta[k]==x for k,x in r['counters'].items())
 counts=[];common=v.get('common')
 if row['load']=='S4':
  streams=with_witnesses(t,pressure_streams(t));b,e=common['step_ns']
  step=dict(execution_id=r['execution'],skill_name=common['skill'],submit_monotonic_ns=b,terminal_observed_monotonic_ns=e)
  rec=common_activity(step,streams);assert json.loads(json.dumps(rec))==common
  lo,hi=common.get('common_host_ns',[0,0])
  counts=[dict(start_ms=(z['host_request_ns']-b)/1e6,end_ms=(z['host_received_ns']-b)/1e6,inside=lo<=z['host_request_ns']<=z['host_received_ns']<=hi,**{k:z['sample'][k]for k in ('snapshot','status','glb','streamBytes')})for z in streams['browser']if b<=z['host_request_ns']<=z['host_received_ns']<=e]
 return dict(slot=sid,directory=t.name,round=w['round'],execution=r['execution'],capture=r['capture'],status=r['status'],passed=r['passed'],checks=v['checks'],case=v['cases'][0],load=r['load'],variant=variant,frame_sha=frame['sha256'],sequence=frame['sequence'],gate=g['mode'],allowed=g['allowed'],age_ms=r['age_ms'],age_lower_ms=r['age_lower_ms'],elapsed_ms=r['elapsed_ms'],hold_ms=r.get('hold_ms'),drift_mm=drift,frames=len(trace),delta=delta,common=common,browser=counts)
def main():
 reg=read(D/'vision220/vision.json')['runs'];seen=set()
 for start in (0,20,30,40,60,70):
  rows=[]
  for ix in range(start,start+10):
   sid=f'vision-{ix+1:03}';p=D/'accepted'/(sid+'.json')
   if not p.exists():break
   x=audit(sid,read(p),reg[ix])
   assert x['execution']not in seen and x['capture']not in seen
   seen.update([x['execution'],x['capture']]);rows.append(x)
  if not rows:continue
  stem=f"视觉-{x['load']}-{x['variant']}-{len(rows)}轮"
  once(D/(stem+'逐项核验.json'),json.dumps(dict(kernel=m['kernel'],resources=m['resources'],rows=rows),ensure_ascii=False,indent=2))
  print(stem,sum(z['passed']for z in rows),'passed',[(z['round'],z['status'],round(z['age_ms'],2),[k for k,q in z['checks'].items()if not q])for z in rows])
if __name__=='__main__':main()
