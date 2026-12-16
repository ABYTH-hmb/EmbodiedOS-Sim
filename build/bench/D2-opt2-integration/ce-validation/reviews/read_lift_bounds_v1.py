from pathlib import Path
import json,datetime,os,subprocess,sys
sys.dont_write_bytecode=True
w=Path('build/bench/D2-opt2-integration');b=w.parent;q=w/'ce-validation';d=Path('scripts/bench');sys.path.insert(0,str(d))
def read(f):return json.loads(f.read_text())if f.is_file()else {}
s=read(q/'state.json');p=b/s['directory'];guest=Path('/tmp')/('eos-'+p.name[3:]);reviews=q/'reviews'
def recs(f):return [json.loads(z)for z in f.read_bytes().splitlines()if z.endswith(b'}')]if f.is_file()else []
from audit_carry_windows import persist
def lift_trace(tr,bx):
 commits=recs(tr/'clearance-commit-receipts.jsonl')
 phys=recs(tr/'host-command-receipts.jsonl')
 terminal=[r for r in recs(bx/'ability-invocations.jsonl') if r["event"]=="action.terminal" and r["ability_task"]=="LiftHeldObject"]
 result=[]
 for g in read(bx/'gate-window.json'):
  if g.get("task")!="LiftHeldObject" or g.get("boundary")!="motion":continue
  row,=[r for r in terminal if r["invocation_id"]==g["invocation"]]
  def match(c):return c["command"]==g["reference"] and all(c[k]==g[k] for k in ("scene","generation","robot"))
  com=[z for z in commits if match(z)]
  sent=[z for z in phys if match(z)]
  upper=g['age_upper_ns']
  durations=[g["host_serve_ns"]-g["host_capture_ns"],g["guest_receive_ns"]-g["guest_request_ns"],g["check_ns"]-g["guest_receive_ns"]]
  result.append(dict(trial=tr.name,box=bx.name,frame=g['sequence'],step=row['sequence'],execution=row['execution'],generation=g['generation'],command=g['reference'],allowed=g['allowed'],hold=g.get('hold_confirmed'),error=row["error_code"],status=row['status'],upper_ms=upper/1e6,parts_ms=[k/1e6 for k in durations],residual_ns=upper-sum(durations),buffer_ms=(g["depth_validated_ns"]-g["buffer_begin_ns"])/1e6,
   upload=g.get('single_staged',False),post_request=g.get('post_request_motion',False),commit_count=len(com),physical_count=len(sent),host_age_ms=[(v["received_ns"]-g["host_capture_ns"])/1e6 for v in sent]))
 persist(reviews/(tr.name+'-'+bx.name+'-lift-timeline.json'),result)
 print([(k["step"],k["frame"],k["allowed"],k["status"],k["upper_ms"],k["residual_ns"],k["physical_count"])for k in result])
 return result
from audit_carry_windows import persist
def lift_bounds(box):
 tr=box.parent
 gates=[g for g in read(box/'gate-window.json') if g["task"]=="LiftHeldObject" and g["boundary"]=="motion"]
 rows=[]
 for g in gates:
  sent=g["guest_request_ns"];recv=g["guest_receive_ns"];capture=g["host_capture_ns"];serve=g["host_serve_ns"];checked=g["check_ns"]
  upper=checked-g['capture_earliest_ns'];lower=checked-g['capture_latest_ns']
  if g.get('post_request_motion'):
   entered=g['host_request_ns']
   assert entered<=capture<=serve and g.get('single_staged')
   wait=capture-entered
   guard=max(1_000_000,(serve-entered)//100)
   assert guard==g["clock_guard_ns"] and g["upload_ack_ns"]<=sent
   earliest=max(sent,sent+wait-guard)
   latest=min(recv,recv-(serve-capture)+guard)
  else:
   wait=guard=None
   earliest=sent-(serve-capture)
   latest=recv-(serve-capture)
  assert 0<earliest==g["capture_earliest_ns"]<=latest==g["capture_latest_ns"]<=recv<=checked
  assert upper==g['age_upper_ns'] and lower==g['age_lower_ns']
  rows.append(dict(command=g["reference"],frame=g['sequence'],post_request=bool(g.get("post_request_motion")),guest_rpc_ms=(recv-sent)/1e6,host_publication_wait_ms=wait/1e6 if wait!=None else None,
    guard_ms=guard/1e6 if guard!=None else None,host_serve_ms=(serve-capture)/1e6,before_check_ms=(checked-recv)/1e6,
    upper_ms=upper/1e6,lower_ms=lower/1e6,allowed=g["allowed"],ack=g.get("runtime_ack"),hold=g.get("hold_confirmed"),verified=True))
 result=dict(trial=tr.name,box=box.name,formal=False,rows=rows,scope="Use this bound calculation for post-request frames. The timeline residual is relative to the old latest-frame clock formula. No correction is made to any actual timestamps.")
 persist(reviews/(tr.name+'-'+box.name+'-lift-bounds.json'),result)
 print([(r["frame"],r["guard_ms"],r['upper_ms'],r['verified'])for r in rows])
 return result
if __name__=="__main__":
 for path in sys.argv[1:]:
  box=Path(path)
  assert (box/'s4-box-audit.json').exists()
  lift_trace(box.parent,box)
  lift_bounds(box)
