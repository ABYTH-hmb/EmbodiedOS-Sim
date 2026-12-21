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
from audit_full_s4 import common_activity
from audit_trajectory_clock import inspect
def audit(i):
 sid=f'wrist-{i:03}';ar=read(D/'accepted'/(sid+'.json'));t=B/ar['directory']
 v=read(t/'measurement.json');r=read(t/'result.json');w=read(t/'v219a-reviewed.json');x=read(t/'wrist-raw.json');a=read(t/'wrist-events.json');h=read(t/'wrist-after.json');q=h['streams'];rcp=read(Q/'runs'/(t.name+'.json'))
 assert ar['slot']==sid and w['slot']==f'D2-formal-wrist-opt12-cycles-r{i}'and w['round']==i and w['case']==32 and ar['released']and ar['verified']and ar['formal']and w['verified']and ar['results']==[[32,i,r['passed']]]
 assert all(sha(Path(p))==value for p,value in ar['evidence'].items() if Path(p).stat().st_size<=5000000)
 assert r['passed']==w['passed']==v['passed']==all(v['checks'].values())==(rcp['returncode']==0) and r['raw']==v['original']==x
 assert ar['resources']==m['resources']==read(t/'formal-start.json')['resources'] and ar['kernel']==m['kernel']==w['kernel']and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']
 assert i==x['round']and x['requested_offset_rad']==(.03 if i%2 else -.03) and x['joint']=='left_arm_joint7'
 c,=v['calls'];u=c['periods'];b,e=a['begin_ns'],a['end_ns'];inv=x['debug_id'];cmd=inv+':command'
 assert inv==w['execution']==c['invocation']==a['response']['debug']['invocation_id']==u['invocation']and a['terminal']['status']==x['ability_status']=='succeeded' and x['physical_success']
 assert a['terminal']['command_id']==cmd and a['reset_done_ns']<=a['pressure_ready_ns']<=b<e
 actual=[json.loads(line)for line in (t/'host-command-receipts.jsonl').read_text().splitlines()]
 assert len(actual)==2 and {p['command']for p in actual}=={cmd,x['fixture_id']}and [p['command']for p in actual if b<=p['received_ns']<=e]==[cmd]
 assert all(c['scene']==x['instance_id']and c['generation']==x['generation']for c in actual)
 tf=t/f'round-{i:02}.jsonl';trace=[json.loads(line)for line in tf.read_text().splitlines()]
 assert v['clock']==inspect(tf)and not v['clock']['requires_review']and len(trace)==x['measured_samples']
 assert all(p['instance_id']==x['instance_id']and p['generation']==x['generation']and not p['left_contact']and not p['right_contact']for p in trace)
 drift=1000*max(math.dist(p['base_pos'],trace[0]['base_pos'])for p in trace);assert drift<=1
 angles=[p['joints'][x['joint']]for p in trace];gap=max((z['t_ns']-y['t_ns'])/1e6 for y,z in zip(trace,trace[1:]))
 assert gap==x['worst_sample_interval_ms'] and abs(angles[-1])<=.002 and x['endpoint_absolute_error_rad']<=.002 and x['other_joint_max_abs_rad']<=.002
 assert max(angles)-min(angles)>=.026 and x['observed_movement_rad']>=.026
 job,=q['accel'];g,=q['gate'];fb,=q['feedback']
 assert job['terminal']==3 and job['reaped']and job['callback_cpu_ns']>0 and job['command_id']==g['reference']==cmd==fb['command']
 assert g['invocation']==job['invocation']==fb['invocation']==inv and g['mode']=='kernel'and g['allowed']and g['buffer_released']and 0<=g['age_upper_ns']<=1500000000
 assert fb['interval_ns']==u['period_ns']==20000000
 jobs=[p for p in q['scheduler']if p['scope']=='control_period']
 bf=a['before'];af=h['counters'];delta={k:af[k]-bf[k]for k in bf if k.startswith(('smp_ai_','smp_sensor_','sc_pf_','jobs_'))or k in v['counts']}
 assert all(af[k]==bf[k]for k in ('buffer_closing_bytes','buffer_used_sensor','buffer_objects','registered','accel_used_slots','sc_pf_errors','smp_sensor_failures','smp_ai_failed'))
 assert all(delta[k]==p for k,p in v['counts'].items())
 assert len(jobs)==len(fb['samples'])==u['executed']==u['native_periods']==delta['jobs_completed']>0 and u['verified']
 assert all(delta[k]==v['background_jobs']+1 for k in ('accel_worker_grants','accel_worker_finishes','accel_terminal'))
 streams=pressure_streams(t);step=dict(execution_id=t.name,skill_name='MoveToPosture',submit_monotonic_ns=b,terminal_observed_monotonic_ns=e)
 common=json.loads(json.dumps(common_activity(step,streams)));assert common==v['common']
 assert all(read(t/('background-'+k)/'end.json')['released']for k in ('cpu','buffer','planning'))
 assert read(t/'background-browser/end.json')['ok']and read(t/'background-browser/end.json')['closed']and read(t/'background-browser/host-power-event.json')['uninterrupted']
 release=read(t/'exp_a/scene-release.json');assert release['guest_released']and release['scene_released']and release['retired_scene']==x['instance_id']
 samples={k:[dict(request_ms=(p.get('host_request_ns',p['host_received_ns'])-b)/1e6,received_ms=(p['host_received_ns']-b)/1e6)for p in rr if b-2e9<=p['host_received_ns']<=e+2e9]for k,rr in streams.items()}
 return dict(slot=sid,directory=t.name,round=i,execution=inv,passed=r['passed'],raw=x,periods=u,checks=v['checks'],common=common,load_times=samples,window_ms=(e-b)/1e6,clock=v['clock'],release=release,command=cmd,drift_mm=drift,first_angle=angles[0],last_angle=angles[-1],age_ms=g['age_upper_ns']/1e6,delta=delta,returncode=rcp['returncode'])
def main():
 rr=[]
 for i in range(1,31):
  if not (D/'accepted'/f'wrist-{i:03}.json').exists():break
  z=audit(i);rr.append(z)
 if not rr:return
 assert len(set(x['execution']for x in rr))==len(rr)
 once(D/f'腕关节-S4-{len(rr)}轮逐项核验.json',json.dumps(dict(kernel=m['kernel'],resources=m['resources'],rows=rr),ensure_ascii=False,indent=2))
 print(len(rr),sum(x['passed']for x in rr),[(x['round'],round(x['window_ms']),x['common']['samples'],x['periods']['executed'],x['periods']['late'])for x in rr[-3:]])
if __name__=='__main__':main()
