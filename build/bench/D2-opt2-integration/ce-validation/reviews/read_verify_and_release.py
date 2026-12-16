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
def release_read(trial,box):
 receipts=recs(trial/'host-command-receipts.jsonl')
 commits=recs(trial/'clearance-commit-receipts.jsonl')
 out=[]
 for g in read(box/'gate-window.json'):
  if g['task']!="Release"or g["boundary"]!="motion":continue
  terminal,=[x for x in recs(box/'ability-invocations.jsonl')if x.get("event")=="action.terminal" and x['invocation_id']==g['invocation']]
  def match(x):return x['command']==g['reference']and all(x[k]==g[k]for k in ('scene','generation','robot'))
  host=[v for v in receipts if match(v)]
  com=[v for v in commits if match(v)]
  def ms(a,b):return (g[a]-g[b])/1e6 if a in g and b in g else None
  x=dict(trial=trial.name,box=box.name,execution=terminal['execution'],step=terminal["sequence"],status=terminal["status"],error=terminal["error_code"],command=g['reference'],frame=g.get("sequence"),allowed=g['allowed'],hold=g.get('hold_confirmed'),ack=g.get('runtime_ack'),staged=g.get('single_staged'),post_request=g.get("post_request_motion"),upper_ms=(g.get("age_upper_ns")or 0)/1e6,lower_ms=(g.get("age_lower_ns")or 0)/1e6,
       guest_rpc_ms=ms("guest_receive_ns","guest_request_ns"),host_frame_wait_ms=ms("host_capture_ns","host_request_ns"),host_packing_ms=ms("host_serve_ns","host_capture_ns"),guest_before_gate_ms=ms("check_ns","guest_receive_ns"),
       commit_count=len(com),commit_bound=bool(len(com)==1 and com[0]["capture_ns"]==[g['host_capture_ns']] and com[0]['reused_tcp']),
       physical_count=len(host),physical_age_ms=[(h["received_ns"]-g["host_capture_ns"])/1e6 for h in host])
  out.append(x)
 return out

def read_verify(box):
 import statistics
 tr=box.parent
 observations=read(reviews/(tr.name+'-'+box.name+'-preflight.json'))['observations']
 checks=[v for v in observations if v["task"]=="VerifyToolLoad"]
 raw=read(box/'feedback-window.json')
 seen=[]
 for v in checks:
  row,=[x for x in raw if x["invocation"]==v["invocation"]and x["loop"]=="tool_load"]
  data=v["verify_transport"]
  seen.append(dict(execution=v['execution'],invocation=v['invocation'],readings=v["readings"],accepted=v["accepted"],
     verified=data['verified'],reused=data["reused"],http_ms=data["elapsed_ms"],read_ms=v['sample_wall_ms'],
     state_span_ms=v['state_span_ms'],guest_span_ms=v['last_contiguous_ms'],confirmed_ms=v['confirmed_ms'],
     remaining_ms=v["remaining_ms"],check_ms=1500-v["remaining_ms"],jobs=v['matched_jobs'],
     recovery_samples=sum(x.get('recovery_observation',False)for x in row['samples'])))
 times=[t for v in seen for t in v['read_ms'][1:]]
 info=dict(trial=tr.name,box=box.name,formal=False,checks=seen,readings=sum(v['readings']for v in seen),
    reused=sum(v["reused"]for v in seen),median_after_first_ms=statistics.median(times)if times else None,
    timeouts=sum(v["remaining_ms"]<=0 for v in seen),stream_verified=bool(seen and times and all(v["verified"] for v in seen)),
    release=release_read(tr,box))
 dest=reviews/(tr.name+'-'+box.name+'-verify-and-release.json')
 persist(dest,info)
 print('load',info['readings'],info['reused'],info['median_after_first_ms'],info['timeouts'],info["stream_verified"])
 for v in seen:print('check',v['confirmed_ms'],round(v['remaining_ms'],2),[round(j,1)for j in v['read_ms']])
 print('release',[(r["frame"],r["status"],r["physical_count"],r["staged"],round(r["upper_ms"],3))for r in info['release']])
 return info

if __name__=="__main__":
 for name in sys.argv[1:]:
  box=Path(name)
  assert box.name in ("box-01","box-02") and (box/"s4-box-audit.json").is_file()
  assert (reviews/(box.parent.name+"-"+box.name+"-preflight.json")).is_file()
  assert read(q/"jobs"/(box.parent.name+".json"))["revision"] in ("verify-stream-v1","release-stage-v1","lift-stage-v1")
  read_verify(box)
