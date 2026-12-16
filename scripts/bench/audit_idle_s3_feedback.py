"""After a formal idle session, join the original feedback bursts to that session's own receipts."""
from pathlib import Path
import argparse, datetime, json, subprocess, sys, tempfile
from audit_carry_windows import persist, periods
import audit_jaw_transport, audit_load_preflight, audit_lift_stream

def read(path):
    return json.loads(path.read_text())

def collect(work,guest,trial,rows):
    # Only once, after all submitted boxes have terminal results and before retirement.
    if not rows or not all(r.get("terminal")=="completed" for r in rows):
        return
    out=work/'ce-validation'/'reviews'/(trial.name+'-postflight')
    out.mkdir(exist_ok=False)
    started=datetime.datetime.now().astimezone().isoformat()
    try:
        from scheduler_receipts import read_receipts
        start=read(trial/'formal-start.json')
        assert start['formal'] and start['load']=='idle' and start['scenario']=='S3'
        assert start['guest_pid']==int((guest/'run/pid').read_text())
        assert read(guest/'continue-run.json')['stage']==trial.name
        for idx,row in enumerate(rows,1):
            result=read(trial/f'box-{idx:02d}'/'transport/round-01/result.json')['s3_live_ai']
            assert result['workflow_id']==row['workflow'] and result['status']=='completed'
        data=read_receipts(guest,'feedback')
        persist(out/'guest-feedback.json',data)
        meta=dict(directory=trial.name,workflows=[r['workflow']for r in rows],guest_pid=start['guest_pid'],
            started=started,ended=datetime.datetime.now().astimezone().isoformat(),blocks=len(data),
            cycles=sum(len(e.get('samples',[]))for e in data),loads=sum(len(e.get('load_samples',[]))for e in data),after_result=True)
    except Exception as exc:
        meta=dict(directory=trial.name,error=type(exc).__name__,started=started)
    persist(out/'receipt.json',meta)

def audit(trial,save=False):
    trial=trial.resolve()
    work=trial.parent/'D2-opt2-integration'
    out=work/'ce-validation/reviews'/(trial.name+'-postflight')
    meta=read(out/'receipt.json')
    initial=read(trial/'formal-start.json')
    official=read(trial/'design-formal.json')
    rel=read(trial/'exp_a/scene-release.json')
    assert rel['guest_released'] and rel['scene_released']
    assert initial['load']=='idle' and initial['formal'] and official['formal'] and initial['scenario']=='S3'
    assert meta['directory']==trial.name and meta['after_result'] and meta['guest_pid']==initial['guest_pid']
    assert meta.get('workflows',[meta.get('workflow')])==[r['workflow']for r in official['rounds']]
    bursts=read(out/'guest-feedback.json')
    assert len(bursts)==meta['blocks']
    joint=official['group']=='Opt1+Opt2'
    used=set()
    report=[]
    for idx,row in enumerate(official['rounds'],1):
        box=trial/f'box-{idx:02d}'
        events=[json.loads(s)for s in (box/'ability-invocations.jsonl').read_text().splitlines()]
        owned={e['invocation_id']:e['ability_task']for e in events if e.get('workflow')==row['workflow']
               and e.get('execution') in row['execution_ids'] and e['event']=='action.terminal'}
        selected=[i for i,b in enumerate(bursts) if b['invocation'] in owned and b['task']==owned[b['invocation']]]
        assert not used.intersection(selected)
        used.update(selected)
        local=[bursts[i]for i in selected]
        data=dict(box=idx,workflow=row['workflow'],executions=row['execution_ids'],source_indices=selected,
                  load_samples=sum(len(e.get('load_samples',[]))for e in local))
        with tempfile.TemporaryDirectory()as temp:
            parent=Path(temp)/trial.name
            view=parent/box.name
            view.mkdir(parents=True)
            for name in ('formal-start.json','host-command-receipts.jsonl','clearance-commit-receipts.jsonl'):
                if (trial/name).exists():(parent/name).symlink_to(trial/name)
            for name in ('transport','ability-invocations.jsonl','gate-window.json','scheduler-window.json','before.json','after.json'):
                (view/name).symlink_to(box/name)
            (view/'design-qualification.json').symlink_to(box/'design-box.json')
            (view/'natural-box.json').symlink_to(box/'design-box.json')
            persist(view/'feedback-window.json',local)
            if joint:
                (view/'feedback-during-transport.json').symlink_to(view/'feedback-window.json')
                (view/'scheduler-during-transport.json').symlink_to(view/'scheduler-window.json')
                persist(view/'transport-mechanisms.json',dict(before=read(box/'before.json')['counters'],after=read(box/'after.json')))
                check=subprocess.run([sys.executable,'-B',str(work/'verify_control_periods.py'),str(view),'--s4-natural'],
                                     stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                if check.returncode:
                    raise ValueError("Unverified period data")
                verified=read(view/'control-period-verification.json')
                if save:persist(out/(box.name+'-control-periods.json'),verified)
            data['periods']=periods(view,joint)
            for task,fn in [('SetOpening',lambda:audit_jaw_transport.audit(view,'SetOpening')),
                            ('CloseUntilContact',lambda:audit_jaw_transport.audit(view)),
                            ('LiftHeldObject',lambda:audit_jaw_transport.audit(view,'LiftHeldObject')),
                            ('Release',lambda:audit_jaw_transport.audit(view,'Release')),
                            ('preflight',lambda:audit_load_preflight.audit(view)),('lift_stream',lambda:audit_lift_stream.audit(view))]:
                try:
                    v=fn()
                    data[task]=dict(verified=v.get('verified',v.get('transport_verified')),n=len(v.get('observations',[])))
                except (KeyError,ValueError,IndexError,AssertionError,TypeError,OSError) as exc:
                    data[task]=dict(verified=None,missing_or_incompatible=type(exc).__name__)
        report.append(data)
    result=dict(directory=trial.name,group=official['group'],boxes=report,unassigned_blocks=len(bursts)-len(used),
        consistent=bool(report and all(r['periods']['consistent'] for r in report) and len(used)==len(bursts)))
    if save:persist(out/'joined.json',result)
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial',type=Path)
    parser.add_argument('--save',action='store_true')
    args=parser.parse_args()
    print(json.dumps(audit(args.trial,args.save)))
