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

import subprocess,tempfile,statistics
gate=Q/'placement-entry-v96/joint/managed_gate.py'
def checkpatch(label,original):
 with tempfile.TemporaryDirectory(prefix='candidate266-') as tmp:
  for rel,p in original.items():
   out=Path(tmp)/rel;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(p.read_bytes())
  cmd=['patch','--batch','--fuzz=0','-s','-p1','-i',str(D/label/'against-v236.patch')]
  subprocess.run(cmd,cwd=tmp,check=True)
  for rel,p in original.items():assert sha(Path(tmp)/rel)==sha(D/label/p.name)
  subprocess.run(cmd+['-R'],cwd=tmp,check=True)
  for rel,p in original.items():assert sha(Path(tmp)/rel)==sha(p)
checkpatch('scope1',{'platform/semantic/internal/tool/builtin/plan_suggest.go':src})
checkpatch('deadline1',{'semantic_robot_sdk_r1pro/backends/mujoco.py':sdk,'r1pro_abilities/managed_gate.py':gate})
m=read(D/'deadline1/manifest.json');assert m['original_gate']==sha(gate) and m['original']==sha(sdk) and m['candidate']==sha(D/'deadline1/mujoco.py') and m['candidate_gate']==sha(D/'deadline1/managed_gate.py')
m=read(D/'scope1/manifest.json');assert m['original']==sha(src) and m['candidate']==sha(D/'scope1/plan_suggest.go')
assert src.read_text().split('ParametersJSON:',1)[1]==(D/'scope1/plan_suggest.go').read_text().split('ParametersJSON:',1)[1]
assert read(R/'nl172/overlay.json')['Replace'][str(Path('platform/semantic/internal/tool/builtin/plan_suggest.go').resolve())]==str(src.resolve())
f=C/'formal-241';status=read(C/'正式状态.json');seal=read(C/'已锁版.json')
assert seal['kernel'].startswith('5541b1886edefa4f')and not any('/candidate-266/'in k for k in seal['evidence'])
summary=dict(checked=now(),formal_kernel=seal['kernel'],formal_phase=status['phase'],formal_slot=status['slot'],patch_apply_and_revert=True)
models=[];wire=[];ids=set()
for v in ['base','scope1']:
 for i in range(1,6):
  p=D/'plan-tests'/('%s-%02d'%(v,i));r=read(p/'result.json')
  assert read(p/'start.json')['source']==sha(src if v=='base'else D/'scope1/plan_suggest.go')
  assert r['returned_model']=='deepseek-flash' and r['http']==200 and r['response_id'] and r['response_id']not in ids
  ids.add(r['response_id']);models.append(dict(group=v,trial=i,elapsed_s=r['elapsed'],tokens=r['tokens'],ref_pass=r['ok'],**r['refs'],tasks=r['tasks'],digest=r['digest']))
 subset=models[-5:];summary[v]=dict(ref_pass=sum(x['ref_pass']for x in subset),slot=sum(x['slot_ref']for x in subset),object=sum(x['object_ref']for x in subset),median_s=statistics.median(x['elapsed_s']for x in subset),median_tokens=statistics.median(x['tokens']for x in subset))
assert all(read(D/'plan-negative'/(x+'.json'))['ok']for x in ('alternate','missing','ambiguous'))
for v in ['base','deadline1']:
 folders=[D/'wire-tests'/('stall-control01'if v=='base'else 'stall-candidate01')]+[D/'wire-tests'/('repeat-%d-%s'%(n,v))for n in range(2,6)]
 ages=[];requests=[];stalls=[];residuals=[]
 for i,p in enumerate(folders,1):
  end=read(p/'result.json');start=read(p/'start.json')
  assert end['variant']==v and start['sdk']==sha(sdk if v=='base'else D/v/'mujoco.py') and end['duplicate_refused'] and end['wrong_generation_refused']
  for j in range(5):
   z=read(p/('read-%02d.json'%j));assert z['within_limit']and z['size']==27070 and z['kind']=='posture'
   ages.append(z['age_ms']);requests.append(z['request_ms']);residuals.append(z['request_ms']-z['host_ms'])
   wire.append(dict(group=v,pair=i,seq=j+1,kind='normal',age_ms=z['age_ms'],request_ms=z['request_ms'],host_ms=z['host_ms'],stall_ms='',sha256=z['sha256']))
  fault=read(p/'stall.json');stalls.append(fault['elapsed_ms'])
  if v=='deadline1':
   assert fault['hold_confirmed']and fault['age_guard']['read_bytes']==2048 and fault['age_guard']['expired_ns']>=fault['age_guard']['end_ns']
  else:assert fault['stale_upper'] and fault['received_bytes']==27070
  wire.append(dict(group=v,pair=i,seq='',kind='stall',age_ms='',request_ms='',host_ms='',stall_ms=fault['elapsed_ms'],sha256=''))
 summary[v+'-wire']=dict(samples=len(ages),age_ms=statistics.median(ages),age_peak=max(ages),read_ms=statistics.median(requests),outside_ms=statistics.median(residuals),stall_ms=statistics.median(stalls),stall_range=[min(stalls),max(stalls)])
assert len({r['sha256']for r in wire if r['kind']=='normal'})==1
summary['recovery']=read(D/'wire-tests/recovery01/result.json')
savecsv(D/'首案逐次.csv',models);savecsv(D/'视觉逐次.csv',wire);save(D/'复核.json',summary);print(summary)
