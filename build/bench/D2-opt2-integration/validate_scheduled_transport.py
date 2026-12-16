"""Evaluate scheduler usage independently of whether the simulated move succeeded."""
from collections import Counter
from pathlib import Path
import json
import sys
import time

w = Path('build/bench/D2-hwaccel-verification')
sys.path.insert(0,str(w))
from settling import calculate

out = Path(sys.argv[1])
for _ in range(180):
    if (out/'scheduler-during-transport.json').is_file():break
    time.sleep(5)
else:raise SystemExit("No terminal scheduler archive")
raw=json.loads((out/'transport/round-01/result.json').read_text())['s3_live_ai']
stats=json.loads((out/'transport-mechanisms.json').read_text())
rows=json.loads((out/'scheduler-during-transport.json').read_text())
events=[json.loads(line) for line in (out/'ability-invocations.jsonl').read_text().splitlines()]
tasks=[s for t in raw.get('tasks',[]) for s in t['subtasks']]
executions={s['execution_id'] for s in tasks if s.get('execution_id')}
mapping={e['invocation_id']: e for e in events if e['workflow']==raw['workflow_id'] and e['execution'] in executions}
for row in rows:
    match=mapping.get(row['invocation'])
    row['business_execution']=match['execution'] if match and match['ability_task']==row['task'] else None
ok=[r for r in rows if all(r.get(k) for k in ('registered','begun','ended','unregistered'))]
joined=[r for r in ok if r['business_execution']]
diff={k:stats['after'][k]-stats['before'][k] for k in ('buffer_imported_objects','jobs_completed','jobs_cpu_caliber','jobs_wall_fallback','registration_rejects','jobs_over_budget','mode_switches')}
steady=calculate(out/'transport/round-01/s3-trajectory.jsonl')
phys=raw.get('physical') or {}
passed=(raw['status']=='completed' and len(executions)==4 and all(s['status']=='completed' for s in tasks)
        and steady['lifted_dual_contact_at_least_1s'] and steady['released_for_at_least_1s']
        and phys.get('end_grippers_released') and steady['final_xy_mm']<=5)
result=dict(workflow_id=raw.get('workflow_id'),status=raw['status'],physical_pass=bool(passed),
            elapsed_s=raw.get('e2e_wct_s'),physical=phys,settling=steady,actions=tasks,
            counter_deltas=diff,receipt_count=len(rows),balanced_count=len(ok),joined_count=len(joined),
            registered_by_task=dict(Counter(r['task'] for r in ok)),
            joined_by_class=dict(Counter(str(r['task_class']) for r in joined)),
            joined_executions=sorted({r['business_execution'] for r in joined}),
            remaining_registrations=stats['after']['registered']-stats['before']['registered'],
            all_jobs_accounted=diff['jobs_completed']==len(ok),receipts=rows)
sample_keys = ("before_cpu_ns", "after_cpu_ns", "before_cbs_exhaustions", "after_cbs_exhaustions")
samples = [r for r in joined if all(k in r for k in sample_keys)]
if samples:
    details = []
    for r in samples:
        details.append(dict(invocation=r['invocation'], execution=r['business_execution'], task=r['task'],
                            cpu_ns=r['after_cpu_ns']-r['before_cpu_ns'],
                            wall_ns=r['end_ns']-r['start_ns'],
                            exhaustions=r['after_cbs_exhaustions']-r['before_cbs_exhaustions']))
    analysis = dict(workflow_id=raw['workflow_id'], samples=len(samples), expected=len(joined),
                    counter_monotonic=all(min(x['cpu_ns'], x['exhaustions'])>=0 for x in details),
                    callbacks_with_exhaustion=sum(x['exhaustions']>0 for x in details),
                    callbacks_without_exhaustion=sum(x['exhaustions']==0 for x in details),
                    native_exhaustions=sum(x['exhaustions'] for x in details),
                    registered_jobs_marked_over_budget=diff['jobs_over_budget'], callbacks=details)
    with (out/'callback-budget-analysis.json').open('x') as f:
        json.dump(analysis,f,indent=2)
with (out/'scheduler-workflow-validation.json').open('x') as f:json.dump(result,f,indent=2)
print(result['status'],result['physical_pass'],result['registered_by_task'],result['joined_by_class'],diff)
