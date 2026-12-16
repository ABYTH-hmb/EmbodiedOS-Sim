from pathlib import Path
import json,datetime,os,subprocess,sys
sys.dont_write_bytecode=True
w=Path('build/bench/D2-opt2-integration');b=w.parent;q=w/'ce-validation';d=Path('scripts/bench');sys.path.insert(0,str(d))
def read(f):return json.loads(f.read_text())if f.is_file()else {}
s=read(q/'state.json');p=b/s['directory'];guest=Path('/tmp')/('eos-'+p.name[3:]);reviews=q/'reviews'
def recs(f):return [json.loads(z)for z in f.read_bytes().splitlines()if z.endswith(b'}')]if f.is_file()else []
def status():
 print(datetime.datetime.now(),s['directory'],s['phase'],read(p/'exp_a/scene-release.json').get("guest_released"))
 for bx in sorted(p.glob("box-??")):
  rd=bx/'transport/round-01'
  a=read(rd/'result.json').get("s3_live_ai",{})
  obs=recs(rd/'active-observations.jsonl')
  print(bx.name,'status',a.get("status"),a.get("e2e_wct_s"),read(bx/'design-qualification.json').get('passed'),(bx/'feedback-window.json').is_file())
  if obs:print([(e["skill_name"],e['status'],e['execution_id'])for e in obs[-1]['subtasks']])
  f=rd/'s3-trajectory.jsonl'
  if f.is_file()and f.stat().st_size:
   with f.open('rb')as h:
    h.seek(max(0,h.seek(0,2)-8192))
    t=[json.loads(l)for l in h.read().splitlines()if l.startswith(b'{"t_ns":')and l.endswith(b'}')][-1]
   print(datetime.datetime.fromtimestamp(f.stat().st_mtime),t['in_hold'],t['left_contact'],t['right_contact'],[round(v,4)for v in t['base_pos']+t['tote_pos']],len([r for r in recs(p/'host-command-receipts.jsonl') if r['generation']==t['generation']]))
from audit_load_preflight import audit as check
from audit_trajectory_clock import inspect
from audit_carry_windows import persist
def report(trial,box):
 bx=trial/box;rd=bx/'transport/round-01'
 if not (bx/'feedback-window.json').exists():print('waiting feedback');return
 val=check(bx);save=trial.name+'-'+box
 persist(reviews/(save+'-preflight.json'),val)
 clocks=inspect(rd/'s3-trajectory.jsonl')
 persist(reviews/(save+'-clock.json'),dict(trial=trial.name,box=box,**clocks))
 print('checked',len(val["observations"]),round(clocks['actual_hz'],4),'clock',len(clocks['clock_anomalies']))
 for v in val['observations']:
  if v['task']=='LiftHeldObject' or not v['stable_at_end'] or not all(v['accepted']) or v['status']!='succeeded':
   print(v['task'],v['invocation'],v['status'],v["accepted"],'ms',round(v['last_contiguous_ms'],3),'safe',v.get("safe_admission"),'left',v.get('remaining_ms'),'reason',v['rejection_reasons'])
 j=read(bx/'design-qualification.json');print('status',{k:j.get(k)for k in ['terminal','passed','elapsed_s','final_xy_mm','held_s','settled_s','max_lift_m','counts']})
 v=read(bx/'s4-box-audit.json');print('checks',[k for k,x in v.get('checks',{}).items() if not x],[u.get('verified')for u in v.get('windows',[])])
 print('kernel',read(bx/'control-period-verification.json').get('counters'))
 return val

import audit_jaw_transport as jaws,audit_lift_stream as streams
def review(box):
 tr=box.parent
 preflights=report(tr,box.name)
 if not preflights:return
 evidence=jaws.audit(box); actual=streams.audit(box)
 persist(reviews/(tr.name+'-'+box.name+'-jaw.json'),evidence)
 persist(reviews/(tr.name+'-'+box.name+'-lift-stream.json'),actual)
 print('jaw',evidence["verified"],[(x["frame"],x["host_age_ms"],x["bound_frame"],x["accepted"])for x in evidence["results"]])
 print('stream',actual['transport_verified'])
 for v in actual["lifts"]:print("preflight",v["invocation"],v['readings'],v['fresh'],v['reused'],[round(y,2)for y in v['elapsed_ms']],v['window_ms'],v['spent_ms'],v["remaining_ms"],v["safe_admission"])
 print("all",[(z['task'],z['status'],round(z['last_contiguous_ms'],2)) for z in preflights['observations']])
 print("plan",read(box/"transport/round-01/approved-plan-scope.json").get("classification"))
 print("counter",[(k,read(box/'after.json').get(k,0)-read(box/'before.json')['counters'].get(k,0)) for k in ['jobs_completed','jobs_over_budget','vision_frame_accepts','vision_frame_rejects','buffer_imported_objects','accel_terminal']])

from audit_carry_windows import persist
import statistics
def write_progress(box):
 token=p.name+'-'+box.name
 tag=box/'transport/round-01'
 a=read(box/'design-qualification.json')
 pre=read(reviews/(token+'-preflight.json'))
 sent=read(reviews/(token+'-lift-stream.json'))
 jaws=read(reviews/(token+'-jaw.json'))
 clock=read(reviews/(token+'-clock.json'))
 log=recs(p/'host-command-receipts.jsonl')
 physical=recs(tag/'s3-trajectory.jsonl')
 points=[v for v in physical if v["left_contact"] and v["right_contact"]]
 actions=[v for v in recs(box/'ability-invocations.jsonl')if v["event"]=="action.terminal"]
 conclusion=[]
 for z in pre['preflights']:
  terminal,=[v for v in actions if v['invocation_id']==z['invocation']]
  matches=[v for v in log if v['command'].startswith(z['invocation']+':')]
  observed=next(v for v in sent['lifts']if v['invocation']==z['invocation'])
  conclusion.append(dict(invocation=z['invocation'],execution=z['execution'],sequence=terminal['sequence'],result=z["status"],code=z['error'],command_count=len(matches),
                         raw_dwell_ms=z['last_contiguous_ms'],remaining_ms=z.get('remaining_ms'),accepted=z.get("safe_admission"),stream=observed["verified"],
                         linked=bool((z['status']=='succeeded' and z['safe_admission'] and len(matches)==1)or (z['status']=='failed'and not matches))))
 readings=[v for r in pre['preflights']for v in r["sample_wall_ms"]]
 base=read(reviews/'D2-qual-carry-opt12-cycles-r12-box-01-preflight.json')["preflights"][0]["sample_wall_ms"]
 item=dict(trial=p.name,box=box.name,group=s["group"],qualified_by_runner=a['passed'],formal=False,
           workflow=read(tag/'s3-approved.json')['workflow'],executions=a["execution_ids"],observer_outcome=read(tag/'result.json')["s3_live_ai"]["status"],
           physical_peak_mm=a['max_lift_m']*1000,elapsed_s=a["elapsed_s"],final_xy_mm=a.get("final_xy_mm"),settled_s=a.get("settled_s"),
           two_sided_contact=len(points),lifted_80mm_contact=sum(r['tote_pos'][2]-physical[0]['tote_pos'][2]>=0.08 for r in points),
           free_after_dual=sum(not r['left_contact'] and not r['right_contact']and r['t_ns']>points[-1]['t_ns']for r in physical)if points else 0,
           plan=read(tag/'approved-plan-scope.json').get("classification"),load=read(box/'s4-box-audit.json')['checks'],
           reads=len(readings),median_sample_ms=statistics.median(readings) if readings else None,
           baseline_reads=len(base),baseline_median_ms=statistics.median(base),
           reused=sum(r['reused']for r in sent['lifts']),per_lift=conclusion,jaws_verified=jaws['verified'],stream_verified=sent['transport_verified'],
           timeline=clock,receipt=read(box/'control-period-verification.json').get('counters'),
           caution="Qualification only. Sample median is exploratory and cannot establish speedup or reliability. Continue unchanged active guest. No formal count.")
 persist(reviews/(token+'-outcomes.json'),item)
 return item

def frame_span(f):
 evidence=read(f/"feedback-window.json"); rows=[]
 for r in evidence:
  if r.get("loop")!="tool_load" or not r.get('lift_state_reads'):continue
  hits=r['load_samples']; times=r['lift_state_reads']
  last=1+max((i for i,v in enumerate(hits)if not v['accepted']),default=-1)
  def utc(i):return datetime.datetime.fromisoformat(times[i]['observed_at'].replace("Z","+00:00"))
  start=(hits[-1]['sample_start_ns']-hits[last]['sample_start_ns'])/1e6 if last<len(hits)else 0
  frames=(utc(-1)-utc(last)).total_seconds()*1000 if last<len(hits)else 0
  recv=(times[-1]['received_ns']-times[last]['received_ns'])/1e6 if last<len(hits)else 0
  row=dict(invocation=r['invocation'],task=r['task'],accepted=[v['accepted']for v in hits],start_ms=start,scene_ms=frames,received_ms=recv,required_ms=r['load_policy']['stable_duration_s']*1000,confirmed_ms=r.get('load_confirmed_ms'))
  rows.append(row)
  print(f.name,row['task'],row['accepted'],[round(x,3) for x in [start,frames,recv]],row["confirmed_ms"])
 return rows
def check_v2(box):
 from audit_carry_windows import persist
 h=read(reviews/(box.parent.name+'-'+box.name+'-preflight.json'))
 observations=h['observations']
 rows=[]
 spans=frame_span(box)
 for r in observations:
  row={k:r.get(k)for k in ['task','invocation','execution','status','readings','last_contiguous_ms','confirmed_ms','confirmed_window','before_deadline','remaining_ms','rejection_reasons','matched_jobs','safe_admission']}
  row['required_ms']=r['policy']['stable_duration_s']*1000
  if r['task']=='LiftHeldObject':
   frame,=[z for z in spans if z['invocation']==r['invocation']]
   row['observed_span_ms']=frame['scene_ms']
   row['observed_window']=frame['scene_ms'] >=row['required_ms']
   row['actual_commands']=sum(z['command'].startswith(r['invocation']+':')for z in recs(box.parent/'host-command-receipts.jsonl'))
  rows.append(row)
 rec=dict(trial=box.parent.name,box=box.name,formal=False,rows=rows,
          checks=dict(instrumented=bool(rows) and all(r['confirmed_window']is not None for r in rows),
                      no_late_admission=all(not r['confirmed_ms'] or r['before_deadline'] for r in rows),
                      successful_lifts_have_sensor_span=bool(spans) and all(r.get('observed_window')for r in rows if r['task']=='LiftHeldObject' and r['status']=='succeeded'),
                      lift_command_alignment=all((r['status']=='succeeded' and r['safe_admission'] and r['actual_commands']==1) or (r['status']=='failed' and not r['actual_commands']) for r in rows if r['task']=='LiftHeldObject')),
          note='Duration in the original policy uses the sample start times on the guest clock. Scene span is a separate diagnostic for lifts. A completed observation is not automatically a positive decision.')
 persist(reviews/(box.parent.name+'-'+box.name+'-v2-windows.json'),rec)
 print('conditions',rec['checks'])
 print('timing',[(r["task"],r['status'],r['confirmed_ms'],round(r['remaining_ms'],1) if r['remaining_ms']!=None else None,r["matched_jobs"])for r in rows])
 return rec

def detail(box):
 import statistics
 prefix=p.name+'-'+box.name
 pre=read(reviews/(prefix+'-preflight.json'))
 tx=read(reviews/(prefix+'-lift-stream.json'))
 rr=box/'transport/round-01'
 report=read(box/'design-qualification.json')
 physical=recs(rr/'s3-trajectory.jsonl')
 events=recs(box/'ability-invocations.jsonl')
 cmd=recs(p/'host-command-receipts.jsonl')
 print('executions',report['execution_ids'])
 print('actual',[(r['status'],sum(c['command'].startswith(r['invocation']+':') for c in cmd)) for r in pre['preflights']])
 print('failed',[(r['sequence'],r['ability_task'],r['status'],r['error_code']) for r in events if r["event"]=="action.terminal" and r["status"]!="succeeded"])
 print('action',[(r['sequence'],r['ability_task'])for r in events if r["event"]=="action.terminal" and r['execution']==report['execution_ids'][1]][-17:])
 dual=[r for r in physical if r['left_contact']and r['right_contact']]
 clear=[r for r in physical if dual and r["t_ns"]>dual[-1]["t_ns"] and not r["left_contact"]and not r["right_contact"]]
 print("contact",len(physical),len(dual),sum(r['tote_pos'][2]-physical[0]['tote_pos'][2]>.08 for r in dual),len(clear),report['settled_s'])
 flat=[x for z in pre['preflights']for x in z['sample_wall_ms']]
 reused=[v for r in tx['lifts']for v in r["elapsed_ms"][1:]]
 print("median",[(len(data),round(statistics.median(data),3))for data in (flat,reused)if data])
 print("active_jobs",[(z["skill"],z["verified"],z['background_planning_jobs'])for z in read(box/'s4-box-audit.json')['windows']])
 return physical

def check_trial_box(box):
 assert (box/'s4-box-audit.json').is_file()
 review(box)
 v=check_v2(box)
 z=write_progress(box)
 rows=detail(box)
 return z,v

if __name__=="__main__":
 for f in sys.argv[1:]:
  box=Path(f)
  assert p.name==box.parent.name and box.name in ("box-01","box-02")
  check_trial_box(box)
