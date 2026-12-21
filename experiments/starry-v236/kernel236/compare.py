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

O=C/'kernel236';T=W/'multicore-194/tgoskits';U=T/'os/StarryOS/kernel/src';H=O/'build';D=R/'nl236'

def row(v,i):
 st=read(P/'state.json');record=st['language'+str(v)]['records'][i-1]
 t=B/record['directory'];b=t/'box-01'
 x=runpy.run_path(str(R/'comparison191.py'))['row'](record)
 g=read(b/'gate-window.json');q=read(b/'scheduler-window.json')
 a=read(b/'after.json');z=read(b/'before.json')['counters']
 h=read(t/'formal-start.json');cpu=read(t/'qemu-identity.json')
 l=next(e for e in g if e['task']=='LocateObject')
 j,=[r for r in q if r['invocation']==l['invocation']and r['scope']=='reservation']
 assert (j['task_class'],j['low_ns'],j['high_ns'],j['period_ns'])==(1,2000000,3000000,33000000)
 assert j['registered']and j['unregistered'] and l['buffer_released'] and l['post_request_locate']
 assert h['resources']==dict(vcpu=1 if v==172 else 2,mib=4096,acceleration='kvm',solver_wall_s=3)
 assert len(cpu['vcpu_handles'])==h['resources']['vcpu'] and h['gate']=='kernel'
 assert h['kernel']==read(R/('nl'+str(v))/'registration.json')['kernel']
 assert all(y['age_upper_ns']<=1500000000 for y in g if y['allowed'])
 assert record['passed'] and x['mm']<=5 and x['lift_mm']>=80 and x['settled']>=1 and x['dual']>0
 delta={k:a[k]-z[k]for k in a if k.startswith(('smp_sensor_','smp_ai_','sc_pf_'))}
 if v>=200:
  assert delta and all(k>=0 for k in delta.values()), 'missing sensor counters'
  assert delta['smp_sensor_frames']>0 and delta['smp_sensor_imports']>=delta['smp_sensor_frames']
  assert delta['smp_sensor_failures']==0,'affinity restoration failure'
 out=dict(group=v,run=i,first_depth_ms=(l['depth_validated_ns']-l['buffer_end_ns'])/1e6,first_depth_ok=int(l['allowed']),first_age_ms=l['age_upper_ns']/1e6,locate_cpu_ms=(j['after_cpu_ns']-j['before_cpu_ns'])/1e6,locate_ms=(j['end_ns']-j['start_ns'])/1e6,cbs=j['after_cbs_exhaustions']-j['before_cbs_exhaustions'],to_request_ms=(l['guest_request_ns']-j['start_ns'])/1e6,buffer_ms=(l['buffer_end_ns']-l['buffer_begin_ns'])/1e6,frame_fail=a['vision_frame_rejects']-z['vision_frame_rejects'],allowed=a['vision_frame_accepts']-z['vision_frame_accepts'],plan=x['plan'],first=x['first'],elapsed=x['elapsed'],mm=x['mm'],lift_mm=x['lift_mm'],dual=x['dual'],settled=x['settled'],calls=x['calls'],directory=t.name,kernel=h['kernel'],invocation=j['invocation'],executions=x['executions'],gate_sha=sha(b/'gate-window.json'),scheduler_sha=sha(b/'scheduler-window.json'),**delta)
 if v==236:
  assert delta['sc_pf_errors']==0
  assert delta['smp_ai_failed']==0 and delta['smp_ai_eligible']>0
  assert delta['smp_ai_moved']==delta['smp_ai_restored'] and delta['smp_ai_moved']+delta['smp_ai_local']==delta['smp_ai_eligible']
 return out
def report(n):
 rows=[row(v,i)for v in [172,195,200,236]for i in range(1,(5 if v!=236 else n)+1)]
 cols=list(dict.fromkeys(k for x in rows for k in x))
 savecsv(O/('rounds-%d.csv'%n),[{k:r.get(k,'')for k in cols} for r in rows])
 tab={}
 for v in (172,195,200,236):
  a=[x for x in rows if x['group']==v]
  if not a:continue
  tab[v]={'count':len(a)}
  for k,x in a[0].items():
   if not isinstance(x,(int,float))or k in ('group','run'):continue
   vals=[r[k] for r in a]
   tab[v][k]=dict(mean=statistics.mean(vals),med=statistics.median(vals),worst=max(vals),lo=min(vals),total=sum(vals))
  print(v,len(a),{k:round(tab[v][k]['med'],3)for k in ('first_depth_ms','locate_cpu_ms','locate_ms','cbs','elapsed','mm')},'first_ok',tab[v]['first_depth_ok']['total'],flush=True)
 save(O/('metrics-%d.json'%n),tab)
 if n:
  v=tab[236]
  print('last', {k:r for k,r in rows[-1].items()if k.startswith('smp_')or k in ['elapsed','mm','first_depth_ms','first_depth_ok','calls','dual','settled']},flush=True)
  assert v['smp_sensor_relocated']['total']>0 and v['smp_sensor_primary']['total']>0,'no relocation or no primary CPU'
  assert v['smp_sensor_relocated']['total']==v['smp_sensor_restored']['total']
  assert v['smp_sensor_eligible']['total']==v['smp_sensor_skipped']['total']+v['smp_sensor_already']['total']+v['smp_sensor_restored']['total']
  assert v['smp_sensor_frames']['total']==v['smp_sensor_secondary']['total']+v['smp_sensor_primary']['total']
if __name__=='__main__':report(int(sys.argv[1]))
