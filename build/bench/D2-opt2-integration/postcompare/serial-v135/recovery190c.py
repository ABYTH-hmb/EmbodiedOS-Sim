"""Do not discard or count a blocked observation as a physical command.
Keep the original fixed-count diagnostics alongside the design and recovery evidence."""
from pathlib import Path
import runpy,hashlib,json
R=Path(__file__).resolve().parent.relative_to(Path.cwd())
lib=runpy.run_path(str(R/'proofs.py'));read=lib['read'];lines=lib['jsonlines'];sha=lib['sha']
def one(b):
 t=b.parent;gates=read(b/'gate-window.json');release=[i for i,g in enumerate(gates)if g['task']=='Release'and g.get('allowed')and g.get('runtime_ack')]
 assert len(release)==2
 all_g=[g for g in gates if g.get('single_staged')and g['task']in ('MoveEndEffector','LiftHeldObject')]
 allowed=[g for g in all_g if g['allowed']]
 assert len(allowed)==14 and len(set(g['reference']for g in all_g))==len(all_g)
 assert sum(g['task']=='MoveEndEffector'for g in allowed)==12
 host=lines(t/'host-command-receipts.jsonl');commits=lines(t/'clearance-commit-receipts.jsonl')
 records=lines(t/'joint-depth-v132.jsonl');events=lines(b/'ability-invocations.jsonl')
 verified=[];blocked=[];retreat=[]
 for g in all_g:
  key=g['reference'];w,=[x for x in records if x['command']==key]
  assert g['post_request_motion'] and g['mode']=='kernel' and g['generation']==g['expected_generation']and g['buffer_released']
  assert all(g[k]==w[k]for k in ('sequence','size','sha256'))
  parts=w['pieces'];assert len(parts)>1 and all(0<z[2]<=z[3] for z in parts)
  assert [z[:2]for z in parts]==[[i,min(w['size']-i,4096)]for i in range(0,w['size'],4096)]
  assert all(x[3]<y[2]for x,y in zip(parts,parts[1:]))and g['host_request_ns']<=g['host_capture_ns']<=g['host_serve_ns']<=parts[0][2]
  after=gates.index(g)>release[-1]
  hit=[x for x in host if x['command']==key];issued=[x for x in commits if x['command']==key]
  detail=dict(reference=key,seq=w['sequence'],task=g['task'],size=w['size'],parts=len(parts),age_ms=g['age_upper_ns']/1e6,withdrawal=after,send_ms=(parts[-1][3]-parts[0][2])/1e6)
  if g['allowed']:
   assert g['runtime_ack'] and 0<=g['age_upper_ns']<=1500000000 and len(hit)==len(issued)==1 and issued[0]['accepted']
   assert key in read(b/'s4-box-audit.json')['motion']['commands']
   verified.append(detail)
   if after:retreat.append(detail)
  else:
   assert g['task']=='MoveEndEffector' and after and g['error_type']=='FrameRejected'
   assert g['age_upper_ns']>1500000000 and g['hold_confirmed'] and not g.get('runtime_ack') and not hit and not issued
   ev,=[v for v in events if v['invocation_id']==g['invocation'] and v['status']=='failed']
   assert ev['error_code']=='VISION_REJECTED'and ev['ability_task']==g['task']
   nxt=next(z for z in all_g if gates.index(z)>gates.index(g) and z['allowed'])
   assert nxt['task']==g['task'] and nxt['generation']==g['generation']and nxt['guest_request_ns']>g['hold_end_ns']
   assert nxt['sequence']>g['sequence'] and nxt['host_capture_ns']>g['host_capture_ns']
   follow,=[v for v in events if v['invocation_id']==nxt['invocation']and v['status']=='succeeded']
   assert ev['execution']==follow['execution']and ev['sequence']<follow['sequence']
   blocked.append(dict(detail,hold=True,not_submitted=True,failed=ev['sequence'],later=follow['sequence'],reobserved_sequence=nxt['sequence']))
 assert len(retreat)==4 and all(g['task']=='MoveEndEffector'for g in retreat)
 env=lib['functions']()
 return dict(entry=env['verify_scope112'](b),pace=env['streamed120'](b),joint=dict(verified=True,reads=verified,retreat=retreat,blocked=blocked,attempts=len(all_g),original_14_observations=len(all_g)==14,sha=sha(t/'joint-depth-v132.jsonl')))
def frames(t):
 boxes=[t/'box-01',t/'box-02']
 result={b.name:one(b)for b in boxes}
 observations=lines(t/'joint-depth-v132.jsonl');pair=lines(t/'pair-send-v120.jsonl')
 assert len(pair)==len({g['command']for g in pair})==2
 retries=[v for box in result.values()for v in box['joint']['blocked']]
 applied=[v for box in result.values()for v in box['joint']['reads']]
 assert len(applied)==28 and len(observations)==len({g['command']for g in observations})==28+len(retries)
 assert {g['command']for g in observations}=={v['reference']for v in applied+retries}
 assert len({g['command']for g in lines(t/'host-command-receipts.jsonl')})==48
 if not retries:lib['frameproof'](t)
 return result
