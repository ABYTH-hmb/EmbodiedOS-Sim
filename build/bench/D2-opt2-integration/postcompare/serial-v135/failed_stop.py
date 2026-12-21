"""Independent accounting of a failed physical measurement, never a pass."""
from pathlib import Path
import json,hashlib,math
B=Path('build/bench');W=B/'D2-opt2-integration';P=W/'postcompare';R=P/'serial-v135';H=P/'stop-v133b'
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def failure(n,entry,active):
 assert __debug__ and n>0 and entry['index']==entry['group_round']==n and entry['formal']
 assert not entry['accepted133'] and not entry['passed'] and not entry['physical_pass']
 assert entry['paired'] and entry['policy_ok'] and entry['schedule_ok']
 reg=read(H/'registration.json')['runs'][n-1]
 assert reg['directory']==entry['directory'] and reg['slide_limit_mm']==reg['motion_threshold_mm']==5
 assert reg['formal']and reg['group_round']==n and reg['solver_seconds']==3 and reg['vcpu']==1 and reg['mib']==4096
 p=B/entry['directory'];c=H/('confirmed-%02d.json'%n)
 assert sha(c)==entry['review133']and read(c)=={k:v for k,v in entry.items()if k!='review133'}
 assert read(W/'ce-validation/jobs'/(p.name+'.json'))==reg
 assert sha(W/'ce-validation/runs'/(p.name+'.json'))==entry['receipt']
 assert sha(p/'result.json')==entry['sha256']==entry['result']
 q=read(p/'result.json');assert not q['passed']and q['formal']and q['group_round']==n
 assert [k for k,v in q['checks'].items()if not v]==['request_limit']
 assert q['checks']==entry['checks']and q['status'] in ('stopped','interrupted')and q['hold']
 assert q['execution']==entry['execution']and q['execution']!=q['duplicate_execution']and q['invalid_http']==422 and not q['commands']['invalid']
 assert q['seed_image']==active['seed']==reg['seed_image'] and q['kernel']==active['kernel']==reg['kernel']==read(p/'exp_a/boot-evidence.json')['kernel_sha256']
 assert q['request_to_settle_mm']==entry['stop_mm']>=5 and 0<=q['peak_after_hold_mm']==entry['hold_mm']<5 and math.isfinite(q['ack_ms'])
 assert q['counters']['accel_worker_grants']==q['counters']['accel_worker_finishes']>=2
 assert q['counters']['buffer_imported_objects']>=2 and q['counters']['vision_frame_accepts']>=2
 rel=read(p/'exp_a/scene-release.json');assert rel['scene_released'] and rel['guest_released']
 proof=H/(p.name+'-reviewed.json');assert sha(proof)==q['review']==entry['review']
 assert all(sha(p/name)==digest for name,digest in read(proof)['files'].items())
 outcome=read(p/'empty-stop/outcomes.json')[-1]
 assert outcome['execution_id']==q['execution']and outcome['safe']and outcome['physical_state']=='hold' and not outcome['requires_intervention']
 stop=read(p/'empty-stop/stop.json')
 distance=1000*math.sqrt(sum((a-b)**2 for a,b in zip(stop['pos_at_stop_cmd'],stop['pos_after_settle'])))
 assert abs(distance-entry['stop_mm'])<1e-5
 trace=read(H/(p.name+'-trace.json'));assert not trace['passed']and trace['release']and trace['invalid']and trace['duplicate']
 assert trace['execution']==entry['execution'] and abs(trace['delta_mm']-distance)<1e-5
 assert q['request_to_effect_ms']>0 and q['request_to_hold_ms']>=q['request_to_effect_ms']
 return q
def reviewed_loss(n,entry,active):
 q=failure(n,entry,active)
 doc=read(R/'stop138'/('loss-%02d.json'%n))
 assert doc['formal'] and not doc['passed'] and doc['trial_sha']==entry['sha256'] and doc['record_sha']==entry['review133']
 assert doc['execution']==q['execution']and doc['distance']==q['request_to_settle_mm']and doc['held']==q['peak_after_hold_mm']
 return q
