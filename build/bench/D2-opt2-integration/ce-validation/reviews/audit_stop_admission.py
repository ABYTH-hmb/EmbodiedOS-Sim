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
import math
from audit_carry_windows import persist
def items_for(name):
 r=read(reviews/(name+'-stop-timing.json'))
 m=r['motion'];h=r["host_ms_from_request"][0]['t'];cur=r['samples'];g=r['guest_ms_from_server']
 start=next(z for z in reversed(cur)if z['offset_ms']<0)
 assert abs(m['prior_gap_ms']+start['offset_ms'])<1e-6
 path=[dict(t_ms=z["offset_ms"],distance_mm=round(math.dist(z['xy_mm'],start['xy_mm']),6),hold=z["hold"],loaded=z['loaded'])for z in cur if start["offset_ms"]<=z['offset_ms']<=r["timing"][1]]
 assert all(x["loaded"] for x in path)
 pre=next(z for z in reversed(path)if z["t_ms"]<=h["entry"])
 post=next(z for z in path if z["t_ms"]>=h["entry"])
 exceed=next((z for z in path if z['distance_mm']>=5),None)
 return dict(trial=name,command=r['command_id'],prior_gap_ms=m['prior_gap_ms'],first_received_5mm=exceed,received_before_host_entry=pre,received_after_host_entry=post,callback_bracketed_by_responses=r['timing'][0]<=h['effect']<=r['timing'][1],host_ms=h,physics_queue_ms=round(h['physics']-h['queue'],3),physical_callback_ms=round(h['effect']-h['physics'],3),sdk_get_ms=round(g['mujoco']['checked']-g['mujoco']['get'],3),request_to_settle_mm=m["request_to_settle_mm"],hold_to_settle_mm=m["hold_to_settle_mm"],strict=r["strict_full"],samples=path)
window=[items_for(f'D2-qual-loadedstop-{role}-r{ix}')for ix in (2,3,4)for role in ("opt2-feedback","opt12-cycles")]
for j in window:
 print(j['trial'],j['sdk_get_ms'],j['host_ms']['entry'],j['physics_queue_ms'],j['received_before_host_entry']['distance_mm'],j['received_after_host_entry']['distance_mm'],(j['first_received_5mm']or{}).get('t_ms'))
