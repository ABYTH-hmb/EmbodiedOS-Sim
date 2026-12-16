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
  rec['native_window_match']=rec['timing'][0]-1<=rec['effect_ms']<=rec['timing'][1]+1
 print('same ids',complete,'hold clock',rec.get('native_window_match'),rec.get('effect_ms'),rec.get('ack_to_effect_ms'))
 print('guest',guest_ms,'host',host_ms[:3])
 return rec
def trace_persist(rec, diagnosis, follow):
 import json
 rec["diagnosis"]=diagnosis
 rec["next"]=follow
 assert rec["id_linked"] and rec['native_window_match']
 persist(reviews/(rec['trial']+'-stop-timing.json'),rec)
 print("saved",rec["trial"])
