"""F1 review of a measured pre-injection lift failure. Never starts a trial."""
from pathlib import Path
import json,sys,os,fcntl
from contextlib import ExitStack
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
import run_matched_loaded_stop_v11 as c
from run_formal_motion import sha,read,persist,stamp,replace
from audit_trajectory_clock import inspect
from audit_lift_stream import audit as stream
from audit_jaw_transport import audit as jaw_check
from audit_load_preflight import audit as load_check
PROTOCOL_SHA='b416ed354f4adb6bf5177ae4058c04771a6fe71357743a7e44c681e3bb1a682b'
FAIL='formal_lift_failure_before_injection'
def lines(p):
    return [json.loads(i)for i in p.read_text().splitlines() if i.strip()]

def audit(row):
    root,job,receipt,mark=c.paths(row)
    run=read(receipt)
    r=read(root/'measurement.json')
    assert row['formal'] and read(job)==row and run['directory']==row['directory']==root.name
    assert all(sha(Path(p))==h for p,h in row['source_sha256'].items())
    assert all(r.get(k)==v for k,v in row.items())
    assert run['returncode']==1 and run['phase']=='needs_review' and run['formal'] and not r['passed']
    assert 'error' not in r and not r['injected'] and 'motion' not in r and 'execution_id' not in r
    assert r['journal_verified'] and not r['atomic_verified'] and not r['session_verified']
    assert [k for k,v in r['checks'].items() if not v]==['LiftHeldObject']
    start=read(root/'formal-start.json')
    scene=start['scene']
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released'] and release['retired_scene']==scene
    assert start['formal'] and start['experiment']=='F1' and start['kernel']==row['kernel'] and start['resources']==row['resources']
    assert start['load']=='idle' and start['gate']=='kernel' and start['delay_ms']==0
    seed=read(root/'seed-storage.json')
    assert seed['pair_revision']==row['stop_variant'] and seed['top_sha256']==row['seed_image']
    assert seed['pair_parent']==row['parent_image'] and seed['pair_builder']==sha(Path(c.pair_stage.__file__))
    power=read(root/'host-power.json')
    assert power['verified'] and power['uninterrupted']
    box=root/'loaded-stop'
    assert not any((box/k).exists()for k in ('step-3-intent.json','step-3-ack.json','carry.jsonl','stop-intent.json','stop-response.json','physical-stop.json'))
    ids=r['executions']
    assert len(ids)==len(set(ids))==2
    assert r['preparation']==read(box/'preparation.json')==[dict(execution=ids[0],status='completed'),dict(execution=ids[1],status='stopped')]
    before=read(box/'before.json')
    gen=before['generation']
    assert gen==r['generation'] and gen>start['generation']
    steps=before['steps']
    assert [v['id'] for v in steps]==['source-navigation','grasp','carry-navigation'] and steps[2]['input']['maximum_speed_mps']==0.05
    for i in (1,2):
        a=read(box/f'step-{i}-ack.json')
        intent=read(box/f'step-{i}-intent.json')
        assert a['execution']==ids[i-1] and a['status'] in (200,201,202) and intent['generation']==gen
        assert intent['request']==root.name+'-'+steps[i-1]['id']
    sessions=read(root/'studio-session.json')['requests']
    assert [(s['method'],s['execution'])for s in sessions]==[('start',ids[0]),('start',ids[1]),('stop',ids[1])]
    assert all(s['status']in (200,201,202)for s in sessions)
    acts=[v for v in lines(box/'ability-invocations.jsonl')if v['event']=='action.terminal']
    bad,held=acts[-2:]
    assert bad['execution']==held['execution']==ids[1]
    assert bad['ability_task']=='LiftHeldObject' and bad['status']=='failed' and bad['error_code']=='LOAD_UNSTABLE_DURING_LIFT'
    assert held['ability_task']=='HoldObject' and held['status']=='succeeded'
    lift=jaw_check(box,'LiftHeldObject')
    assert lift==read(box/'LiftHeldObject.json') and not lift['verified']
    command,=lift['results']
    assert command['verified'] and command['physical_count']==command['commit_count']==1 and command['execution']==ids[1]
    assert command['invocation']==bad['invocation_id']
    for task in ('CloseUntilContact','SetOpening'):
        assert jaw_check(box,task)['verified']
    loads=load_check(box)['observations']
    assert loads==read(box/'load-evidence.json')['observations']
    pre=loads[-1]
    assert pre['task']=='LiftHeldObject' and pre['status']=='failed' and pre['confirmed_ms']>=120 and pre['before_deadline']
    evidence=stream(box)
    assert evidence['transport_verified'] and evidence['lifts'][-1]['invocation']==command['invocation']
    trace=lines(box/'approach-grasp.jsonl')
    clock=inspect(box/'approach-grasp.jsonl')
    assert clock['rate_in_range'] and not clock['requires_review'] and not clock['clock_anomalies']
    assert all(x['generation']==gen and x['instance_id']==scene for x in trace)
    assert trace[-1]['in_hold'] and any(x['left_contact']and x['right_contact']for x in trace)
    maximum=max(1000*(x['tote_pos'][2]-before['initial_z']) for x in trace if x['tote_observed'])
    assert maximum<80
    cmd=command['command']
    src,=[s for s in lines(root/'host-command-receipts.jsonl')if s['command']==cmd]
    stop,=[s for s in lines(root/'host-stop-timing.jsonl')if s['Part']=='stop_command']
    assert stop['ID']==cmd and src['scene']==scene and src['generation']==gen
    assert src['received_ns']<=stop['At']['effect']<=trace[-1]['t_ns']
    tr={s['Part']:s for s in read(root/'guest-stop-timing.json')}
    assert tr['server']['ID']==tr['pilot']['ID']==ids[1]
    assert tr['execution']['ID']+':command'==tr['mujoco']['ID']==cmd and 'ordinary' in tr['pilot']['At']
    assert all(s['synchronous']==2 and s['journal']=='wal' and s['locking']=='exclusive' for s in read(root/'guest-stop-db.json'))
    after=read(box/'after.json')
    delta=r['counts']
    assert all(after[k]-before['counters'][k]==v for k,v in delta.items())
    assert delta['accel_worker_grants']==delta['accel_worker_finishes']>0 and delta['buffer_imported_objects']>0 and delta['vision_frame_accepts']>0
    assert any(z['mode']=='kernel' and z['buffer_released']and z['allowed']for z in read(box/'gate-window.json'))
    assert any(z['task']=='PlanRoute' and z['terminal']==3 and z['reaped']for z in read(box/'accel-window.json'))
    sched=read(box/'scheduler-window.json')
    joint=row['group']=='Opt1+Opt2'
    assert joint==('ability-scheduler' in start['mechanisms'])==('periodic-control-accounting' in start['mechanisms'])
    if joint:
        assert delta['jobs_completed']>0 and any(e['task']=='FollowRoute' and e['registered'] and e['unregistered']for e in sched)
    else:
        assert not sched and delta['jobs_completed']==0
    return dict(classification=FAIL,scene=scene,preparation_execution=ids[1],failure=bad['error_code'],executions=ids,
        samples=len(trace),maximum_lift_mm=maximum,final_hold=trace[-1]['in_hold'],preflight_ms=pre['confirmed_ms'],
        preflight_rejections=pre['rejection_reasons'],lift_command=cmd,physical_count=command['physical_count'],
        command_to_protective_stop_ms=(stop['At']['effect']-src['received_ns'])/1e6,
        counter_delta=delta,read_count=evidence['lifts'][-1]['readings'],injected=False,
        stop_distance_measured=False,stop_execution=None,hold_mm=None,peak_after_hold_mm=None,
        request_to_settle_mm=None,request_to_effect_ms=None,ack_ms=None,checks=r['checks'])

def main(n,commit):
    assert __debug__ and sha(c.ORDER)==read(c.OUT/'registration.json')['order']==PROTOCOL_SHA
    assert 1<=n<=20
    row=read(c.ORDER)['runs'][n-1]
    assert row['index']==n
    root,job,receipt,mark=c.paths(row)
    with ExitStack()as guard:
        lease=guard.enter_context((W/'loaded-stop-section.lock').open('a'))
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        c.full_lock(guard)
        run=read(receipt)
        assert read(c.STATE)==run and not mark.exists() and not (root/'result.json').exists()
        before=sha(c.MATRIX)
        assert before==read(W/'formal-coverage-audit.json')['matrix_sha256']
        assert before==(read(c.OUT/('after-%02d.json'%(n-1)))['matrix']if n>1 else read(c.ORDER)['baseline'])
        mat=read(c.MATRIX)
        c.checks(W,mat)
        target=c.select(mat,row['group'])
        assert target['attempted']==row['group_round']-1 and target['missing']>0
        ev=audit(row)
        print(json.dumps(ev,ensure_ascii=False))
        if not commit:return
        assert sha(root/'measurement.json')==commit
        assert all(not set(t['executions']).intersection(ev['executions']) for x in mat['formal_cells'] if x['case']==c.CASE for t in x['trials'])
        note=c.OUT/('reconciled-formal-%02d.json'%n)
        proof=c.OUT/(root.name+'-reviewed.json')
        assert not proof.exists() and not note.exists()
        release=sha(root/'exp_a/scene-release.json')
        hashes={str(p.relative_to(root)):sha(p) for p in (root/'loaded-stop').iterdir() if p.is_file()}
        for name in ('guest-stop-timing.json','guest-stop-db.json','studio-session.json','formal-start.json'):
            hashes[name]=sha(root/name)
        persist(proof,dict(paired=False,classification=FAIL,evidence=ev,files=hashes,release=release,terminal=sha(receipt),
                 measurement=sha(root/'measurement.json'),stop_clock=sha(root/'host-stop-timing.jsonl'),
                 commands=sha(root/'host-command-receipts.jsonl'),power=sha(root/'host-power.json'),auditor=sha(Path(__file__))))
        terminal=dict(read(root/'measurement.json'),**ev)
        terminal.update(paired=False,execution=None,started=run['started'],ended=run['ended'],review=sha(proof))
        assert not terminal['passed'] and not terminal['injected']
        target['trials'].append(terminal)
        target['attempted']+=1
        target['failed']+=1
        target['missing']-=1
        mat['updated']=run['ended']
        c.checks(W,mat)
        persist(root/'result.json',terminal)
        assert sha(c.MATRIX)==before
        replace(c.MATRIX,mat)
        summary=c.summarize(W)
        assert summary['matrix_sha256']==sha(c.MATRIX)
        replace(W/'formal-coverage-audit.json',summary)
        entry=dict(run,paired=False,injected=False,phase='verified',classification=FAIL,passed=False,
            review=sha(proof),receipt=sha(receipt),result=sha(root/'result.json'),matrix=sha(c.MATRIX),
            execution=None,preparation_execution=ev['preparation_execution'],checks=ev['checks'],
            stop_mm=None,hold_mm=None,peak_after_hold_mm=None,effect_ms=None,ack_ms=None)
        persist(mark,entry)
        replace(c.STATE,entry)
        persist(note,dict(order=PROTOCOL_SHA,verified=entry,review=sha(proof),classification=FAIL,release=release,
             preserve_failure=True,reissue=False,continue_from=n+1,evidence=ev,previous_matrix=before))
        print('record',sha(note))
if __name__=='__main__':
    os.umask(0o077)
    main(int(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else None)
