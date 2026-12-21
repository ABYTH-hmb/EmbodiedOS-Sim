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


def check(p,c,ordinal,version):
 t=p.parent;route=c=='PlanRoute';pre='s1-' if route else ''
 r=read(p);np=t/(pre+'native.json');native=read(np);api=read(t/(pre+'api.json'));d=api['debug']
 assert d['invocation_id']==r['invocation']==api['debug_id'] and r['framework_task']==d['framework_task_id'] and r['group_round']==ordinal
 assert r['formal'] and r['passed'] and api['status']==r['status']=='succeeded'
 q=t/(pre+'trajectory.jsonl');rr=[json.loads(x) for x in q.read_text().splitlines()]
 assert len(rr)==r['trajectory_samples']>1 and all(x['instance_id']==r['scene']and x['generation']==r['generation']for x in rr)
 assert all(y['t_ns']>=x['t_ns']for x,y in zip(rr,rr[1:]))
 mm=max(math.dist(rr[0]['base_pos'],row['base_pos'])for row in rr)*1000
 assert r['host_commands']==0 and mm<=1 and math.isclose(mm,r['max_base_mm']if route else r['base_motion_mm'],abs_tol=1e-8)
 b=native['before'];a=native['after']
 delta={k:a[k]-b[k]for k in b if k.startswith(('smp_ai_','smp_sensor_','sc_pf_','jobs_','accel_worker_'))or k in ('accel_terminal','vision_frame_accepts','buffer_imported_objects')}
 info=dict(arm=version,case=c,ordinal=ordinal,execution=r['invocation'],framework=r['framework_task'],elapsed_ms=r['elapsed_s']*1000,host_wall_ms=r['wall_s']*1000,trajectory_samples=len(rr),base_mm=mm,left_contact_frames=sum(bool(x['left_contact']) for x in rr),right_contact_frames=sum(bool(x['right_contact'])for x in rr),max_gap_ms=max(y['t_ns']-x['t_ns']for x,y in zip(rr,rr[1:]))/1e6,
   native_path=str(np),native_sha=sha(np),trace_sha=sha(q),api_sha=sha(t/(pre+'api.json')),worker_cpu_ms='',scheduler_cpu_ms='',scheduler_exhausted='',image_hash='',depth_sequence='',depth_capture_ns='',gate_ms='',gate_reference='',color_depth_delta_ms='',**delta)
 if route:
  w,=native['workers'];assert w['task']==c and w['invocation']==r['invocation'] and w['reaped']and w['terminal']==3 and w['callback_status']=='succeeded'
  assert w['callback_cpu_ns']==r['callback_cpu_ns']>0 and w['submitted_ns']<=w['callback_start_ns']<=w['callback_end_ns']<=w['finished_ns']
  assert delta['accel_terminal']==delta['accel_worker_finishes']==delta['accel_worker_grants']==1
  info['worker_cpu_ms']=w['callback_cpu_ns']/1e6
 else:
  rec=native['receipts'];jobs=rec['scheduler']
  assert len(jobs)==r['registered_callbacks']==int(c!='GetRobotState') and b['registered']==a['registered']==0
  for j in jobs:
   assert j['invocation']==r['invocation'] and j['registered'] and j['unregistered'] and j['task']==c
   info['scheduler_cpu_ms']=(j['after_cpu_ns']-j['before_cpu_ns'])/1e6
   info['scheduler_exhausted']=j['after_cbs_exhaustions']-j['before_cbs_exhaustions']
  assert r['buffer_imports']==delta['buffer_imported_objects']=={'GetRobotState':0,'CaptureRGBD':2,'LocateObject':1}[c]
  if c=='GetRobotState':
   a0,=[x['value']for x in d['observations'] if x['kind']=='robot.state']
   assert a0['robot_id']==d['robot_id']and a0['generation']==r['generation']and a0['joint_positions']
  if c=='CaptureRGBD':
   proof=read(t/'verified-camera-artifacts.json')
   assert proof['scene']==r['scene'] and proof['execution']==r['invocation']
   assert {x['sensor']for x in rec['vision']}=={'camera.rgb','camera.depth'} and len(rec['vision'])==2
   for x in rec['vision']:
    assert x['invocation']==r['invocation'] and x['scene']==r['scene']and x['generation']==r['generation']
    assert x['sha256']==proof['published_sha256'][Path(x['artifact']).name] and x['sha256']in r['pixel_hashes']and x['size']>0
   frames={x['sensor']:x for x in rec['vision']};dep=frames['camera.depth'];rgb=frames['camera.rgb']
   info.update(image_hash=dep['sha256'],depth_sequence=dep['sequence'],depth_capture_ns=dep['host_capture_ns'],color_depth_delta_ms=(rgb['host_capture_ns']-dep['host_capture_ns'])/1e6)
  if c=='LocateObject':
   gate,=rec['gate'];pose,=[x for x in d['observations']if x['kind']=='target_pose']
   assert gate['reference']==pose['revision'] and gate['scene']==r['scene'] and gate['generation']==r['generation']and gate['invocation']==r['invocation']
   assert gate['allowed'] and gate['buffer_released'] and gate['buffer_handle']>0 and 0<gate['age_upper_ns']<=1500000000
   assert gate['mode']=='kernel' and delta['vision_frame_accepts']==1 and gate['sha256']==r['source_sha256']and gate['sensor']=='camera.depth'
   info.update(image_hash=gate['sha256'],depth_sequence=gate['sequence'],depth_capture_ns=gate['host_capture_ns'],gate_ms=gate['age_upper_ns']/1e6,gate_reference=gate['reference'])
 return info

def main(n):
 assert 1<=n<=36
 out=[];cross=[];seen=set()
 for x in csvr(D/f'空闲能力-前{n}目录逐项复核.csv'):
  c=x['case'];j=int(x['ordinal'])
  if c not in ('PlanRoute','GetRobotState','CaptureRGBD','LocateObject'):continue
  for g,f in [('v236',''),('原联合','prior_')]:
   p=Path(x[f+'source']);assert sha(p)==x[f+'sha256']
   row=check(p,c,j,g)
   assert row['execution']==x[f+'invocation'] and row['execution']not in seen
   seen.add(row['execution']);out.append(row)
 fields=sorted({k for r in out for k in r})
 table(D/f'空闲能力-前{n}目录传感器与规划原始计数.csv',[{k:r.get(k,'') for k in fields}for r in out])
 for g in ('原联合','v236'):
  curr=[r for r in out if r['arm']==g]
  dep={r['ordinal']:r for r in curr if r['case']=='CaptureRGBD'}
  for z in curr:
   if z['case']!='LocateObject':continue
   k=dep[z['ordinal']];cross.append(dict(arm=g,ordinal=k['ordinal'],capture=k['execution'],locate=z['execution'],same_content=k['image_hash']==z['image_hash'],same_sequence=k['depth_sequence']==z['depth_sequence'],same_host_time=k['depth_capture_ns']==z['depth_capture_ns'],locate_minus_capture_ms=(z['depth_capture_ns']-k['depth_capture_ns'])/1e6))
  print(g,len(curr),'trace',sum(r['trajectory_samples']for r in curr),'max_mm',max(r['base_mm']for r in curr),'contact',sum(r['left_contact_frames']+r['right_contact_frames']for r in curr))
  for c in ('GetRobotState','CaptureRGBD','LocateObject','PlanRoute'):
   v=[r for r in curr if r['case']==c]
   if not v:continue
   counts={k:sum(r.get(k,0) for r in v)if all(k in r for r in v)else None for k in ('buffer_imported_objects','smp_ai_moved','smp_ai_restored','smp_sensor_relocated','smp_sensor_restored','sc_pf_pages','sc_pf_writes','sc_pf_errors','smp_sensor_failures','smp_ai_failed')}
   print(c,len(v),round(st.median(r['elapsed_ms']for r in v),3),round(st.median(r['gate_ms']for r in v),3)if c=='LocateObject'else'-',list(counts.values()))
  print('content,sequence,time',[sum(a[k]for a in cross if a['arm']==g)for k in ('same_content','same_sequence','same_host_time')])
 if cross:table(D/f'空闲能力-前{n}目录跨调用图像来源.csv',cross)
if __name__=='__main__':main(int(sys.argv[1]))
