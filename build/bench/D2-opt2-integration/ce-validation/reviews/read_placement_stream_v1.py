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
from audit_carry_windows import persist
def alignment_times(box,save=True):
 base=box.parent;out=[]
 commands=recs(base/"host-command-receipts.jsonl")
 commits=recs(base/'clearance-commit-receipts.jsonl')
 for gate in read(box/'gate-window.json'):
  if gate.get("boundary")!="placement-alignment": continue
  ix=gate["invocation"]
  e,=[r for r in recs(box/'ability-invocations.jsonl')if r['invocation_id']==ix and r['event']=='action.terminal']
  record=dict(invocation=ix,execution=e['execution'],status=e['status'],error=e['error_code'],sequence=e['sequence'],frame=gate.get('sequence'),generation=gate.get('generation'),first_allowed=gate.get('allowed'),
    initial_ms=(gate["age_upper_ns"]/1e6 if "age_upper_ns" in gate else None),
    interval_ms=((gate['alignment_final_check_ns']-gate['check_ns'])/1e6 if 'alignment_final_check_ns' in gate else None),
    final_ms=((gate['alignment_final_check_ns']-gate['capture_earliest_ns'])/1e6 if 'alignment_final_check_ns' in gate else None),
    final_allowed=gate.get('alignment_final_allowed'),expired=gate.get('alignment_expired_before_submit'),hold=gate.get('hold_confirmed'),
    buffer_released=gate.get('buffer_released'),host_commands=sum(z['command'].startswith(ix+':')for z in commands),
    host_commits=sum(z['command'].startswith(ix+':')for z in commits),connection=gate.get("alignment_reads"))
  out.append(record)
  print(record["frame"],record['initial_ms'],record['interval_ms'],record['final_ms'],record['final_allowed'],record['host_commands'],record['host_commits'],record['hold'])
 item=dict(trial=base.name,box=box.name,formal=False,alignments=out)
 if save:persist(reviews/(base.name+'-'+box.name+'-alignment-age.json'),item)
 return out

from audit_carry_windows import persist
def join_load_gate(box):
 key=p.name+"-"+box.name
 group=read(q/"jobs"/(p.name+'.json'))
 trace=read(reviews/(key+"-preflight.json"))
 raw=read(box/'feedback-window.json'); gate=read(box/'gate-window.json')
 host=recs(p/'host-command-receipts.jsonl')
 actions=[a for a in recs(box/'ability-invocations.jsonl')if a['event']=='action.terminal']
 outcomes=[]
 for r in trace['observations']:
  event,=[x for x in actions if x['invocation_id']==r['invocation']]
  frame,=[x for x in raw if x['invocation']==r['invocation']and x['loop']=='tool_load']
  window={k:r[k] for k in ['task','invocation','execution','status','confirmed_ms','state_span_ms','remaining_ms','state_ordered','confirmed_window','last_contiguous_ms','accepted','matched_jobs']}
  window['sequence']=event['sequence']
  window['min_ms']=r['policy']['stable_duration_s']*1000
  window['sensor_n']=[{k.rsplit("/",1)[-1]:[a["hook_force_n"],a["clamp_force_n"]] if a else None for k,a in z['tools'].items()}for z in frame['load_samples']]
  if r['task']=='LiftHeldObject':
   frames=[{k:t.get(k)for k in ('allowed','mode','sequence','generation','age_upper_ns','age_lower_ns','hold_confirmed','buffer_released','error_type','check_ns')} for t in gate if t['invocation']==r['invocation']]
   window.update(gate=frames,error_code=event['error_code'],receipts=sum(1 for z in host if z["command"].startswith(r["invocation"]+":")))
   print(window['sequence'],window['error_code'],window['receipts'],[(v["sequence"],round(v["age_upper_ns"]/1e6,2)if v["age_upper_ns"]else None,v["hold_confirmed"])for v in frames])
  outcomes.append(window)
 lifts=[v for v in outcomes if v['task']=='LiftHeldObject']
 summary=dict(trial=p.name,box=box.name,revision=group['revision'],group=group['group'],formal=False,windows=outcomes,
  checks=dict(ordered=bool(outcomes)and all(v["state_ordered"]for v in outcomes),consecutive=all(v['confirmed_ms']==0 or (v['confirmed_window'] and v['remaining_ms']>0 and v['state_span_ms']>=v['min_ms']and v['last_contiguous_ms']>=v['min_ms']) for v in outcomes),
              lift_receipts=bool(lifts)and all((v['status']=='succeeded'and v['confirmed_window']and v['receipts']==1 and len(v['gate'])==1 and v['gate'][0]['allowed'] and v['gate'][0]['age_upper_ns']<=1500000000)or (v['status']=='failed'and v['receipts']==0) for v in lifts),
              confirmed_hold_on_reject=all(any(not z['allowed']and z['hold_confirmed']for z in v['gate'])for v in lifts if v['error_code']=='VISION_REJECTED')))
 print(summary["checks"],sum(v['matched_jobs']for v in outcomes))
 persist(reviews/(key+'-gate-load.json'),summary)
 return summary

def stream_review(box):
 evidence=join_load_gate(box)
 rows=alignment_times(box)
 audit=[]
 for row in rows:
  event,=[g for g in read(box/'gate-window.json') if g["invocation"]==row["invocation"]and g["boundary"]=="placement-alignment"]
  reads=row.get("connection") or []
  expected=[z["kind"]for z in reads]==['scene','depth','geometry']
  ordered=expected and (reads[0]['request_ns'] < reads[0]['received_ns'] <= event['guest_request_ns']
          <= reads[1]['request_ns'] < reads[1]['received_ns'] <= event['guest_receive_ns'] <=event['check_ns']
          <= reads[2]['request_ns'] < reads[2]['received_ns'] <= event['alignment_final_check_ns'])
  reused=[v["same_connection"]for v in reads]==[False,True,True]
  admitted=bool(row.get("final_allowed"))
  item=dict(frame=row["frame"],invocation=row["invocation"],generation=row["generation"],
   status_ok=bool(reads and all(z['status']==200 for z in reads)),reused=reused,order=ordered,
   age_ok=bool(admitted and row["first_allowed"] and row["final_ms"]<=1500 and row["initial_ms"]<=1500),
   times_ms=[(z["received_ns"]-z["request_ns"])/1e6 for z in reads],initial_age_ms=row["initial_ms"],final_age_ms=row["final_ms"],
   interval_ms=row["interval_ms"],correction_mm=(sum(float(v)**2 for v in event['correction_xy_m'])**0.5*1000 if event.get("correction_xy_m")else None),
   host_commands=row["host_commands"],hold=row.get("hold"))
  item['verified']=bool(item['status_ok'] and ordered and reused and item['age_ok'] and item['correction_mm'] is not None and
         item['correction_mm']<=5.00000001 and item['host_commands']==1 and row.get("buffer_released"))
  print(item)
  audit.append(item)
 val=dict(trial=box.parent.name,box=box.name,formal=False,observations=audit,safe_load=evidence["checks"],
          verified=bool(audit and all(z["verified"] for z in audit) and all(evidence['checks'].values())))
 persist(reviews/(box.parent.name+"-"+box.name+"-placement-stream.json"),val)
 return val

if __name__=="__main__":
 for name in sys.argv[1:]:
  box=Path(name)
  assert box.name in ("box-01","box-02") and (box/"s4-box-audit.json").is_file()
  assert (reviews/(box.parent.name+"-"+box.name+"-preflight.json")).is_file()
  assert read(q/"jobs"/(box.parent.name+".json"))["revision"] in ("placement-stream-v1", "opening-stage-v1","verify-stream-v1","release-stage-v1","lift-stage-v1")
  stream_review(box)
