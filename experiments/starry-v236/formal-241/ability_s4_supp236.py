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
from native_s4_candidate_observation import candidate_input,candidate_metrics,candidate_proof
from native_s4_design_chain import pressure_streams
import bisect
tasks=['MoveToPosture','SetOpening','LocateObject','GenerateCandidates']
cases={20:tasks[1],21:tasks[3],22:tasks[0]}
def check(t,g,full):
 a=read(t/'formal-start.json');b=read(t/'before-load.json')['counters'];z=read(t/'measurement.json');u=read(t/'supplement-after.json');after=u['counters'];n=u['streams']
 assert a['resources']==(m['resources'] if g=='v236' else dict(m['resources'],vcpu=1))
 if g=='v236':assert a['kernel']==m['kernel']
 rel=read(t/'exp_a/scene-release.json')
 assert rel['guest_released'] and rel['scene_released'] and a['formal'] and a['load']=='S4' and z['formal']
 assert z['group']=='Opt1+Opt2' and z['protocol']=='matched-s4-supplement-v1' and len(z['calls'])==120 and len(z['rounds'])==30
 assert z['scene']==a['scene']and read(t/'source-request.json')['execution']==z['setup_execution'] and read(t/'source-navigation.json')['execution']['status']=='completed'
 assert z['common_load']['verified']and all(v for k,v in z['checks'].items()if k!='all_rounds')
 bg=read(t/'background-planning/end.json')['last']['jobs']
 assert bg==z['background_jobs']>0
 assert len(n['gate'])==120 and len(n['accel'])==len(n['scheduler'])==60
 assert len({x['buffer_handle']for x in n['gate']})==120 and len({x['job']for x in n['accel']})==60
 assert all(x['allowed']and x['buffer_released'] and x['mode']=='kernel' and x['scene']==z['scene'] and x['generation']==z['generation']and 0<=x['age_upper_ns']<=1500000000 for x in n['gate'])
 assert all(v==after[k]-b[k]for k,v in z['counts'].items())
 for k in ('accel_worker_grants','accel_worker_finishes','accel_terminal'): assert z['counts'][k]==bg+60+len(u['setup']['accel'])
 at=read(t/'supplement-start.json')['counters']
 assert after['vision_frame_rejects']==at['vision_frame_rejects']and after['vision_frame_accepts']-at['vision_frame_accepts']==after['buffer_imported_objects']-at['buffer_imported_objects']==120
 assert all(after[k]==b[k]for k in ('registered','registration_rejects','buffer_used_sensor','buffer_objects','accel_used_slots','buffer_closing_bytes','buffer_job_leases'))
 rows=[];posts=reports(t/'host-command-receipts.jsonl')
 for i,part in enumerate(z['rounds'],1):
  q=t/f'supplement-{i:02}';assert part['index']==i
  steps=[];api={}
  for c in tasks:
   p=q/(c+'.json');r=read(p);v=r['row'];y=api[c]=r['response'];inv=v['invocation'];lo=v['begin_ns'];hi=v['end_ns']
   assert v['task']==c and v['index']==i and inv==y['debug_id']and v['status']==y['status']=='succeeded' and y['debug']['framework_task_id']==v['framework_task'] and lo<hi and v['elapsed_s']>0
   reported=z['calls'][len(rows)];assert v=={k:x for k,x in reported.items()if k!='load'}
   row=dict(group=g,case=c,ordinal=i,invocation=inv,framework=v['framework_task'],begin_ns=lo,end_ns=hi,api_s=v['elapsed_s'],wall_s=(hi-lo)/1e9,terminal=str(p),terminal_sha=sha(p),input_sha=sha(q/(c+'-input.json')))
   jobs=[x for x in n['accel']if x['invocation']==inv];sched=[x for x in n['scheduler']if x['invocation']==inv];gates=[x for x in n['gate']if x['invocation']==inv]
   assert len(jobs)==int(c in (tasks[0],tasks[3])) and len(sched)==int(c in (tasks[0],tasks[2]))
   if jobs:
    job,=jobs;assert job['terminal']==3 and job['reaped']and job['callback_cpu_ns']>0 and job['submitted_ns']<=job['callback_start_ns']<=job['callback_end_ns']<=job['finished_ns']
    row.update(job=job['job'],callback_ms=job['callback_cpu_ns']/1e6)
   if sched:
    ev,=sched;assert ev['registered']and ev['unregistered']and ev['task']==c
    row.update(cpu_ms=(ev['after_cpu_ns']-ev['before_cpu_ns'])/1e6,exhausted=ev['after_cbs_exhaustions']-ev['before_cbs_exhaustions'])
   row.update(gates=len(gates),max_age_ms=max((x['age_upper_ns']/1e6 for x in gates),default=None))
   if c in tasks[:2]:
    commands={inv+':command'} if c==tasks[0]else {inv+':tool:0',inv+':tool:1'}
    active=[x for x in posts if lo<=x['received_ns']<=hi]
    assert len(active)==len(gates)==len(commands)and {x['command']for x in active}==commands=={x['reference']for x in gates}
    assert all(x['runtime_ack'] for x in gates) and all(x['scene']==z['scene'] and x['generation']==z['generation']for x in active)
    if c==tasks[0]:row.update(end_rad=part['arm_end_max_rad'],delta_rad=part['arm_delta_rad'])
    else:row.update(max_jaw_error_mm=max(abs(x-.03)for x in part['jaw_end_m'])*1000)
   elif c==tasks[2]:
    locgate,=gates;loc=part['location'];assert locgate['sha256']==loc['depth_sha256'] and locgate['sequence']==loc['gate_sequence'] and locgate['buffer_handle']==loc['buffer_handle']
    row.update(depth=locgate['sha256'],sequence=locgate['sequence'])
   else:
    payload=read(q/(c+'-input.json'))['input'];located=api[tasks[2]]['debug'];assert payload==candidate_input(located)
    result=candidate_metrics(i,lo,hi,y,payload)
    src=candidate_proof(result,located,n['accel'],n['issued-clearance'],[locgate],loc,z['scene'],z['generation'])
    assert result['target_matches']and src==part['source']and src['locate_invocation']==locgate['invocation'] and src['worker_job']==job['job']and src['source_verified'] and src['worker_verified']
    row.update(depth=locgate['sha256'],sequence=locgate['sequence'],candidates=len(result['candidate_ids']),source=locgate['invocation'])
   rows.append(row);steps.append(row)
 assert len({r['invocation']for r in rows})==len({r['framework']for r in rows})==len(rows)==120
 lo,hi=rows[0]['begin_ns'],rows[-1]['end_ns']
 if full:
  streams=pressure_streams(t);windows=call_pressure_windows(rows,streams)
  common=common_activity(dict(execution_id=t.name,skill_name=z['protocol'],submit_monotonic_ns=lo,terminal_observed_monotonic_ns=hi),streams)
  assert json.loads(json.dumps(common))==z['common_load']
  assert len(windows)==120 and windows==[r['load']for r in z['calls']]
  trace=[x for x in reports(t/'trajectory.jsonl')if x['t_ns']>=lo-300000000];times=[x['t_ns']for x in trace]
  assert times==sorted(times) and times[0]<=lo<hi<=times[-1]and z['trajectory_samples']==len(trace)
  assert all(x['instance_id']==z['scene'] and x['generation']==z['generation']and x['tote_observed'] and not(x['left_contact']or x['right_contact']) and math.dist(trace[0]['base_pos'],x['base_pos'])<=.001 for x in trace)
  assert len([x for x in posts if lo<=x['received_ns']<=times[-1]])==z['physical_commands']==90
  for row,w in zip(rows,windows):
   assert w['invocation']==row['invocation'];row['sampled']=w['verified']
   for k,x in w['samplers'].items():row[k+'_inside']=x['inside']
   if row['case'] in tasks[:2]:
    joints=trace[bisect.bisect_left(times,row['end_ns']+350000000)]['joints']
    if row['case']==tasks[0]:assert row['end_rad']==max(abs(joints[f'{s}_arm_joint{j}'])for s in ('left','right')for j in range(1,8))
    else:assert row['max_jaw_error_mm']==1000*max(abs(joints[s+'_tote_clamp_joint']-.03)for s in ('left','right'))
  for offset in range(0,120,4):
   part=z['rounds'][offset//4];o,p,l,c=rows[offset:offset+4];tests=part['checks']
   assert tests['sampled']==all(r['sampled']for r in [o,p,l,c])
   o['passed']=o['sampled'] and all(tests[k]for k in ('posture','worker','schedule','commands'))
   p['passed']=p['sampled']and tests['opening']and tests['commands']
   c['passed']=c['sampled']and l['sampled']and tests['source']and tests['location']
   l['auxiliary']=True
  assert z['passed']==all(r['passed']for r in rows if r['case']in cases.values())
 if g=='原联合':
  lookup={(r['case'],r['group_round']):r for r in read(t/'formal-original-calls.json')};assert len(lookup)==90
 else:
  proof=read(t/'v217a-reviewed.json');lookup={(r['case'],r['ordinal']):r for r in proof['rows']};assert len(lookup)==90
 for c in cases.values():
  subset=[r for r in rows if r['case']==c]
  for r in subset:
   ref=lookup[c,r['ordinal']];assert ref['invocation']==r['invocation'] and ref['elapsed_s']==r['api_s']
   if full:assert ref['passed']==r['passed']
  print(g,c,len(subset),round(st.median(r['api_s']for r in subset),4),sum(bool(r.get('passed'))for r in subset)if full else 'precheck')
 print('auxiliary',len(rows)-90,z['trajectory_samples'],bg,z['counts']['accel_terminal'],round(z['common_load']['common_window_s'],2))
 return rows
def main(n):
 assert n in (0,1)
 k=read(D/'matrix.json')['slots'][-1];rows=check(B/k['control'],'原联合',n==1)
 if not n:return
 a=read(D/'accepted'/(k['id']+'.json'));t=B/a['directory']
 assert a['slot']==k['id']and a['verified']and a['formal']and a['released'] and a['kernel']==m['kernel']and a['resources']==m['resources']
 assert all(sha(t/p)==a['evidence'][str(t/p)]for p in ('measurement.json','trajectory.jsonl','v217a-reviewed.json','parent-v217a.json'))
 current=check(t,'v236',True)
 index={(r['case'],r['ordinal']):r for r in current}
 assert a['results']==[[i,j,index[cases[i],j]['passed']]for i,j,_ in k['refs']]
 rows+=current
 assert len({r['invocation']for r in rows})==240
 fields=sorted(set().union(*(r.keys()for r in rows)))
 table(D/'满载能力-补充三项与辅助定位逐调用核验.csv',[{k:r.get(k,'')for k in fields}for r in rows])
if __name__=='__main__':main(int(sys.argv[1]))
