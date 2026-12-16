"""Archive the business-to-worker join keys before the disposable guest powers off."""
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, 'scripts/bench')
from common import SemanticClient, SemanticError

guest=Path(sys.argv[1])
cfg=json.loads((guest/'continue-run.json').read_text())
out=Path('build/bench')/cfg['stage']
prior_workflows=set()
if len(sys.argv)>2:
    box=int(sys.argv[2]);assert box in (1,2) and out.name.startswith("D2-formal-chain-idle-")
    if box==2:
        previous=json.loads((out/"box-01/transport/round-01/result.json").read_text())["s3_live_ai"]
        prior_workflows.add(previous["workflow_id"])
    out=out/f"box-{box:02}"
client=SemanticClient('http://127.0.0.1:'+str(cfg['port']),"http://127.0.0.1:"+str(cfg.get("physics_port",8036)),
                      'admin',(guest/'admin-password').read_text().strip(),target='starry',timeout=10)
client.login()
project=client.resolve_project()
seen={}
def observation_refs(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if key in ("revision","target_revision","observation_revision","scene_revision","object_ref","route_ref") and isinstance(item,str):
                yield key,item
            elif isinstance(item,(list,dict)):
                yield from observation_refs(item)
    elif isinstance(value,list):
        for item in value: yield from observation_refs(item)

with (out/'ability-invocations.jsonl').open('x', buffering=1) as stream, (out/'observation-lineage.jsonl').open('x', buffering=1) as lineage:
    while True:
        try:
            items=client.api('GET',f'/api/v1/projects/{project}/robot-executions')['executions']
            for ex in items:
                if not ex.get('workflow_id') or ex['workflow_id'] in prior_workflows: continue
                eid=ex['id']
                events=client.get_robot_execution(eid,after_sequence=seen.get(eid,0))['events']
                for event in events:
                    seen[eid]=max(seen.get(eid,0),event['sequence'])
                    payload=event.get('payload') or {}
                    if event["type"] in ("observation.recorded","action.terminal"):
                        refs=sorted(set(observation_refs(payload)))
                        if refs:
                            item=dict(workflow=ex["workflow_id"],execution=eid,sequence=event["sequence"],
                                      event=event["type"],invocation=payload.get("invocation_id"),
                                      task=payload.get("ability_task"),refs=refs)
                            lineage.write(json.dumps(item)+"\n")
                    if not payload.get('invocation_id'):continue
                    record={k:payload.get(k) for k in ('ability_task','invocation_id','action_id','action_key')}
                    record.update(workflow=ex['workflow_id'],execution=eid,skill=ex['skill_name'],
                                  sequence=event['sequence'],event=event['type'])
                    if len(sys.argv)>2 and event["type"]=="action.terminal" and payload.get("ability_task")=="PlanRoute":
                        answer=payload.get("result") or {}
                        target=answer.get("resolved_target") or {}
                        pose=target.get("pose") or {}
                        record["resolved_route"]=dict(route_ref=answer.get("route_ref"),target_ref=target.get("target_ref"),
                                                      frame=pose.get("frame_id"),position_m=pose.get("position_m"))
                    stream.write(json.dumps(record)+'\n')
        except (SemanticError,OSError):
            if not (guest/'run/pid').exists() or (out/'transport-mechanisms.json').exists():break
        if (out/'transport-mechanisms.json').exists():break
        if not (guest/'run/pid').exists():break
        time.sleep(8)
