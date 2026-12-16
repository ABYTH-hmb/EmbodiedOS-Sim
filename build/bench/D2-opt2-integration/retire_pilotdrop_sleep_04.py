"""Quarantine only the documented host sleep during F2 slot 4, without reissuing a workflow."""
import sys,os,datetime,fcntl
from contextlib import ExitStack
from pathlib import Path
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
import run_matched_pilot_drop_v1 as c
from run_formal_motion import read,persist,stamp,replace,sha
from verify_matched_pilot_boot import INITIAL, FIRST
from audit_trajectory_clock import inspect
from checkpoint_map import verify_checkpoint_trace
from audit_load_preflight import audit as preflight
from audit_lift_stream import audit as lift
from pilot_drop_v1_jaw import audit as jaw
OUT=c.OUT/'sleep-04'
NEW=OUT/'replacement.json'
OLD='3b825e8c020b18b5cd75ca97d4e6808e1a155f1b6b65e6b9ee230659e74875dd'
def audit():
    assert __debug__ and sha(c.ORDER)==INITIAL==read(c.OUT/'registration.json')['order']
    row=read(c.ORDER)['runs'][3]
    assert row['index']==4 and row['formal'] and row['group']=='Opt2' and row['group_round']==2
    root,job,rc,mark=c.paths(row)
    assert read(job)==row and all(sha(Path(p))==v for p,v in row['source_sha256'].items())
    run=read(rc)
    assert run['returncode']==1 and run['phase']=='needs_review' and run['directory']==row['directory']
    assert sha(root/'measurement.json')==OLD
    m=read(root/'measurement.json')
    assert not m['passed'] and m['injected'] and [k for k,v in m['checks'].items() if not v]==['clock']
    assert all(m[k]==v for k,v in row.items())
    power=read(root/'host-power.json')
    assert power['verified'] and not power['uninterrupted'] and [e['id']for e in power['events']]==[42,1]
    starts=[]
    for event in power['events']:
        utc=datetime.datetime.fromisoformat(event['utc'][:26]+'+00:00').timestamp()
        assert power['begin_unix_ns']<=utc*1e9<=power['end_unix_ns']
        starts.append(utc)
    box=root/'box-01'
    rr=box/'transport/round-01'
    path=rr/'s3-trajectory.jsonl'
    clock=inspect(path)
    assert clock==read(box/'clock-audit.json') and clock['requires_review']
    jump,=clock['clock_anomalies']
    assert jump['difference_s']>1100
    assert all(abs(datetime.datetime.fromisoformat(jump[k]).timestamp()-t)<2 for k,t in zip(('before','after'),starts))
    start=read(root/'formal-start.json')
    release=read(root/'exp_a/scene-release.json')
    assert release['scene_released'] and release['guest_released'] and release['retired_scene']==start['scene']
    assert start['resources']==row['resources'] and start['kernel']==row['kernel'] and start['model']=='deepseek-flash'
    scene=start['scene']
    br=read(box/'design-box.json')
    assert br['submitted'] and br['passed'] and br['physical_success'] and br['live_plan_verified'] and all(br['checks'].values())
    assert br['terminal']=='completed' and br['steps']==['completed']*4 and br['workflow']==m['workflow']
    assert c.approval_audit(box,br) and c.complete_executions([br],1) and c.same_guest(read(box/'identity-before.json'),read(box/'identity-after.json'))
    assert m['executions']==br['execution_ids']
    raw=c.box_result(box)
    assert all(raw[k]==br[k] for k in ('terminal','execution_ids','physical_success','terminal_distance_to_slot_mm','held_s','settled_s','max_lift_m'))
    assert c.motion_audit(root,box,br)==read(box/'motion-check.json') and read(box/'motion-check.json')['verified']
    assert all(jaw(box,k)['verified']for k in ('CloseUntilContact','Release','LiftHeldObject','SetOpening'))
    assert lift(box)['transport_verified']
    loads=preflight(box)
    assert loads['preflights'] and all(p['safe_admission']and p['state_window']and p['confirmed_window']for p in loads['preflights'])
    assert all(o['confirmed_window'] and o['state_span_ms']>=500 for o in loads['observations'] if o['task']=='VerifyGrasp')
    tr=read(root/'pilot-reconnect.json')
    eid=m['executions'][1]
    assert tr['workflow_id']==m['workflow'] and tr['execution_id']==eid and tr['before_status']=='running'
    assert tr['disconnected'] and tr['reconnected'] and tr['previous_connection']+1==tr['next_connection']==tr['final_connection']
    assert tr['same_execution_completed'] and tr['terminal_verified'] and tr['final_status']=='completed'
    assert tr['execution_rows']==[eid] and tr['duplicate_violations']==0 and read(root/'execution-rows-after.json')==dict(ids=[eid],violations=0)
    for f in ('disconnect-intent','disconnected','reconnected','grasp-observation'):
        x=read(root/(f+'.json'))
        assert x['execution_id']==eid and x['request_digest']==tr['request_digest'] and x['workflow_id']==m['workflow']
    verify_checkpoint_trace(tr,path)
    assert tr['map_revision_advanced'] and tr['grasp_checkpoint_correlated'] and tr['lifted_dual_contact_at_checkpoint'] and tr['map_tote_within_5mm']
    events=read(box/'offline-events-window.json')
    invocations=c.lines(box/'ability-invocations.jsonl')
    keys=[(a['execution'],a['invocation_id'],a['action_id'],a['event'])for a in invocations]
    assert all(e['written'] and e['execution']==eid and keys.count((eid,e['invocation'],e['action'],e['event']))==1 for e in events)
    trace=c.lines(path)
    assert all(t['instance_id']==scene and t['generation']==tr['physics_generation']for t in trace)
    assert not trace[-1]['left_contact'] and not trace[-1]['right_contact']
    before=read(box/'before.json')['counters']
    post=read(box/'after.json')
    delta={k:post[k]-before[k]for k in ('jobs_completed','accel_worker_grants','accel_worker_finishes','buffer_imported_objects','vision_frame_accepts','vision_frame_rejects')}
    assert delta['jobs_completed']==0 and delta['buffer_imported_objects']>0 and delta['vision_frame_accepts']>0
    assert delta['accel_worker_grants']==delta['accel_worker_finishes']>=4
    files=[p for p in box.iterdir() if p.is_file()]+[rr/'result.json',rr/'s3-approved.json',path,root/'exp_a/scene-release.json']
    files.extend(root/n for n in ('formal-start.json','host-power.json','host-command-receipts.jsonl','pilot-reconnect.json','measurement.json','disconnect-intent.json','disconnected.json','reconnected.json','execution-rows-after.json','offline-event-check.json','grasp-observation.json'))
    return dict(trial=dict(directory=root.name,formal=True,passed=False,group=row['group'],group_round=2,executions=m['executions'],workflow=m['workflow']),
        registration=row,submitted=True,failed=True,formal_metrics=False,diagnostic_only=True,no_resend=True,verified=run,
        reason='host_sleep_during_workflow',clock=clock,observed_power_events=power['events'],receipt=root.name+'/measurement.json',
        replacement=root.name+'-a2',grasp=eid,duplicate_violations=0,reconnect_s=tr['reconnect_s'],counters=delta,recorded_events=len(events),
        max_lift_m=br['max_lift_m'],final_xy_mm=br['terminal_distance_to_slot_mm'],released=True,files={str(p.relative_to(root)):sha(p)for p in files})

def register(d):
    assert not OUT.exists() and read(c.STATE)==d['verified'] and not list(c.qemu_pids())
    assert sha(c.MATRIX)==read(c.OUT/'after-03.json')['matrix']==read(W/'formal-coverage-audit.json')['matrix_sha256']
    mat=read(c.MATRIX)
    c.checks(W,mat)
    assert not mat['diagnostic_in_formal_denominator'] and c.select(mat,'Opt2')['attempted']==1
    import verify_matched_pilot_boot as v
    series=v.schedule()
    for row in series['runs'][:3]:c.archived(row,mat)
    for row in series['runs'][4:]:assert not any(p.exists() for p in c.paths(row))
    origin=d['registration']
    assert not c.paths(origin)[3].exists() and not (c.paths(origin)[0]/'result.json').exists()
    new=d['replacement']
    assert not any(p.exists()for p in c.paths(dict(origin,directory=new))) and not (Path('/tmp')/('eos-'+new[3:])).exists()
    py=W/'pilot_drop_v1_clock_04_a2.py'
    old=Path(origin['clock']).read_text()
    a="if attempt>1:trial_name+=f'-a{attempt}'"
    b='assert measurement=="pilotdrop" and not formal and not formal_carry and attempt==1'
    z='assert spec==read(w/"matched-pilot-drop-order-v1.json")["runs"][spec["index"]-1]'
    assert old.count(a)==old.count(b)==old.count(z)==1 and not py.exists()
    src=old.replace(a,'assert attempt==1\nattempt=2\n'+a).replace(b,b[:-1]+'2 and n==2 and not combined').replace(z,'assert spec==read(w/"ce-validation/reviews/matched-pilot-drop-v1/sleep-04/replacement.json") and spec["index"]==4 and spec["attempt"]==2')
    compile(src,str(py),'exec')
    OUT.mkdir()
    with py.open('x')as h:h.write(src)
    d['observed']=stamp()
    persist(OUT/'before.json',mat)
    persist(OUT/'retirement.json',d)
    hashes=dict(origin['source_sha256'])
    hashes.update({str(p):sha(p)for p in (py,OUT/'retirement.json',Path(__file__).resolve())})
    row=dict(origin,directory=new,clock=str(py),registered=d['observed'],attempt=2,source_sha256=hashes,retirement=sha(OUT/'retirement.json'))
    persist(NEW,row)
    mat['diagnostic_trials'].append(d)
    mat['updated']=d['observed']
    c.checks(W,mat)
    replace(c.MATRIX,mat)
    summary=c.summarize(W)
    assert summary['matrix_sha256']==sha(c.MATRIX)
    replace(W/'formal-coverage-audit.json',summary)
    persist(OUT/'registration.json',dict(order=INITIAL,first=FIRST,diagnostic=sha(OUT/'retirement.json'),manifest=sha(NEW),matrix=sha(c.MATRIX)))
    print('registered',sha(OUT/'registration.json'),sha(NEW))

if __name__=='__main__':
    os.umask(0o077)
    with ExitStack()as scope:
        lease=scope.enter_context((c.OUT/'pilot-drop-section.lock').open('a'))
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        c.full_lock(scope)
        d=audit()
        print('diagnostic',d['trial']['workflow'],d['grasp'],d['reconnect_s'],d['max_lift_m'],d['final_xy_mm'],d['clock']['clock_anomalies'],d['counters'])
        if sys.argv[1:]==['--register']:register(d)
