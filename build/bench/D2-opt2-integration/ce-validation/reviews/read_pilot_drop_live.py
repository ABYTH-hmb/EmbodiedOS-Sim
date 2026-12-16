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
def check_drop():
 print(datetime.datetime.now(),p.name,s["phase"],(p/'formal-start.json').is_file(),read(p/'exp_a/scene-release.json').get('guest_released'))
 print('relay',read(p/'relay-start.json'),[f.name for f in (p/'exp_a').glob('*.json')])
 for f in ("disconnect-intent","disconnected","reconnected","grasp-observation","pilot-reconnect","measurement"):
  e=read(p/(f+".json"))
  if e:print(f,[(k,e.get(k))for k in ("execution_id","disconnected","previous_connection","next_connection","reconnect_s","final_status","same_execution_completed","duplicate_violations","map_revision_advanced","checkpoint_xyz_errors_mm","passed","error","frames")if k in e])
 box=p/"box-01";r=box/"transport/round-01"
 if box.exists():
  print("inputs",[(f,(r/f).is_file())for f in ("s3-submitted.json","s3-approved.json","result.json")])
  rows=recs(r/"active-observations.jsonl")
  if rows:print([(k['skill_name'],k['status'],k.get('execution_id'))for k in rows[-1]["subtasks"]])
  if (r/"s3-trajectory.jsonl").is_file():
   z=recs(r/"s3-trajectory.jsonl")
   if z:print(len(z),z[-1]["left_contact"],z[-1]["right_contact"],[round(v,4)for v in z[-1]['tote_pos']])
check_drop()
