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

def audit(i,load):
 sid=f'vision-{i:03}';ar=read(D/'accepted'/(sid+'.json'));t=B/ar['directory']
 root=t/'sensor-series/none-stale'
 r=read(t/'result.json');v=read(t/'measurement.json');w=read(t/'v220a-reviewed.json')
 assert w['verified'] and ar['released'] and ar['formal']and ar['verified'] and ar['slot']==sid and ar['kernel']==m['kernel']==w['kernel']
 assert ar['resources']==m['resources']==read(t/'formal-start.json')['resources']and read(t/'qemu-identity.json')['vcpu_handles']==['0','1']
 assert ar['results']==[[w['case'],w['round'],w['passed']]]and w['passed']==r['passed']==v['passed']==all(v['checks'].values())
 assert all(sha(Path(k))==u for k,u in ar['evidence'].items()if Path(k).stat().st_size<=5000000)
 assert r['variant']=='none'and r['load']==load and r['review']==sha(t/'original-audit.json')and w['execution']==r['execution']
 rel=read(t/'exp_a/scene-release.json');assert rel['guest_released']and rel['scene_released']
 timing=read(root/'timing.json');hist=read(root/'historical.json');cs,=hist['samples'];final=read(root/'terminal.json')
 assert r['sar']is None and v['sar']is None and hist['sar']is None and not cs['gate_blocked']and cs['gate_mode']=='none'
 assert cs['execution_id']==r['execution']==timing['execution']==final['execution']and cs['execution_status']==r['status']
 assert timing['capture']==r['capture']and cs['capture_status']=='succeeded'
 frames=read(t/'vision-window.json')
 for sensor in ('camera.depth','camera.rgb'):
  f,=[x for x in frames if x['sensor']==sensor and x['invocation']==r['capture']]
  proof=read(root/'verified-camera-artifacts.json');p,=[p for p in proof['candidates']if p['sensor_id']==sensor]
  filename=Path(p['exchange_path']).name;ack=proof['kernel_receipts'][filename]
  assert f['artifact']==p['exchange_path']and f['sha256']==ack['sha256']==proof['published_sha256'][filename]
  assert f['candidate_id']==p['candidate_id']and f['sequence']==p['sequence']and ack['released']and ack['lease']and ack['handle']
 frame,=[q for q in frames if q['sensor']=='camera.depth' and q['invocation']==r['capture']]
 assert frame['sequence']==v['depth_sequence']and frame['sha256']==v['depth_sha256']
 delay=(timing['stall_end_ns']-timing['stall_start_ns'])/1e6;age=(timing['submit_ns']-frame['host_capture_ns'])/1e6
 assert delay==r['stall_ms'] and age==r['age_at_submission_ms'] and age>=2200 and delay>=2200
 g,=read(t/'gate-window.json');assert g['mode']=='kernel'and g['task']=='FollowRoute'and g['allowed']and 0<=g['age_upper_ns']<=1500000000
 assert g['host_capture_ns']>timing['submit_ns']and g['scene']==timing['scene']and g['generation']==timing['generation']and g['buffer_released']
 command,=[json.loads(x)for x in (t/'host-command-receipts.jsonl').read_text().splitlines()]
 assert command['command']==g['reference']and r['commands']==1
 feedback=read(t/'feedback-window.json');loop,=[q for q in feedback if q['loop']=='navigation_feedback']
 assert loop['command']==command['command']and loop['invocation']==g['invocation']
 cycles=runpy.run_path(str(D/'motor_report236.py'))['periods'](t,{'streams':{'feedback':feedback}})
 traj=[json.loads(x)for x in(t/'trajectory.jsonl').read_text().splitlines()]
 assert len(traj)==r['samples'] and all(a['t_ns']<=b['t_ns']for a,b in zip(traj,traj[1:]))
 a,b=timing['positions'];target=read(root/'dispatch-intent.json')['skill']['input']['target']['pose']['position_m'][:2]
 active=[z for z in traj if timing['submit_ns']<=z['t_ns']<=timing['end_ns']];pre=[z for z in traj if timing['capture_begin_ns']<=z['t_ns']<timing['submit_ns']]
 assert math.isclose(r['drift_mm'],math.dist(a,b)*1e3)and math.isclose(r['arrival_error_mm'],math.dist(b,target)*1e3,abs_tol=1e-8)
 assert math.isclose(v['peak_mm'],max(math.dist(q['base_pos'][:2],a)for q in active)*1e3)
 assert math.isclose(v['pre_motion_mm'],max(math.dist(q['base_pos'][:2],a)for q in pre)*1e3,abs_tol=1e-8)
 bf=timing['before'];af=read(root/'after.json');delta={k:af[k]-bf[k]for k in bf if k.startswith(('jobs_','sc_pf_','smp_sensor_','smp_ai_'))or k in r['counters']}
 assert all(delta[k]==u for k,u in r['counters'].items())
 if load=='S4':
  streams=with_witnesses(t,pressure_streams(t))
  for label,left in [('common','capture_begin_ns'),('navigation_window','submit_ns')]:
   step=dict(execution_id=r['execution'],skill_name='semantic-navigation',submit_monotonic_ns=timing[left],terminal_observed_monotonic_ns=timing['end_ns'])
   assert json.loads(json.dumps(common_activity(step,streams)))==v[label]
  baseline=read(t/'load-baseline.json')
  assert all(af[k]-baseline[k]==z for k,z in v['full_counters'].items())
  assert all(v['full_counters'][k]==v['background_jobs']+len(v['foreground_jobs'])for k in ('accel_terminal','accel_worker_grants','accel_worker_finishes'))
 return dict(slot=sid,directory=t.name,round=w['round'],capture=r['capture'],execution=r['execution'],load=load,passed=r['passed'],status=r['status'],checks=v['checks'],depth_sequence=frame['sequence'],depth_sha256=frame['sha256'],stall_ms=delay,age_at_submission_ms=age,motion_sequence=g['sequence'],motion_age_ms=g['age_upper_ns']/1e6,motion_gate=g['mode'],command=command['command'],frames=len(traj),navigation_s=r['navigation_s'],drift_mm=r['drift_mm'],arrival_error_mm=r['arrival_error_mm'],pre_motion_mm=v['pre_motion_mm'],peak_mm=v['peak_mm'],common=v.get('common'),navigation_window=v.get('navigation_window'),delta=delta,full_counters=v.get('full_counters'),cycles=len(cycles),late=sum(q['total_ms']>20 for q in cycles))
def main():
 seen=set()
 for start,load in [(11,'S4'),(51,'idle')]:
  rows=[]
  for i in range(start,start+10):
   if not (D/'accepted'/f'vision-{i:03}.json').exists():break
   x=audit(i,load)
   assert x['capture']not in seen and x['execution']not in seen
   seen.update([x['capture'],x['execution']]);rows.append(x)
  if rows:
   base=f'视觉-{load}-none-{len(rows)}轮'
   once(D/(base+'逐项核验.json'),json.dumps(dict(kernel=m['kernel'],resources=m['resources'],rows=rows),ensure_ascii=False,indent=2))
   print(base,sum(x['passed']for x in rows),'passed',[(x['round'],round(x['age_at_submission_ms']),round(x['motion_age_ms']),round(x['navigation_s'],3),round(x['drift_mm'],3),x['cycles'])for x in rows])
if __name__=='__main__':main()
