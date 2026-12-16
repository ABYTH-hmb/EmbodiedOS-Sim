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
if len(sys.argv)==2:
 assert sys.argv[1].startswith("D2-qual-loadedstop-") and "/" not in sys.argv[1]
 p=b/sys.argv[1]
assert read(p/'measurement.json')['revision']=='stop-atomic-v1'
if s['phase']=='running':print("running");sys.exit(0)
from audit_carry_windows import persist
from audit_trajectory_clock import inspect as clock_audit
from native_loaded_stop import stop_metrics, carrying
from audit_jaw_transport import audit as jaw
from audit_lift_stream import audit as lift_stream
from audit_load_preflight import audit as load_check
import math,hashlib
def stop_read(trial):
 box=trial/'loaded-stop'
 m=read(trial/'measurement.json')
 job=read(q/'jobs'/(trial.name+'.json'))
 phase=read(q/'runs'/(trial.name+'.json'))['phase']
 assert job['kind']=='loadedstop'and not m['formal']and m["experiment"]=="F1" and job['source_sha256']==hashlib.sha256((d/'native_loaded_stop.py').read_bytes()).hexdigest()
 assert read(trial/'exp_a/scene-release.json')['guest_released'] and read(trial/'exp_a/scene-release.json')['scene_released']
 assert m['injected']and len(set(m['executions']))==3 and all(r["status"]=="completed"for r in m['preparation'])
 assert m["executions"]==[read(box/("step-%s-ack.json"%n))["execution"]for n in range(1,4)]
 start=read(box/"before.json")
 raw=recs(box/'carry.jsonl');prep=recs(box/'approach-grasp.jsonl')
 assert all(s['generation']==m["generation"]and s['instance_id']==read(trial/'formal-start.json')['scene']for s in raw+prep)
 evt=read(box/'stop-response.json')
 assert evt["execution"]==read(box/"stop-intent.json")["execution"]==m["executions"][-1]==m["execution_id"]
 assert evt['reply_ns']>=evt['request_ns']>=read(box/'stop-intent.json')['trigger_ns']
 assert (evt['reply_ns']-evt['request_ns'])/1e6==m["stop_ack_ms"]
 t=evt["request_ns"]
 motion=stop_metrics(raw,t,start['initial_z'])
 assert motion==m["motion"]and m['stop_verified']and all(m['checks'].values())
 assert [r['execution'] for r in read(box/'stop-outcomes.json')]==[evt['execution']]
 assert all(r['safe']and r['state']=='hold' for r in read(box/'stop-outcomes.json'))
 assert m["hold_drift_pass"]==(motion["hold_to_settle_mm"]<5) and m["strict_request_pass"]==(motion["request_to_settle_mm"]<5)
 for path in ("carry.jsonl","approach-grasp.jsonl"):
  assert not clock_audit(box/path)["requires_review"]
 for op in ("LiftHeldObject","SetOpening","CloseUntilContact"):
  assert jaw(box,op)==read(box/(op+".json")) and jaw(box,op)["verified"]
 assert lift_stream(box)["transport_verified"]
 loads=load_check(box)
 assert all(v["safe_admission"]and v['confirmed_window']and v["state_window"]for v in loads['preflights'])
 assert all(v['confirmed_window'] and v['state_span_ms']>=500 for v in loads["observations"]if v["task"]=="VerifyGrasp")
 jobs=sum(v['matched_jobs']for v in loads['observations'])
 cycles=sum(v['readings']for v in loads['observations'])
 assert jobs==m["counts"]["jobs_completed"]==cycles*int(job['group']=='Opt1+Opt2')
 win=[dict(offset_ms=(x["t_ns"]-t)/1e6,hold=x["in_hold"],loaded=carrying(x,start['initial_z']),xy_mm=[v*1000 for v in x["base_pos"][:2]])for x in raw if -50_000_000<x["t_ns"]-t<motion["hold_ns"]-t+80_000_000]
 last=next(r for r in reversed(win)if not r['hold'])
 stamps=[r["received_ns"] for r in recs(trial/'host-command-receipts.jsonl')if r["received_ns"]>=t]
 first_hold=next(r for r in win if r["hold"] and r["offset_ms"]>=0)
 out=dict(trial=trial.name,group=m["group"],formal=False,revision=m['revision'],phase=phase,executions=m['executions'],trigger=read(box/'stop-intent.json'),ack_ms=m['stop_ack_ms'],terminal=m['final_status'],outcomes=read(box/'stop-outcomes.json'),
    motion=motion,final_in_hold=raw[-1]['in_hold'],contacts_at_stop=motion["loaded_on_hold"],pre_stop_high_mm=(max(x['tote_pos'][2]for x in prep)-start["initial_z"])*1000,strict_full=m['passed'],post_hold_threshold=m['hold_drift_pass'],strict_request_threshold=m["strict_request_pass"],
    timing=[last["offset_ms"],first_hold["offset_ms"]],samples=win,post_stop_motion_commands=len(stamps),sample_hz=m["sample_hz"],load_periods=cycles,matched_jobs=jobs,counts=m["counts"],original_scene_released=True,
    next="Keep simulated hold, strict command-to-settle result, original trace and raw status independently. Do not rerun an existing command. Compare same-version other group. Investigate delivery path without changing movement speed or limits.")
 persist(reviews/(trial.name+'-recovery.json'),out)
 print(trial.name,phase,m['final_status'],m['stop_ack_ms'],out["timing"],motion["request_to_settle_mm"],motion["hold_to_settle_mm"],motion["peak_after_hold_mm"],out["pre_stop_high_mm"],len(stamps),cycles,jobs,m["sample_hz"])
 return out
from audit_carry_windows import persist
def stop_trace_review(trial):
 box=trial/'loaded-stop'
 rec=read(reviews/(trial.name+'-recovery.json'))
 evt=read(box/'stop-response.json'); eid=evt["execution"]
 assert rec["executions"][-1]==eid
 g=read(trial/'guest-stop-timing.json')
 h=recs(trial/'host-stop-timing.jsonl')
 calls=[x for x in recs(box/"ability-invocations.jsonl") if x['execution']==eid and x['ability_task']=='FollowRoute']
 nav=calls[0]; inv=nav['invocation_id'];cmd=inv+':command'
 sent=[x for x in recs(trial/'host-command-receipts.jsonl')if x['command']==cmd]
 assert len(sent)==1 and sent[0]['received_ns']<evt['request_ns'] and rec['post_stop_motion_commands']==0
 assert read(reviews/(trial.name+"-active-stop.json"))['verified']
 names=dict(server=eid,pilot=eid,runner=nav['action_id'],execution=inv,mujoco=cmd)
 parts={x['Part']:x["At"]for x in g if names.get(x['Part'])==x['ID']}
 t0=evt['request_ns']
 stop=[x for x in h if x['Part']=='stop_command'and x['ID']==cmd and x['At']['entry']>=t0]
 effects=[x for x in h if x["At"]["entry"]>=t0]
 complete=len(stop)==1 and len(parts)==len(names)==len(g)
 t_guest=parts.get("server",{}).get("entry")
 def ms(vals,start):return {k:round((v-start)/1e6,3)for k,v in sorted(vals.items(),key=lambda kv:kv[1])}
 guest_ms={k:ms(vals,t_guest)for k,vals in parts.items()} if t_guest else {}
 host_ms=[dict(part=x['Part'],t=ms(x['At'],t0))for x in effects]
 rec.update(id_linked=complete,route_id=nav['action_id'],invocation_id=inv,command_id=cmd,host_receipts=len(sent),
             guest_ms_from_server=guest_ms,host_ms_from_request=host_ms,trace_files=["guest-stop-timing.json","host-stop-timing.jsonl"])
 if complete:
  assert all(len(set(x['At'].values()))==len(x['At'])for x in g)
  elapsed=stop[0]['At']['effect']-t0
  rec['effect_ms']=round(elapsed/1e6,3)
  rec['ack_to_effect_ms']=round(rec['effect_ms']-rec['ack_ms'],3)
  rec['native_window_match']=rec['timing'][0]<=rec['effect_ms']<=rec['timing'][1]
 print('same ids',complete,'hold clock',rec.get('native_window_match'),rec.get('effect_ms'),rec.get('ack_to_effect_ms'))
 print('guest',guest_ms,'host',host_ms[:3])
 return rec

if not (reviews/(p.name+"-recovery.json")).exists():r=stop_read(p)
rec=stop_trace_review(p)
print(rec['counts'])
db=read(p/'guest-stop-db.json')
m=read(p/'measurement.json')
assert m['journal_verified'] and db and {i['part']for i in db}=={'pilot','execution'}
assert all(i['journal']=='wal'and i['synchronous']==2 for i in db)
rec['mode_receipts']=db
k=rec['guest_ms_from_server']
base=next(i for i in read(reviews/"stop-wal-v1-pair-r4.json")["summary"]if i["group"]==rec["group"])
save=[round(k[u][b]-k[u][a],3)for u,a,b in (("pilot","save","cancel"),("runner","save","http"),("execution","save","saved"))]
assert read(p/'seed-storage.json')["stop_modules"]["semantic-server"]==read(b/base["trial"]/'seed-storage.json')["stop_modules"]["semantic-server"]
stamp=read(p/'runtime-clearance-version.json')
control=read(reviews/"stop-atomic-v1-contract.json")
assert stamp['atomic_api']==control['api'] and stamp['atomic_builder']==control['host_builder']
new=read(p/'seed-storage.json'); old=read(b/base['trial']/'seed-storage.json')
assert all(new['stop_modules'][key]==old['stop_modules'][key]for key in ("execution","semantic-pilot","semantic-server"))
assert new['stop_modules']['mujoco']['after']==control['sdk']!=old['stop_modules']['mujoco']['after']
assert new['original_solver_sha256']==old['original_solver_sha256']
for name in ('gate','skill','place','stop'):
 assert (reviews/(p.name+'-active-'+name+'.json')).is_file()
host,=[row for row in recs(p/'host-stop-timing.jsonl') if row['Part']=='stop_command']
sent,=[row for row in recs(p/'host-command-receipts.jsonl') if row['command']==host["ID"]]
assert sent['command']==rec['command_id']
assert all(sent[key]==host[key] for key in ('robot','scene','generation'))
assert host['generation']==m['generation']and host['scene']==read(p/"formal-start.json")["scene"]
t=host['At']
assert t["entry"]<=t["lock"]<=t["validated"]<=t["queue"]<=t["physics"]<=t["effect"]<=t["return"]
u=k['mujoco']
assert m["atomic_verified"]and 'get' not in u and 'reconcile' not in u and u['bound']<=u['checked']<=u['post']
rec.update(atomic_stop=True,atomic_checked_ack=host,atomic_submission=sent,atomic_api=stamp['atomic_api'],sdk_pre_post_ms=round(u['post']-u['entry'],3),sdk_prequeries=0,stop_post_count=1)
print('bound',rec["sdk_pre_post_ms"],rec['host_ms_from_request'][0]['t']['entry'],rec["effect_ms"])
rec.update(baseline=base['trial'],save_ms=save,save_total_ms=round(sum(save),3),save_drop_pct=round((1-sum(save)/base['save_total_ms'])*100,2),effect_drop_pct=round((1-rec['effect_ms']/base["physical_effect_ms"])*100,2))
print(len(db),save,rec["save_total_ms"],rec["save_drop_pct"],rec["effect_drop_pct"],rec["strict_full"])
def trace_persist(rec, diagnosis, follow):
 import json
 rec["diagnosis"]=diagnosis
 rec["next"]=follow
 assert rec['id_linked']
 persist(reviews/(rec['trial']+'-stop-timing.json'),rec)
 print("saved",rec["trial"])
rec['callback_in_received_bracket']=rec['timing'][0]<=rec["effect_ms"]<=rec['timing'][1]
rec['snapshot_time_basis']='common.py _capture_once reads t_ns after client.get_mujoco_snapshot, using response receipt. Actual acquisition precedes this. There is no one-way delay correction or distance tolerance.'
rec['physics_wait_ms']=round(rec['host_ms_from_request'][0]['t']['physics']-rec['host_ms_from_request'][0]['t']['queue'],3)
def session_metrics(trial):
 sess=read(trial/"studio-session.json")
 event=read(trial/"loaded-stop/stop-response.json")
 if not sess:print("no session evidence");return None
 print('session',sess['verified'],[(row["method"],row.get('status'),row.get('will_close'),row.get("reused"),row.get("error")) for row in sess["requests"]])
 if not event:return None
 a,z=sess['requests'][-2:]
 assert a['execution']==z['execution']==event['execution']
 t=event["request_ns"];v=event["reply_ns"]
 assert t<=z['enter']<=z['sent']<=z['received']<=z['finished']<=v
 times={k:round((z[k]-t)/1e6,3)for k in ("enter","connect","ready","sent","headers","received","finished") if k in z}
 print("stop_ms",times)
 return dict(verified=sess["verified"],execution=z["execution"],prior_idle_ms=round((z["enter"]-a["finished"])/1e6,3),send_to_headers_ms=round((z["headers"]-z["sent"])/1e6,3),times_ms=times)

rec['studio_session']=session_metrics(p)
assert m["session_verified"] and rec["studio_session"]["verified"]
if not (reviews/(p.name+'-stop-timing.json')).exists():
 trace_persist(rec, "Studio start socket matched. Single generation-bound POST, identity and WAL FULL checked. See measured durations and independent strict and post-hold criteria.", "Check matched pair timings before any further changes, preserve failure records.")
