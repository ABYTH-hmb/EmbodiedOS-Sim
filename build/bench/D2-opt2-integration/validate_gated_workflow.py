"""Join exact frame, kernel decision, business execution, host command and trajectory."""
from pathlib import Path
import json,sys
out=Path(sys.argv[1]);read=lambda p:json.loads(p.read_text())
r=read(out/'clock-workflow-validation.json');g=read(out/'gate-during-transport.json')
stats=read(out/'transport-mechanisms.json');events=[json.loads(l) for l in (out/'ability-invocations.jsonl').read_text().splitlines()]
host=[json.loads(l) for l in (out/'host-command-receipts.jsonl').read_text().splitlines()] if (out/'host-command-receipts.jsonl').exists() else []
ev={(e['invocation_id'],e['ability_task']):e['execution'] for e in events if e['workflow']==r['workflow']}
accepted={(e['command'],e['scene'],e['generation']):e for e in host}
deltas={k:stats['after'][k]-stats['before'][k] for k in ('vision_frame_accepts','vision_frame_rejects','jobs_completed','buffer_imported_objects','accel_worker_grants','accel_worker_finishes')}
motion=[v for v in g if v['boundary']=='motion'];locate=[v for v in g if v['boundary']=='locate']
for row in g:
    row['execution']=ev.get((row['invocation'],row['task']))
    event=accepted.get((row['reference'],row['scene'],row['generation']))
    if row['boundary']=='motion' and event:
        row['host_arrival_ns']=event['received_ns']
        row['capture_to_host_command_ns']=event['received_ns']-row['host_capture_ns']
arrivals = sum(v.get("host_arrival_ns") is not None for v in motion)
num_matches = sum(bool(v.get("execution") and v.get("host_arrival_ns")) for v in motion)
all_ids = [v["reference"] for v in motion]
unique_arrivals = len(set(all_ids)) == len(all_ids) and all(sum(
    e["command"] == v["reference"] and e["scene"] == v["scene"] and e["generation"] == v["generation"]
    and e["robot"] == v["robot"] for e in host) == 1 for v in motion)
stale=None
if (out/'stale-evidence.json').is_file():
    stale=read(out/read(out/'stale-evidence.json')['verified_trial']/'verification.json')
example_blocked=bool(stale and stale['passed'] and host and not any(v['command']==stale['command'] and v['scene']==stale['scene'] for v in host))
verified=bool(motion and locate and unique_arrivals and num_matches==len(motion) and all(v.get('execution') and v['allowed'] and v['age_upper_ns']<=1500000000 for v in g) and deltas['vision_frame_accepts']==len(g) and not deltas['vision_frame_rejects'])
with (out/'frame-gate-workflow.json').open('x') as f:
    json.dump(dict(workflow=r['workflow'],physical_pass=r['physical_pass'],gate_verified=bool(verified and example_blocked),normal_gate_verified=verified,elapsed_s=r['elapsed_s'],deltas=deltas,motions=len(motion),localizations=len(locate),host_motion_matches=num_matches,host_command_arrivals=arrivals,unique_host_commands=unique_arrivals,stale_positive_control=(example_blocked if stale else None),events=g),f,indent=2)
print('physical',r['physical_pass'],'frame gate',verified,'motion',len(motion),'locate',len(locate),'positive command matches',num_matches,flush=True)

archive_only=(sys.argv[2:]==['--archive-all-fresh-comparator'] and (out.name.startswith('D2-diag-reobserve-') or (out.parent.name.startswith('D2-formal-chain-idle-') and out.name in ('box-01','box-02'))) and
              'grasp-clearance-reobservation' in read(out/'exp_a/boot-evidence.json')['mechanisms'])
if not archive_only and not (verified and r['physical_pass'] and r['clock_verified'] and (stale is None or example_blocked)):
    raise SystemExit('Workflow evidence or physical acceptance incomplete; see trial results')
