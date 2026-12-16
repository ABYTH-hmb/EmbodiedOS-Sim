"""Reconcile the original failed, approved F2 workflow. No execution or replacement."""
from pathlib import Path
import os,sys,fcntl,hashlib
from contextlib import ExitStack
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
import run_matched_pilot_drop_v1 as c
from run_formal_motion import read,sha,persist,replace
from verify_matched_pilot_boot import schedule
PRIOR='b803958ad7618475003b3aae167183f0dc640a44b240277021933a66d002c149'
OUT=c.OUT/'chatmodel-504-13'
def audit(row):
    assert __debug__ and row==schedule()['runs'][12]
    assert (row['index'],row['group'],row['group_round'],row['attempt'])==(13,'Opt2',7,1)
    assert row['formal'] and row['load']=='idle' and row['scenario']=='S5' and row['experiment']=='F2'
    assert all(sha(Path(p))==v for p,v in row['source_sha256'].items())
    root,job,receipt,mark=c.paths(row)
    assert read(job)==row and sha(receipt)=='39f7ae386ff5dfeccf782f0331d04d4d21d110f4608221286170b23358a41788'
    run=read(receipt)
    assert run['phase']=='needs_review' and run['returncode']==1 and run['directory']==root.name
    box=root/'box-01'
    rr=box/'transport/round-01'
    assert sha(root/'measurement.json')=='d94f99c948e0313e9d3e46bb420753fb3217b75aa336057b6d35cfcbd39fae5f'
    assert sha(rr/'result.json')=='6b63ff78c720ee36c990c56600fe9639ecf79b55c9300b4c708fb3c9db845513'
    m=read(root/'measurement.json')
    assert all(m[k]==v for k,v in row.items()) and not m['passed'] and not m['injected'] and m['reason']=='workflow_or_scene_incomplete'
    start=read(root/'formal-start.json')
    assert all(start[k]==row[k] for k in ['scenario','formal','experiment','load','kernel','resources','prompt_sha256','protocol','input_condition'])
    assert start['model']=='deepseek-flash' and start['seed']==7 and start['gate']=='kernel' and start['delay_ms']==start['ablation']==0
    assert row['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert read(root/'seed-storage.json')['top_sha256']==row['seed_image'] and read(root/'qemu-identity.json')['kvm_vm_open']
    info=read(root/'https-mss.json')
    assert info['bytes']==1200 and info['source']==row['https_mss_source_sha256']
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released'] and release['guest_pid']==start['guest_pid']
    scene=start['scene']
    assert scene==release['retired_scene']==release['original_scene']
    power=read(root/'host-power.json')
    assert power['verified'] and power['uninterrupted'] and not power['events']
    result=read(box/'design-box.json')
    assert all(result[k]==v for k,v in c.box_result(box).items())
    raw=read(rr/'result.json')['s3_live_ai']
    assert raw['model']==start['model'] and raw['prompt_submitted'] and result['submitted']
    assert raw['initial_user_message']['verified'] and raw['initial_user_message']['followup_user_messages']==0
    assert hashlib.sha256(raw['prompt'].encode()).hexdigest()==row['prompt_sha256']
    assert result['live_plan_verified'] and result['model_calls']==raw['metering']['calls']==5
    submit=read(rr/'s3-submitted.json')
    first=read(rr/'first-ready-proposal.json')
    appr=read(rr/'s3-approved.json')
    scope=read(rr/'approved-plan-scope.json')
    refs=scope['references']
    wf=raw['workflow_id']
    assert wf==appr['workflow']==scope['workflow']==result['workflow'] and wf
    assert raw['conversation_id']==appr['conversation']==refs['conversation']==first['conversation']==submit['conversation']==scope['conversation']
    assert raw['proposal_id']==appr['proposal']==refs['proposal']==first['proposal']
    assert submit['monotonic_ns']<appr['monotonic_ns'] and first['status']=='ready' and appr['revision']==first['revision']==1
    assert refs['status']=='approved' and refs['payload_sha256']==first['payload_sha256'] and scope['first_payload_matched']
    assert scope['classification']=='missing_evidence' and not refs['robot_ref'] and scope['user_messages']==1
    assert raw['status']==raw['observed_workflow_status']==scope['workflow_status']==result['terminal']=='failed'
    assert not raw['observation_errors'] and not raw['paused_tasks'] and not raw['pending_interactions'] and not raw['reconciliation_events']
    task,=raw['tasks']
    assert task['status']=='failed' and task['subtasks']==[] and 'status code: 504' in task['reason'] and 'ChatModel' in task['reason']
    assert '504 Gateway Time-out' in (rr/'runner.log').read_text() and 'Recorded unsuccessful trial after checking for an active workflow' in (box/'run.log').read_text()
    assert not result['execution_ids'] and not result['executions'] and not result['steps'] and not result['passed'] and not result['physical_success']
    relay=read(root/'relay-start.json')
    assert relay['loopback'] and relay['port']==row['relay'] and relay['direct']!=relay['port']
    pilot=read(root/'pilot-reconnect.json')
    assert pilot==dict(read(root/'grasp-observation.json'),final_connection=1)
    assert not pilot['disconnected'] and not pilot['reconnected'] and not pilot.get('execution_id')
    assert pilot['frames']==[['pilot_drop_v1_native.py',28]] and pilot['error']=='RuntimeError'
    assert 'No running workflow grasp' in (W/'pilot_drop_v1_native.py').read_text().splitlines()[27]
    assert not any((root/p).exists()for p in ('disconnect-intent.json','disconnected.json','reconnected.json','execution-rows-after.json','offline-event-check.json','host-command-receipts.jsonl'))
    before=read(box/'before.json')
    gen=before['generation']
    assert gen==read(box/'before-reset.json')['generation']+1==pilot['generation']==scope['generation']
    assert scene==pilot['scene_instance_id']==scope['scene']==before['scene'] and result['scene_ids']==[scene] and result['generations']==[gen]
    assert before['counters']==read(box/'after.json') and (box/'ability-invocations.jsonl').stat().st_size==0
    for window in ('accel','feedback','gate','grasp-dispatch','ik-stop','offline-events','scheduler','vision'):
        assert read(box/(window+'-window.json'))==[]
    assert not any(result['counts'].values())
    path=rr/'s3-trajectory.jsonl'
    clock=c.inspect(path)
    assert not clock['requires_review'] and clock['rate_in_range'] and not clock['clock_anomalies']
    samples=c.lines(path)
    phy=raw['physical']
    assert len(samples)==clock['samples']==result['trajectory_samples']==phy['sample_count']==628
    assert all(s['instance_id']==scene and s['generation']==gen and s['tote_observed'] and not (s['left_contact'] or s['right_contact']) for s in samples)
    assert phy['end_grippers_released'] and phy['path_length_m']==result['held_s']==0 and phy['ttfm_s'] is None
    assert 0<=result['max_lift_m']==phy['max_tote_lift_m']<.0001 and result['final_xy_mm'] is None
    assert result['elapsed_s']==raw['e2e_wct_s']
    delta={k:0 for k in ('jobs_completed','accel_worker_grants','accel_worker_finishes','submissions','vision_frame_accepts','vision_frame_rejects')}
    assert all(k in before['counters'] for k in delta)
    return dict(workflow=wf,executions=[],grasp=None,scene=scene,generation=gen,terminal='failed',submitted=True,
        failure='approved_workflow_chatmodel_http_504_before_first_subtask',measured_failure=True,
        scope_classification=scope['classification'],first_payload_matched=True,robot_reference_verified=False,
        reconnect_s=None,duplicate_violations=None,map_error_mm=None,offline_count=None,final_xy_mm=None,
        terminal_distance_to_slot_mm=result['terminal_distance_to_slot_mm'],max_lift_m=result['max_lift_m'],
        held_s=0.0,released_s=None,physical_success=False,contacts=0,path_m=0.0,
        duration_s=result['elapsed_s'],first_proposal_s=raw['ttfp_s'],model_calls=result['model_calls'],
        clock_audit=clock,counters=delta,workers=0,periods=0,jobs=0,cycles=0,command_count=0,
        checks=dict(live_model=True,approval_receipt=True,plan_scope=False,workflow_completed=False,
            running_grasp=False,disconnect=False,reconnect=None,original_execution=None,physical=False,
            mechanisms_used=False,clock=True,guest_and_scene_released=True))
def proof_for(row):
    root,job,receipt,mark=c.paths(row)
    evidence=audit(row)
    files=[p for p in (root/'box-01').rglob('*')if p.is_file()]
    files.extend(p for p in root.glob('*.json')if p.name!='result.json')
    files.extend([root/'exp_a/scene-release.json',root/'exp_a/boot-evidence.json'])
    return dict(files={str(p.relative_to(root)):sha(p)for p in sorted(files)},evidence=evidence,terminal=sha(receipt),job=sha(job))
def archived(row,mat):
    root,job,receipt,mark=c.paths(row)
    ann=read(mark)
    proof=c.OUT/(root.name+'-reviewed.json')
    result=read(root/'result.json')
    assert read(proof)==proof_for(row) and sha(proof)==ann['review']==result['review']
    assert sha(receipt)==ann['receipt'] and sha(root/'result.json')==ann['result']
    assert ann['phase']=='verified' and ann['formal'] and ann['directory']==root.name
    assert not ann['passed'] and not ann['injected'] and not result['passed'] and not result['injected']
    assert result==c.select(mat,row['group'])['trials'][6]
    assert all(result[k]==v for k,v in read(proof)['evidence'].items())
    return ann
def reconcile(write):
    assert __debug__ and W==c.W.resolve()
    series=schedule()['runs']
    row=series[12]
    root,job,receipt,mark=c.paths(row)
    run=read(receipt)
    assert sha(c.MATRIX)==PRIOR==read(c.OUT/'after-12.json')['matrix']==read(W/'formal-coverage-audit.json')['matrix_sha256']
    assert read(c.STATE)==run and not mark.exists() and not (root/'result.json').exists()
    mat=read(c.MATRIX)
    c.checks(W,mat)
    for prev in series[:12]: c.archived(prev,mat)
    assert not any(p.exists()for nxt in series[13:]for p in c.paths(nxt))
    p=proof_for(row)
    ev=p['evidence']
    assert all(t['workflow']!=ev['workflow']for col in mat['formal_cells']if col['case']==c.CASE for t in col['trials'])
    cell=c.select(mat,row['group'])
    assert (cell['attempted'],cell['passed'],cell['failed'],cell['missing'])==(6,6,0,4)
    print('confirmed',root.name,ev['failure'],ev['duration_s'],ev['clock_audit']['samples'],ev['workflow'],flush=True)
    if not write:return
    OUT.mkdir(exist_ok=True)
    persist(OUT/'before.json',mat)
    proof=c.OUT/(root.name+'-reviewed.json')
    persist(proof,p)
    result=dict(read(root/'measurement.json'),**ev)
    result.update(started=run['started'],ended=run['ended'],review=sha(proof))
    persist(root/'result.json',result)
    cell['trials'].append(result)
    cell['attempted']+=1
    cell['failed']+=1
    cell['missing']-=1
    mat['updated']=run['ended']
    c.checks(W,mat)
    replace(c.MATRIX,mat)
    summary=c.summarize(W)
    assert summary['matrix_sha256']==sha(c.MATRIX)
    replace(W/'formal-coverage-audit.json',summary)
    record=dict(run,phase='verified',passed=False,review=sha(proof),receipt=sha(receipt),result=sha(root/'result.json'),
        matrix=sha(c.MATRIX),injected=False,grasp=None,workflow=ev['workflow'],reconnect_s=None,final_xy_mm=None,
        map_error_mm=None,duplicate_violations=None,checks=ev['checks'],failure=ev['failure'],audit=sha(Path(__file__)))
    persist(mark,record)
    replace(c.STATE,record)
    assert archived(row,read(c.MATRIX))==read(c.STATE)
    print('archived',record['matrix'],flush=True)
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--register'])
    os.umask(0o077)
    with (c.OUT/'pilot-drop-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ExitStack()as scope:
            c.full_lock(scope)
            reconcile('--register' in sys.argv)
