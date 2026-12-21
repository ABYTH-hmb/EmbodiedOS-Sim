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


sys.path.insert(0,str(S.resolve()))
from verify_grasp_reobservation import checked_pose
cases=('GenerateCandidates','MoveToPosture')
def check(g,path,i,c):
 t=path.parent;root=t.parent;r=read(path);v=read(t/'native.json');a=read(t/'api.json');req=read(t/'request.json');start=read(root/'formal-start.json')
 assert r['group']=='Opt1+Opt2'and r['formal'] and r['group_round']==i and r['ability']==c and r['status']=='succeeded'and r['passed']and all(b for k,b in r.items()if k.endswith('_ok'))
 assert r['scene']==start['scene']and r['generation']==start['generation']and r['kernel']==start['kernel']and r['load']=='idle'
 if g=='v236':assert start['kernel']==m['kernel']and start['resources']==m['resources']
 else:assert start['resources']==dict(m['resources'],vcpu=1)
 ex=r['invocation'];planning=c==cases[0];d=a['debug'];answer=d['result']
 assert a['debug_id']==ex==d['invocation_id']and r['framework_task']==d['framework_task_id']and a['status']=='succeeded'
 j,=v['jobs'];assert j['invocation']==ex and j['job']==r['worker_job']and j['task']==c and j['task_class']==(2 if planning else 0)
 assert j['terminal']==3 and j['reaped'] and j['callback_status'] in (('succeeded',) if planning else ('running','succeeded'))and j['callback_cpu_ns']==r['callback_cpu_ns']>0
 assert 0<j['submitted_ns']<=j['callback_start_ns']<=j['callback_end_ns']<=j['finished_ns']
 assert v['before']['accel_used_slots']==v['after']['accel_used_slots']==0
 delta={k:v['after'][k]-val for k,val in v['before'].items()if k.startswith(('smp_ai_','smp_sensor_','sc_pf_','jobs_','accel_worker_')) or k=='accel_terminal'}
 assert delta['accel_terminal']==delta['accel_worker_grants']==delta['accel_worker_finishes']==1
 assert len(v['schedules'])==int(not planning)
 for h in v['schedules']:
  assert h['invocation']==ex and h['task']==c and h['task_class']==0 and h['registered']and h['unregistered']and h['start_ns']<h['end_ns']
 b,e=v['begin_ns'],v['end_ns']
 rr=[json.loads(x)for x in(t/'trajectory.jsonl').read_text().splitlines()]
 assert len(rr)==r['physical_samples']>1 and rr[0]['t_ns']<=b<e<=rr[-1]['t_ns']
 assert all(y['t_ns']>=x['t_ns'] for x,y in zip(rr,rr[1:]))and all(y['instance_id']==r['scene']and y['generation']==r['generation'] for y in rr)
 host=root/'host-command-receipts.jsonl'
 posts=[y for y in map(json.loads,host.read_text().splitlines()) if b<=y['received_ns']<=e]if host.is_file()else[]
 assert v['host']==posts and len(posts)==r['host_commands']==int(not planning)
 row=dict(group=g,ordinal=i,case=c,callback_status=j['callback_status'],terminal_status=r['status'],execution=ex,framework=r['framework_task'],job=j['job'],queue_ms=(j['callback_start_ns']-j['submitted_ns'])/1e6,cpu_ms=j['callback_cpu_ns']/1e6,elapsed_ms=r['elapsed_s']*1e3,frames=len(rr),host_commands=len(posts),source=str(path),trajectory_sha=sha(t/'trajectory.jsonl'),native_sha=sha(t/'native.json'),result_sha=sha(path),api_sha=sha(t/'api.json'),request_sha=sha(t/'request.json'),left_contact=sum(bool(y['left_contact']) for y in rr),right_contact=sum(bool(y['right_contact'])for y in rr),**delta)
 if planning:
  ids=[x['candidate_id']for x in answer['candidates']];sources=v['issued'];gate,=v['gates']
  assert ids==r['candidate_ids']and 1<=len(ids)==len(set(ids))==len(sources)<=req['maximum_candidates']and {x['candidate']for x in sources}==set(ids)
  assert gate['invocation']==r['locate_invocation'] and gate['allowed']and gate['buffer_released'] and gate['boundary']=='locate'
  assert all(y['object_ref']==req['object_ref']and y['observation_revision']==req['target_revision']for y in answer['candidates'])
  for item in sources:
   h=item['source'];assert h['invocation']==ex and checked_pose(h)['verified'] and h['source_invocation']==gate['invocation']and h['target_revision']==req['target_revision'] and h['sequence']==gate['sequence']and h['sha256']==gate['sha256']
  row.update(located=gate['invocation'],candidates=len(ids),same_host_capture=all(x['source']['host_capture_ns']==gate['host_capture_ns']for x in sources),age_ms=gate['age_upper_ns']/1e6,frame_digest=gate['sha256'])
 else:
  post,=posts;assert post['command']==j['command_id']==ex+':command'and post['scene']==r['scene'] and post['generation']==r['generation']
  assert req['posture']==answer['posture']=='travel'and not row['left_contact']and not row['right_contact']
  keys=[f'{side}_arm_joint{x}'for side in ('left','right')for x in range(1,8)]
  a0,a1=[[s['joints'][k] for k in keys]for s in (rr[0],rr[-1])]
  rms=lambda a:math.sqrt(sum(x*x for x in a)/len(a))
  dist=max(abs(x-y)for x,y in zip(a0,a1))
  assert dist==r['max_joint_delta_rad']>.05 and rms(a0)==r['start_joint_rms_rad']>rms(a1)==r['end_joint_rms_rad']
  row.update(delta_rad=dist,initial_rms=rms(a0),final_rms=rms(a1))
 return row
def main(n):
 if n==0:
  hist=[check('原联合',B/r['reference']/'result.json',int(r['round']),r['case'])for r in csvr(D/'能力实验-正式目录与轮次映射.csv')if r['load']=='idle'and r['case']in cases]
  assert len(hist)==len({y['execution']for y in hist})==60;print('original',len(hist));return
 assert 31<=n<=36
 rows=[];seen=set()
 for r in csvr(D/f'空闲能力-前{n}目录逐项复核.csv'):
  if r['case'] not in cases:continue
  for g,pre in [('v236',''),('原联合','prior_')]:
   y=check(g,Path(r[pre+'source']),int(r['ordinal']),r['case'])
   assert y['execution']==r[pre+'invocation'] and y['result_sha']==r[pre+'sha256']and y['execution']not in seen
   seen.add(y['execution']);rows.append(y)
 assert len(rows)==20*(n-30)
 dest=D/f'空闲工作线程-前{n}目录核验.csv';keys=sorted(set().union(*(x.keys()for x in rows)))
 table(dest,[{k:x.get(k,'')for k in keys} for x in rows])
 for c in cases:
  for g in ('原联合','v236'):
   h=[r for r in rows if r['group']==g and r['case']==c]
   print(g,c,len(h),[round(st.median(r[k]for r in h),4)for k in ('elapsed_ms','queue_ms','cpu_ms')],sum(r['frames']for r in h),[sum(x[k]for x in h)if k in h[0]else None for k in ('candidates','same_host_capture','host_commands','smp_ai_moved','smp_ai_restored','smp_ai_failed','sc_pf_pages')])
if __name__=='__main__':main(int(sys.argv[1]))
