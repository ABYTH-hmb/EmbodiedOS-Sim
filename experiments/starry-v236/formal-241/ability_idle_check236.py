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


def readtrial(p,index,rnd,case,kernel=None):
 h=read(p)
 assert h['formal'] and h['group']=='Opt1+Opt2'and h['group_round']==rnd
 assert index==3 or h['ability']==case
 assert h['invocation'] and h['framework_task'] and h['elapsed_s']>0
 if kernel:assert h['kernel']==kernel
 duration=h['elapsed_s']
 passed=h['passed']
 n=h.get('trajectory_samples',h.get('physical_samples'))
 if passed:
  assert n>0 and h['status']=='succeeded'and all(v for key,v in h.items()if key.endswith('_ok'))
  if index==3:assert h['grants']==h['finishes']==h['terminal']==1 and h['worker_verified']and h['max_base_mm']<=1
  if case in ['PlanRoute','GenerateCandidates','GetRobotState','CaptureRGBD','LocateObject']:assert h['host_commands']==0
  if case=='CaptureRGBD':assert h['pixel_hashes'] and h['buffer_imports']>0
  if case=='LocateObject':assert h['source_sha256']
  if case=='GenerateCandidates':assert h['candidate_ids']and h['source_verified']
  if case=='MoveToPosture':assert h['host_linked']and h['host_commands']>=1
  if case=='SetOpening':assert h['motion_ok'] and h['host_commands']>=1
 return dict(status=h['status'],passed=passed,invocation=h['invocation'],framework=h['framework_task'],elapsed_s=duration,samples=n,commands=h['host_commands'],imports=h.get('buffer_imports'),callback_ns=h.get('callback_cpu_ns'),source=str(p),sha256=sha(p))
def main(n):
 assert 0<=n<=36
 slots=[x for x in read(D/'matrix.json')['slots'] if x['stage']=='abilities-idle']
 labels=csvr(D/'能力实验-正式目录与轮次映射.csv')
 pool={(r['slot'],int(r['index']),int(r['round'])):r for r in labels if r['load']=='idle'}
 assert len(slots)==36 and len(pool)==210
 baseline={};seen=set();out=[]
 for x in slots:
  for i,j,ref in x['refs']:
   v=pool[x['id'],i,j];assert v['reference']==ref
   p=B/ref/('s1-result.json'if i==3 else 'result.json')
   h=readtrial(p,i,j,v['case']);assert h['invocation'] not in seen
   seen.add(h['invocation']);baseline[x['id'],i,j]=h
 assert len(seen)==210
 if not n:print('historical',collections.Counter(r['case'] for r in pool.values()),len(seen));return
 for x in slots[:n]:
  slot=x['id'];a=read(D/'accepted'/(slot+'.json'));t=B/a['directory']
  assert a['slot']==slot and a['formal'] and a['verified'] and a['released'] and a['kernel']==m['kernel']and a['resources']==m['resources']
  assert a['dispatch'].startswith(slot+'-') and not (D/'pending'/(a['dispatch']+'.json')).exists()
  def checked(p):
   assert a['evidence'][str(p)]==sha(p)
   return read(p)
  proof=checked(t/'v221d-reviewed.json');live=checked(t/'exp_a/measured-vcpus.json')
  r=checked(t/'exp_a/scene-release.json');f=checked(t/'formal-start.json');v=checked(t/'priority-verdict.json')
  assert f['resources']==m['resources'] and f['kernel']==proof['kernel']==m['kernel'] and proof['verified']
  assert f['guest_pid']==live['pid']==r['guest_pid'] and live['vcpu_handles']==['0','1'] and r['scene_released'] and r['guest_released'] and v['released']
  assert v['directory']==t.name==proof['directory'] and proof['slot']==x['control'] and not proof['power']['count']
  assert sha(t/'exp_a/scene-release.json')==proof['release']
  prior=read(B/x['control']/'formal-start.json')
  assert prior['resources']==dict(m['resources'],vcpu=1)
  assert all(f[q]==prior[q]for q in ('gate','mechanisms','layout','seed','ablation','load','delay_ms'))
  reviews={(k['index'],k['ordinal']):k for k in proof['rows']}
  results={(i,j):passed for i,j,passed in a['results']}
  assert len(reviews)==len(results)==len(x['refs'])==len(proof['rows'])==len(a['results'])
  for i,j,ref in x['refs']:
   k=reviews[i,j];case=pool[slot,i,j]['case'];h=baseline[slot,i,j];assert k['case']==case
   src=t/'s1-result.json' if i==3 else t/ref.split('/',1)[1]/'result.json'
   assert Path(k['source'])==src and sha(src)==a['evidence'][str(src)]==k['sha256']
   q=readtrial(src,i,j,case,m['kernel'])
   assert q['passed']==results[i,j] and all(q[y]==k[y]for y in ('framework','invocation','elapsed_s','passed'))
   assert q['invocation'] not in seen;seen.add(q['invocation'])
   out.append(dict(slot=slot,case=case,index=i,ordinal=j,**q,prior_elapsed_s=h['elapsed_s'],prior_passed=h['passed'],prior_invocation=h['invocation'],prior_source=h['source'],prior_sha256=h['sha256']))
 assert len(seen)==210+len(out)
 table(D/f'空闲能力-前{n}目录逐项复核.csv',out)
 print(len(out),sum(y['passed'] for y in out))
 for case in sorted({y['case'] for y in out}):
  sub=[y for y in out if y['case']==case]
  print(case,len(sub),*[round(st.median(y[q]for y in sub),4)for q in ('prior_elapsed_s','elapsed_s')])
if __name__=='__main__':main(int(sys.argv[1]))
