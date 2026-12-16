"""Read original, single or paired, formal Studio transcripts and separate absent telemetry."""
from pathlib import Path
import argparse
import json
from audit_carry_windows import persist, periods
from audit_design_s3_milestones import audit as milestones
from audit_trajectory_clock import inspect
import audit_jaw_transport, audit_load_preflight, audit_lift_stream

def read(p):
    return json.loads(p.read_text())

def audit(root):
    root=root.resolve()
    work=root.parent/'D2-opt2-integration'
    raw=read(root/'design-formal.json')
    release=read(root/'exp_a/scene-release.json')
    assert release['scene_released'] and release['guest_released'] and raw['formal'] and raw['submitted']
    matrix=read(work/'formal-matrix.json')
    assert matrix['profile']=='matched-cohort-v1'
    entry,=[v for c in matrix['formal_cells'] for v in c['trials'] if v['directory']==root.name]
    assert entry['passed']==raw['passed'] and entry['group']==raw['group']
    rows=[]
    for idx,r in enumerate(raw['rounds'],1):
        box=root/f'box-{idx:02d}'
        rd=box/'transport/round-01'
        trajectory=rd/'s3-trajectory.jsonl'
        summary={k:r.get(k) for k in ('terminal','model','completed_prefix','workflow','execution_ids','formal_checks','counts','max_lift_m','held_s','settled_s','final_xy_mm','elapsed_s','physical_success','mechanisms_verified')}
        def check(label,fn):
            try:
                summary[label]=fn()
            except (AssertionError, ValueError, FileNotFoundError, KeyError, TypeError, IndexError) as ex:
                summary[label]=dict(unavailable=type(ex).__name__,missing=Path(ex.filename).name if getattr(ex,'filename',None) else None)
        check('milestones',lambda:milestones(root,box))
        check('clock',lambda:inspect(trajectory))
        if trajectory.exists():
            observations=[json.loads(x)for x in trajectory.read_text().splitlines()]
            summary['dual_samples']=sum(bool(z['left_contact'] and z['right_contact'])for z in observations)
            summary['last_contact']=[observations[-1][k]for k in ('left_contact','right_contact')] if observations else None
        for task in ('SetOpening','CloseUntilContact','LiftHeldObject','Release'):
            check(task,lambda:audit_jaw_transport.audit(box,task))
        check('preflight',lambda:audit_load_preflight.audit(box))
        check('lift_stream',lambda:audit_lift_stream.audit(box))
        check('cycles',lambda:periods(box,raw['group']=='Opt1+Opt2'))
        summary['absent']=[f for f in ('feedback-window.json','design-qualification.json','control-period-verification.json') if not (box/f).exists()]
        rows.append(summary)
    return dict(trial=root.name,group=raw['group'],version=raw['rounds'][0].get('application_revision') if rows else None,registered=True,formal_pass=raw['passed'],boxes=rows)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('trial',type=Path)
    a.add_argument('--save',action='store_true')
    args=a.parse_args()
    result=audit(args.trial)
    if args.save:
        persist(args.trial.resolve().parent/'D2-opt2-integration'/'ce-validation'/'reviews'/(args.trial.name+'-matched-s3.json'),result)
    print(json.dumps(dict(trial=result['trial'],passed=result['formal_pass'],boxes=len(result['boxes']))))
