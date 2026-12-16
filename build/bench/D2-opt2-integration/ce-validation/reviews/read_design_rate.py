"""Read a closed trajectory without changing trial receipts or official denominators."""
from pathlib import Path
import json, sys, statistics
sys.path.insert(0, 'scripts/bench')
from audit_carry_windows import persist

def read(f):
    return json.loads(f.read_text()) if f.is_file() else {}

def measure(values):
    if len(values)<2:
        return dict(samples=len(values),actual_hz=None,in_range=False)
    delta=[(b-a)/1e6 for a,b in zip(values,values[1:])]
    hz=(len(values)-1)*1e9/(values[-1]-values[0])
    return dict(samples=len(values),actual_hz=hz,in_range=20<=hz<=50,
                first_ns=values[0],last_ns=values[-1],
                monotonic=min(delta)>0,median_gap_ms=statistics.median(delta),max_gap_ms=max(delta))

def audit(box):
    tr=box.parent
    folder=tr.parent/'D2-opt2-integration/ce-validation/reviews'
    rd=box/'transport/round-01'
    stamp=read(rd/'s3-submitted.json')
    approval=read(rd/'s3-approved.json')
    result=read(rd/'result.json')['s3_live_ai']
    ident=read(rd/'first-ready-proposal.json')
    verification=read(rd/'approved-plan-scope.json')
    qual=read(box/'design-qualification.json')
    windows=read(box/'s4-box-audit.json')['windows']
    official=read(folder/(tr.name+'-'+box.name+'-clock.json'))
    times=[]
    scenes=set()
    with (rd/'s3-trajectory.jsonl').open()as fp:
        for row in fp:
            v=json.loads(row)
            times.append(v['t_ns'])
            scenes.add((v['instance_id'],v['generation']))
    full=measure(times)
    assert official['samples']==len(times) and abs(full['actual_hz']-official['actual_hz'])<1e-8
    steps=[]
    for w in windows:
        if not w.get('step_ns'):
            continue
        a,b=w['step_ns']
        steps.append(dict(execution=w.get("execution"),skill=w['skill'],step_ns=[a,b],
                          pressure_verified=w['verified'],**measure([t for t in times if a<=t<=b])))
    request=[v.get('requested_trajectory_hz') for v in (stamp,approval,result)]
    checks=dict(rate_logged=request==[25.0]*3,within_range=full['in_range'] and full['monotonic'],
                no_clock_jump=not official['clock_anomalies'],one_scene=len(scenes)==1,
                same_workflow=bool(approval.get('workflow') and approval['workflow']==result.get('workflow_id')),
                four_steps=len(steps)==4 and [v['execution']for v in steps]==qual['execution_ids'],
                step_rate=len(steps)==4 and all(v['in_range']for v in steps))
    return dict(trial=tr.name,box=box.name,formal=False,requested_hz=request,sample_rate_checks=checks,
                samples=full,windows=steps,generations=sorted(v[1] for v in scenes),
                workflow=approval.get('workflow'),first_robot_ref=ident.get('robot_ref'),
                first_scope=verification.get('classification'),assigned=verification.get('robot_tasks_assigned'),
                first_payload_matched=verification.get('first_payload_matched'),user_messages=verification.get('user_messages'),
                note='Step intervals are observed running windows, not full execution durations or independent Exp-E trials.')

if __name__=='__main__':
    for arg in sys.argv[1:]:
        box=Path(arg)
        z=audit(box)
        f=box.parent.parent/'D2-opt2-integration/ce-validation/reviews'/(z['trial']+'-'+box.name+'-design-rate.json')
        persist(f,z)
        print(z['box'],z['sample_rate_checks'],z['requested_hz'],round(z['samples']['actual_hz'],5),z['samples']['max_gap_ms'],
              [round(r['actual_hz'],4) if r.get("actual_hz") else None for r in z['windows']],
              z['first_robot_ref'],z['first_scope'],z['assigned'],z['first_payload_matched'])
