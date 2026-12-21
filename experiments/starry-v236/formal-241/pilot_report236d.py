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
def verify_xy(trajectory,ph,result):
 # Replay each source formula exactly. common.py uses sqrt while settling.py uses hypot.
 with trajectory.open('rb') as stream:
  stream.seek(max(0,trajectory.stat().st_size-16384))
  last=json.loads(stream.read().splitlines()[-1])
 a,b=last['tote_pos'],last['slot_pos']
 assert last['tote_observed'] and a==ph['end_tote_pos_m'] and b[:2]==[1.19,1.29]
 dx,dy=a[0]-b[0],a[1]-b[1]
 assert ph['end_place_err_xy_mm']==1000.0*math.sqrt(dx**2+dy**2) and 0<=ph['end_place_err_xy_mm']<=5
 assert result['final_xy_mm']==1000*math.hypot(dx,dy) and 0<=result['final_xy_mm']<=5
def write_once(p,body):
 if p.exists():assert p.read_text()==body
 else:
  with p.open('x')as f:f.write(body)
def write_table(p,rows):
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 write_once(p,chr(0xfeff)+buf.getvalue())
G=next(C.parent.glob('*五组实验与优化复验全指标*数据.csv'))
cells=[x for x in read(W/'formal-matrix.json')['formal_cells']if x['group']=='Opt1+Opt2']
d=C/'formal-241';v=read(C/'已锁版.json');results=[];used=set()
for f in sorted((d/'accepted').glob('pilot-drop-*.json')):
 ar=read(f);t=B/ar['directory'];j=len(results)+1;box=t/'box-01';tr=box/'transport/round-01';strict=(j!=7)
 if strict:r=read(t/'result.json');z=read(t/'v214a-reviewed.json')
 else:
  assert sha(f)=='bd67b4c8211e6f876abecf0b2ef2bcf482a7c5906657c34c79ef99e253e881aa'
  diag=d/'failure-pilot007/physical-and-failure.json';au=d/'proofs'/(ar['dispatch']+'.json')
  for item in (diag,au,t/'measurement.json'):assert ar['evidence'][str(item)]==sha(item)
  r=read(diag);z=read(au);assert r['physical_success']and z['passed']is False
  assert r['checks']==read(t/'measurement.json')['checks']and not r['checks']['jaw']and not r['checks']['reports']
 pr=read(t/'formal-start.json');rel=read(t/'exp_a/scene-release.json');obs=read(t/'grasp-observation.json');ai=read(tr/'result.json')['s3_live_ai']
 assert ar['formal']and ar['released']and ar['verified']and ar['results']==[[36,j,strict]] and r['group_round']==j and z['round']==j and z['verified']
 assert ar['kernel']==pr['kernel']==v['kernel']==z['kernel'] and ar['resources']==pr['resources']==v['resources'] and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']
 assert rel['scene_released']and rel['guest_released']and r['injected']and r['passed']is strict and not r['duplicate_violations']and len(r['checks'])==20
 assert {k for k,vv in r['checks'].items()if not vv}==(set()if strict else {'jaw','reports'})
 assert obs['terminal_verified']and obs['disconnected']and obs['reconnected']and obs['final_status']=='completed'and obs['execution_id']==z['execution']==r['grasp']
 assert ai['observed_workflow_status']==ai['status']=='completed'and ai['model']=='deepseek-flash'and r['model_calls']>0
 steps=[x for task in ai['tasks']for x in task['subtasks']]
 assert [x['status']for x in steps]==['completed']*4 and [x['execution_id']for x in steps]==r['executions']
 assert len(set(r['executions']))==4 and used.isdisjoint(r['executions']);used.update(r['executions'])
 verify_xy(tr/'s3-trajectory.jsonl',ai['physical'],r)
 assert ai['physical']['end_grippers_released']and r['max_lift_m']>=.08 and r['held_s']>=1 and r['released_s']>=1 and {k for k,vv in r['jaws'].items()if not vv}==(set()if strict else {'SetOpening'})
 assert read(box/'lift-audit.json')['transport_verified']and read(box/'motion-check.json')['verified']and not read(box/'clock-audit.json')['requires_review']
 b1=read(box/'before.json')['counters'];a1=read(box/'after.json');sched=read(box/'scheduler-window.json');gate=read(box/'gate-window.json')
 delta={k:a1[k]-b1[k] for k in a1 if k.startswith(('jobs_','smp_ai_','smp_sensor_','sc_pf_')) or k in r['counters']}
 assert all(delta[k]==val for k,val in r['counters'].items()) and all(x['mode']=='kernel' for x in gate)
 assert delta['jobs_completed']==r['periods']==r['jobs'] and sum(x['allowed'] for x in gate)==r['measurements']['allowed_gates']
 results.append(dict(round=j,passed=strict,injected=r['injected'],original_grasp=r['checks']['original_grasp'],duplicate_violations=r['duplicate_violations'],failed_checks=[k for k,vv in r['checks'].items() if not vv],ids=r['executions'],grasp=r['grasp'],elapsed_s=r['duration_s'],reconnect_s=r['reconnect_s'],map_error_mm=r['map_error_mm'],ttfp_s=ai['ttfp_s'],ttfm_s=ai['ttfm_s'],held_s=r['held_s'],released_s=r['released_s'],lift_mm=r['max_lift_m']*1000,final_xy_mm=r['final_xy_mm'],model_calls=r['model_calls'],command_count=r['command_count'],gate=len(gate),gate_allowed=sum(x['allowed']for x in gate),control_exhaustions=sum(x['after_cbs_exhaustions']-x['before_cbs_exhaustions']for x in sched if x['scope']=='control_period'),**delta))
import math,statistics as stat
def pilot_traj(t):
 first=last=None;peak=-1e10
 count=both=raised=observed=0
 prev=None;lost=0
 with (t/'box-01/transport/round-01/s3-trajectory.jsonl').open()as f:
  for line in f:
   r=json.loads(line)
   if first is None:first=r
   if prev is not None and r['t_ns']<prev:lost+=1
   count+=1;prev=r['t_ns']
   if not r.get('tote_observed'):continue
   observed+=1
   lift=r['tote_pos'][2]-first['tote_pos'][2]
   peak=max(lift,peak)
   if r['left_contact']and r['right_contact']:
    both+=1
    if lift>=.08:raised+=1
   last=r
 return dict(samples=count,observed=observed,bilateral=both,bilateral_raised=raised,observed_lift_mm=peak*1000,observed_xy_mm=1000*math.dist(last['tote_pos'][:2],last['slot_pos'][:2]),released=not last['left_contact']and not last['right_contact'],clock_backsteps=lost)
for r in results:
 i=r['round'];f=d/'accepted'/f'pilot-drop-{i:03}.json';t=B/read(f)['directory']
 rec=d/'pilot-traces'/f'round-{i:02}.json'
 rec.parent.mkdir(exist_ok=True)
 if rec.exists():
  prv=read(rec);assert prv['receipt']==sha(f)
  raw=prv['trajectory']
 else:raw=pilot_traj(t)
 assert raw['bilateral_raised'] and raw['released'] and abs(raw['observed_xy_mm']-r['final_xy_mm'])<.0001 and abs(raw['observed_lift_mm']-r['lift_mm'])<.001 and not raw['clock_backsteps']
 write_once(rec,json.dumps(dict(receipt=sha(f),trajectory=raw),ensure_ascii=False,indent=2))
 r['physical_trace']=raw
n=len(results);assert 7<=n<=10 and len(used)==4*n
refname=f'断线重连正式-{n}轮'
write_once(d/(refname+'逐项核验.json'),json.dumps(dict(kernel=v['kernel'],resources=v['resources'],formal_only=True,n=n,rows=results),ensure_ascii=False,indent=2))
labels=['Linux','Fair','Opt1','Opt2','Opt1+Opt2']
orig=sorted(cells[36]['trials'],key=lambda x:x['group_round'])
assert len(orig)==10 and all(x['passed']and x['injected'] and not x['duplicate_violations']for x in orig)
def values(rr):
 assert all(x['injected'] for x in rr)
 out=[100*sum(x['injected'] for x in rr)/len(rr),100*sum((x['original_grasp']if 'original_grasp'in x else x['checks']['original_grasp'])for x in rr)/len(rr),100*sum(x['duplicate_violations']==0 for x in rr)/len(rr)]
 for k in ['reconnect_s','map_error_mm','final_xy_mm']:
  vals=[x[k]for x in rr if k!='final_xy_mm'or x['passed']];out.extend([stat.median(vals),max(vals)])
 return out
hist=[r for r in csvr(G)if r['行号'] in {str(i)for i in range(309,318)}];assert [int(x['行号'])for x in hist]==list(range(309,318))
table=[]
for x,baseline,part,cur in zip(hist,values(orig),values(orig[:n]),values(results)):
 assert math.isclose(float(x['Opt1+Opt2']),baseline,rel_tol=1e-9)
 row={k:x[k] for k in ['行号','指标','单位','方向']+labels}
 sign={'高优':1,'低优':-1}[x['方向']]
 gap=cur*sign-max(sign*float(x[k])for k in labels[1:])
 row.update({'已归档轮数':n,'本版统计样本数':n if int(x['行号'])<316 else sum(u['passed']for u in results),'本版严格通过':sum(u['passed']for u in results),'原联合前同轮':part,'双核v236':cur,'相对原联合前同轮差值':cur-part,'对四组最佳':'未收齐' if n<10 else '持平' if abs(gap)<1e-10 else '领先' if gap>0 else '落后'})
 table.append(row)
write_table(d/(refname+'九项对照.csv'),table)
def total(k):return sum(x[k]for x in results)
raw=[r['physical_trace'] for r in results]
print('F2',n,'exec',len(used),'samples',sum(x['samples']for x in raw),'raised_contact',sum(x['bilateral_raised']for x in raw))
print('totals',{k:total(k)for k in ('jobs_completed','jobs_cpu_caliber','jobs_over_budget','jobs_wall_fallback','control_exhaustions','sc_pf_pages','sc_pf_errors','smp_ai_moved','smp_ai_restored','smp_sensor_relocated','smp_sensor_restored','gate','gate_allowed','vision_frame_rejects')})
print('vs joint same rounds',[(x['行号'],round(x['双核v236'],6),round(x['原联合前同轮'],6))for x in table[3:]])
print('duration',stat.median(r['elapsed_s']for r in results),stat.median(r['duration_s']for r in orig[:n]))
