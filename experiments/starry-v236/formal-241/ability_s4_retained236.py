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


sys.path[:0]=[str(S.resolve()),str(W.resolve())]
from audit_full_s4 import common_activity, reports
from native_s4_route_block import call_pressure_windows
def verify(t,arm):
 job=read(t/'registered.json');root=B/job['parent'];c=job['ability'];a=read(root/'formal-start.json')
 assert a['resources']==(m['resources'] if arm=='v236'else dict(m['resources'],vcpu=1))
 if arm=='v236':assert a['kernel']==m['kernel']
 released=read(root/'exp_a/scene-release.json')
 assert released['guest_released'] and released['scene_released']and released['guest_pid']==a['guest_pid']
 file,=t.glob('*-block.json');z=read(file);assert job['directory']==t.name and z['ability']==c and z['formal']and z['group']=='Opt1+Opt2'
 calls=z['calls'];assert len(calls)==len({x['invocation']for x in calls})==30
 start=read(t/'start.json');scene,generation=start['scene'],start['generation']
 assert z['scene']==scene and z['generation']==generation
 lo=calls[0]['begin_ns'];hi=calls[-1]['end_ns']
 trace=reports(t/'trajectory.jsonl')
 assert trace[0]['t_ns']<=lo<hi<=trace[-1]['t_ns']and all(x['instance_id']==scene and x['generation']==generation for x in trace)
 mm=1000*max(math.dist(x['base_pos'],trace[0]['base_pos']) for x in trace)
 assert mm<=1 and math.isclose(mm,z['max_base_displacement_mm'],abs_tol=1e-7)
 posts=root/'host-command-receipts.jsonl'
 assert not z['host_motion']and not (posts.exists() and any(lo<=x['received_ns']<=hi for x in reports(posts)))
 streams={}
 for k,phase in [('cpu','working'),('planning','working'),('buffer','holding'),('browser',None)]:
  d=t/('background-'+k);last=read(d/'end.json');assert last['released'] if phase else last['closed'] and last['ok']
  streams[k]=[x for x in reports(d/'samples.jsonl')if phase is None or x.get('phase')==phase]
 windows=call_pressure_windows(calls,streams)
 assert windows==z['call_pressure_windows']
 common=common_activity(dict(execution_id=t.name,skill_name=c+' repeated calls',submit_monotonic_ns=lo,terminal_observed_monotonic_ns=hi),streams)
 assert json.loads(json.dumps(common))==z['common_block_overlap']
 before=read(t/'counters-before.json');after=read(t/'counters-after.json')
 delta={k:after[k]-b for k,b in before.items()if k.startswith(('jobs_','smp_ai_','smp_sensor_','sc_pf_','accel_worker_'))or k in ('accel_terminal','buffer_imported_objects','vision_frame_accepts')}
 workers=read(t/'foreground-workers.json')
 sched=read(t/'scheduler-window.json')if(t/'scheduler-window.json').exists()else[]
 assert len(sched)==(30 if c in ('LocateObject','CaptureRGBD')else 0)
 assert len(workers)==z['foreground_jobs']==(30 if c=='PlanRoute'else 0)
 assert z['background_jobs']==read(t/'background-planning/end.json')['last']['jobs']>0
 assert all(v==delta[k]==len(workers)+z['background_jobs']for k,v in z['queue_counts'].items()) and before['accel_used_slots']==after['accel_used_slots']==0
 rows=[]
 for n,(x,h)in enumerate(zip(calls,windows),1):
  p=t/f'call-{n:02}.json';q=t/f'submission-{n:02}.json';raw=read(p);sub=read(q);api=raw['response'];inv=x['invocation']
  assert api['debug_id']==h['invocation']==inv and api['status']==x['status']=='succeeded'and x['framework_task']==api['debug']['framework_task_id']
  assert x['index']==sub['index']==n and sub['scene']==scene and sub['generation']==generation
  assert x['begin_ns']==raw['start_ns']<raw['end_ns']==x['end_ns'] and math.isclose(x['latency_s'],(raw['end_ns']-raw['start_ns'])/1e9)
  row=dict(group=arm,case=c,ordinal=n,invocation=inv,framework=x['framework_task'],host_s=x['latency_s'],api_s=api.get('elapsed_s'),window_verified=h['verified'],call_sha=sha(p),submission_sha=sha(q),path=str(p))
  for k,sam in h['samplers'].items():
   row[k+'_inside']=sam['inside'];row[k+'_bracketed']=sam['bracketed'];row[k+'_stable']=sam.get('owner_stable')
  if sched:
   ev,=[y for y in sched if y['invocation']==inv]
   assert ev['registered']and ev['unregistered'] and ev['task']==c
   row.update(cpu_ms=(ev['after_cpu_ns']-ev['before_cpu_ns'])/1e6,exhausted=ev['after_cbs_exhaustions']-ev['before_cbs_exhaustions'])
  if c=='GetRobotState':assert x['physics']['verified']
  elif c=='CaptureRGBD':
   proof=read(root/'sensor-series'/f'{n:02}-CaptureRGBD'/'verified-camera-artifacts.json')
   frames=[y for y in read(t/'vision-window.json')if y['invocation']==inv]
   assert x['capture']['artifacts_verified']and x['capture']['reservation_verified']and len(frames)==2 and proof['execution']==inv
   assert {y['sensor']for y in frames}=={'camera.depth','camera.rgb'}
   for y in frames:
    assert y['scene']==scene and y['generation']==generation and proof['published_sha256'][Path(y['artifact']).name]==y['sha256']
    row[y['sensor']+'_digest']=y['sha256']
  elif c=='LocateObject':
   g,=[y for y in read(t/'gate-window.json')if y['invocation']==inv]
   loc=x['location']
   assert g['scene']==scene and g['generation']==generation and g['allowed']and g['buffer_released'] and g['mode']=='kernel'
   assert g['sha256']==loc['depth_sha256']and g['sequence']==loc['gate_sequence']and g['buffer_handle']==loc['buffer_handle']
   assert loc['gate_verified'] and loc['physics_verified'] and loc['reservation_verified']and 0<loc['depth_age_upper_ns']==g['age_upper_ns']<=1500000000
   row.update(gate_ms=g['age_upper_ns']/1e6,depth=g['sha256'],sequence=g['sequence'])
  else:
   assert c=='PlanRoute' and x['worker_verified']
   j,=[a for a in workers if a['invocation']==inv]
   assert j['task']==c and j['terminal']==3 and j['reaped']and j['callback_cpu_ns']>0
   row.update(callback_ms=j['callback_cpu_ns']/1e6)
  rows.append(row)
 from register_s4_route import rows_for
 assert common['verified'] and all(z[k]for k in ('api_verified','stable_physical_trace','queue_balanced','drained','browser_closed'))
 official=rows_for(root,t,job,z,True)
 assert len(official)==30
 for h,row in zip(official,rows):
  assert h['invocation']==row['invocation'] and h['group_round']==row['ordinal'] and h['functional_verified'] and h['block_verified']and h['scene_released']and h['submitted']
  assert h['passed']==h['all_four_sampled_inside']==row['window_verified']
  row.update(passed=h['passed'],functional=h['functional_verified'],block=h['block_verified'])
 assert z['passed']==all(v['passed']for v in rows)
 if not z['passed']:
  assert arm=='v236'and not read(root/('priority-verdict.json'))['returncode']==0
  assert read(root/'priority-verdict.json')['released']and read(root/'priority-verdict.json')['returncode']==1
 return dict(arm=arm,case=c,directory=t.name,parent=root.name,frames=len(trace),max_mm=mm,span_s=(hi-lo)/1e9,shared_s=common['common_window_s'],background=z['background_jobs'],source=str(file),sha=sha(file),trace_sha=sha(t/'trajectory.jsonl'),**delta),rows
def main(n):
 assert 0<=n<=4
 cases=read(D/'matrix.json')['slots'][-5:-1];blocks=[];calls=[]
 for j,k in enumerate(cases[:n or 4],1):
  prev,items=verify(B/k['control'],'原联合')
  blocks.append(prev);calls+=items
  print(prev['case'],round(prev['shared_s'],2),round(st.median(x['host_s']for x in items),3))
  if not n:continue
  a=read(D/'accepted'/(k['id']+'.json'));t=B/a['directory']
  assert a['slot']==k['id']and a['verified']and a['formal'] and a['released'] and a['kernel']==m['kernel']and a['resources']==m['resources']
  block,items=verify(t,'v236');assert block['parent']==a['parent']and block['case']==prev['case']
  assert a['evidence'][block['source']]==block['sha']
  proof=t/'v217a-reviewed.json';assert sha(proof)==a['evidence'][str(proof)]
  assert [(q['ordinal'],q['invocation'])for q in read(proof)['rows']]==[(q['ordinal'],q['invocation'])for q in items]
  assert a['results']==[[i,j,r['passed']]for (i,j,_),r in zip(k['refs'],items)]
  assert all(x['passed']==y['passed']for x,y in zip(read(proof)['rows'],items))
  blocks.append(block);calls+=items
  print(block['arm'],block['case'],len(items),block['frames'],round(block['shared_s'],2),round(st.median(x['host_s']for x in items),3))
 assert len({r['invocation']for r in calls})==len(calls)
 if n:
  for label,rows in [('分块',blocks),('逐调用',calls)]:
   fields=sorted(set().union(*(r.keys()for r in rows)))
   table(D/f'满载能力-前{n}目录{label}核验.csv',[{k:r.get(k,'')for k in fields}for r in rows])
if __name__=='__main__':main(int(sys.argv[1]))
