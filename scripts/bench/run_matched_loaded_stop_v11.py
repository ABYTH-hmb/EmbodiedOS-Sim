"""Exp-F1 loaded emergency stop during measured carry. One trial per guest.
Qualification is separate. An incomplete submission always stops the series.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack

from run_formal_motion import (WORK as W, BENCH as B, Q, full_lock, qemu_pids,
                               replace, read, persist, stamp, sha)
from run_formal_vision_fresh import one, D
import stage_stop_wire_v11 as pair_stage
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize
OUT=Q/'reviews/matched-loaded-stop-v11'
STATE=W/'matched-loaded-stop-state.json'
ORDER=W/'matched-loaded-stop-order-v11.json'
MATRIX=W/'formal-matrix.json'
CASE='F1 携物途中急停'
BASE=Q/'reviews/matched-empty-stop-v11'
PROTOCOL='matched-loaded-stop-v11'


def adapt():
    return W/'loaded_stop_v11_clock.py', W/'loaded_stop_v11_prepare.py'


def select(matrix,group):
    c,=[c for c in matrix['formal_cells'] if c['experiment']=='F' and c['case']==CASE and c['group']==group]
    assert c['target']==10 and c['load']=='idle' and c['scenario']=='S5'
    return c


def paths(row):
    name=row['directory']
    marker=OUT/(('after-'if row['formal']else'check-')+'%02d.json'%row['index'])
    return B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),marker


def parent(i):
    stem=('opt2-feedback','opt12-cycles')[i]
    key=('independent','joint')[i]
    name='D2-qual-loadedstop-'+stem+'-r6'
    source=read(Q/'jobs'/(name+'.json'))
    seal=read(Q/'stop-atomic-v1'/key/'seal.json')
    assert source['revision']=='stop-atomic-v1' and not source['formal'] and source['studio_session']
    assert source['kernel']==seal['kernel'] and source['seed_image']==seal['top_sha256'] and seal['verified']
    assert (source['vcpu'],source['mib'],source['solver_seconds'])==(1,4096,3)
    assert source['motion_threshold_mm']==source['slide_limit_mm']==5 and source['sample_hz']==30
    assert source['runtime_patch_sha']==seal['runtime_patch_sha']
    assert read(Q/'runs'/(name+'.json'))['passed'] and read(B/name/'measurement.json')['passed']
    assert read(B/name/'exp_a/scene-release.json')['guest_released']
    child=pair_stage.verify(W,key,seal)
    return stem,key,source,child


def register():
    assert not ORDER.exists() and not STATE.exists() and not list(qemu_pids())
    prev=read(BASE/'completed.json')
    assert prev['matrix']==sha(MATRIX) and prev['rounds']==20
    assert prev['order']==sha(W/'matched-empty-stop-order-v11.json')
    assert read(W/'matched-empty-stop-state.json')==read(BASE/'after-20.json')
    assert read(W/'formal-coverage-audit.json')['matrix_sha256']==sha(MATRIX)
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    clock,prepared=adapt()
    files=[clock,prepared,Path(pair_stage.__file__),Path(pair_stage.previous.__file__),Path(pair_stage.previous.previous.__file__),Path(pair_stage.previous.previous.previous.__file__),W/'loaded_stop_v11_native.py',W/'loaded_stop_v11_entry.py',
           D/'native_measurement.py',D/'native_loaded_stop.py',D/'audit_load_preflight.py',D/'audit_lift_stream.py',
           D/'audit_jaw_transport.py',BASE/'completed.json',Path(__file__).resolve(),W/'scheduler_receipts.py',W/'run_camera_clock.py',
           W/'prepare_formal_live.py',D/'exp_f_safety_fault.py',D/'common.py',D/'stage_stop_trace.py',D/'stage_atomic_stop.py',
           D/'native_empty_stop.py',D/'native_studio_session.py',D/'measurement_kernel.py',D/'release_native_trial.py',
           D/'audit_trajectory_clock.py',D/'studio_host_power.py',D/'match_cohort_rounds.py',D/'summarize_formal_matrix.py']
    hashes={str(p):sha(p)for p in files}
    parents=[parent(i)for i in range(2)]
    created=stamp()
    def make(i,n,idx,formal):
        stem,key,src,child=parents[i]
        tag=('formal' if formal else 'qual')
        name='D2-'+tag+'-loadedstop-v11-'+stem+'-r'+str(n)
        assert select(base,src['group'])['missing']==10
        row=dict(src,parent_image=src["seed_image"],seed_image=child['top_sha256'],stop_variant=pair_stage.REV,
            native_sha256=sha(W/'loaded_stop_v11_native.py'),directory=name,index=idx,formal=formal,group_round=n,qualification_only=not formal,
            registered=created,prior=src['directory'],kind='loadedstop',protocol=PROTOCOL,profile='matched-cohort-v1',
            side=key,case=CASE,variant='standard',experiment='F',controls=['interrupt_loaded_navigation'],
            baseline=sha(MATRIX),clock=str(clock),source_sha256=hashes,attempt=1)
        assert not any(p.exists()for p in (*paths(row),Path('/tmp')/('eos-'+name[3:])))
        return row
    qualification=[make(i,1,i+1,False) for i in (0,1)]
    jobs=[make(i,n,2*n-1+pos,True) for n in range(1,11)for pos,i in enumerate((0,1) if n%2 else(1,0))]
    assert len({t['directory']for t in jobs+qualification})==22
    persist(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(created=created,profile='matched-cohort-v1',baseline=sha(MATRIX),qualification=qualification,runs=jobs))
    persist(OUT/'registration.json',dict(created=created,qualification=2,formal=20,order=sha(ORDER)))
    print('Registered two loaded-stop qualifications and twenty gated formal trials',flush=True)


def execute(row):
    trial,job,receipt,mark=paths(row)
    nm=trial.name
    log=receipt.with_suffix('.log')
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(p.exists() for p in (*paths(row),log,guest))
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    side=row['side']
    pair=read(B/read(W/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and not seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['parent_image']
    assert pair_stage.verify(W,side,seed)['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'])==(3,1,4096)
    persist(job,row)
    cmd=[sys.executable,'-Bu',row['clock'],str(row['group_round']),'--measure=loadedstop',
         '--gate','--feedback','--reuse='+str(donor)]
    if row['formal']:
        cmd+=['--loaded-formal']
    if side=='joint':
        cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=row['formal'],
             group=row['group'],load=row['load'],design='F',started=stamp(),pid=os.getpid())
    replace(STATE,run)
    with log.open('x') as out:
        proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=proc.pid)
        replace(STATE,run)
        rc=proc.wait()
    run.update(phase='needs_audit' if rc==0 else 'needs_review',ended=stamp(),returncode=rc)
    persist(receipt,run)
    replace(STATE,run)


def inspect_physical(root,result):
    from native_loaded_stop import stop_metrics, carrying, xy_mm
    from audit_trajectory_clock import inspect
    import json
    def lines(p):
        with p.open() as h:
            return [json.loads(l) for l in h if l.strip()]
    box=root/'loaded-stop'
    start=read(root/'formal-start.json')
    before=read(box/'before.json')
    steps=before['steps']
    assert [v['id'] for v in steps]==['source-navigation','grasp','carry-navigation']
    assert steps[2]['input']['maximum_speed_mps']==0.05 and steps[2]['input']['carried_object_ref']=='tote-large-smoke'
    ids=result['executions']
    assert len(ids)==len(set(ids))==3 and ids[2]==result['execution_id']
    assert [read(box/f'step-{i}-ack.json')['execution'] for i in range(1,4)]==ids
    for i in range(3):
        assert read(box/f'step-{i+1}-intent.json')['request']==root.name+'-'+steps[i]['id']
    gen=before['generation']
    assert gen==result['generation'] and gen>start['generation']
    assert read(box/'preparation.json')==[dict(execution=e,status='completed') for e in ids[:2]]
    intent=read(box/'stop-intent.json')
    reply=read(box/'stop-response.json')
    assert intent['execution']==reply['execution']==ids[2] and intent['generation']==gen
    samples=lines(box/'carry.jsonl')
    assert all(t['generation']==gen and t['instance_id']==start['scene'] for t in samples)
    trigger,=[t for t in samples if t['t_ns']==intent['trigger_ns']]
    assert not trigger['in_hold'] and carrying(trigger,before['initial_z']) and intent['moving']
    assert xy_mm(samples[0],trigger)==intent['distance_mm']>5
    issued=reply['request_ns']
    assert trigger['t_ns']<=issued<=reply['reply_ns']
    metric=stop_metrics(samples,issued,before['initial_z'])
    assert metric==result['motion'] and metric['observed']
    assert all(metric[k]for k in ('loaded_before','loaded_on_hold','loaded_final','moving_before','continuous_hold'))
    assert metric['settle_samples']>1 and result['stop_verified'] and result['injected'] and result['hold_confirmed']
    assert result['final_status'] in ('stopped','interrupted')
    assert result['strict_request_pass']==(metric['request_to_settle_mm']<5)
    assert result['hold_drift_pass']==(metric['hold_to_settle_mm']<5)
    assert all(result[k]for k in ('session_verified','journal_verified','atomic_verified'))
    assert all(result['checks'].values()) and read(root/'studio-session.json')['verified']
    assert result['passed']==bool(result['strict_request_pass'] and result['hold_drift_pass'])
    for name in ('carry','approach-grasp'):
        sample_clock=inspect(box/(name+'.jsonl'))
        assert sample_clock['rate_in_range'] and not sample_clock['requires_review']
    host,=[r for r in lines(root/'host-stop-timing.jsonl') if r['Part']=='stop_command']
    assert host['generation']==gen and host['scene']==start['scene']
    entry,=[v for v in lines(root/'host-command-receipts.jsonl')if v['command']==host['ID']]
    assert entry['generation']==gen and entry['scene']==start['scene']
    assert issued<=host['At']['entry']<=host['At']['effect']<=host['At']['return']
    delta=result['counts']
    after=read(box/'after.json')
    assert all(after[k]-before['counters'][k]==v for k,v in delta.items())
    assert delta['accel_worker_grants']==delta['accel_worker_finishes']>0
    assert delta['vision_frame_accepts']>0 and delta['buffer_imported_objects']>0
    joint=result['group']=='Opt1+Opt2'
    assert joint==('ability-scheduler'in start['mechanisms'])==('periodic-control-accounting'in start['mechanisms'])
    sched=read(box/'scheduler-window.json')
    routes=[r for r in sched if r['task']=='FollowRoute' and r['scope']=='reservation']
    if joint:
        assert delta['jobs_completed']>0 and len(routes)>=2 and all(t['registered']and t['unregistered']for t in routes)
    else:
        assert not sched and delta['jobs_completed']==0
    assert any(z['mode']=='kernel' and z['allowed'] and z['buffer_released']for z in read(box/'gate-window.json'))
    assert any(z['task']=='PlanRoute' and z['terminal']==3 and z['reaped']for z in read(box/'accel-window.json'))
    observations=read(box/'load-evidence.json')['observations']
    stability={}
    for task,ms in [('LiftHeldObject',120),('VerifyGrasp',500)]:
        windows=[v['confirmed_ms']for v in observations if v['task']==task and v['before_deadline'] and v['stable_at_end']]
        assert windows and min(windows)>=ms
        stability[task]=windows
    return dict(scene=start['scene'],execution=ids[2],commands={'stop':[host['ID']]},hold_mm=metric['hold_to_settle_mm'],
        peak_after_hold_mm=metric['peak_after_hold_mm'],request_to_settle_mm=metric['request_to_settle_mm'],
        ack_ms=result['stop_ack_ms'],request_to_effect_ms=(host['At']['effect']-issued)/1e6,
        sample_count=len(samples),stability_ms=stability,route_reservations=len(routes),trigger_distance_mm=intent['distance_mm'],
        final_lift_mm=1000*(samples[-1]['tote_pos'][2]-before['initial_z']),counts=delta,
        checks=dict(result['checks'],hold_limit=result['hold_drift_pass'],request_limit=result['strict_request_pass']))

def review(row):
    root,job,receipt,marker=paths(row)
    run=read(receipt)
    assert not list(qemu_pids()) and run['directory']==root.name and run['formal']==row['formal']
    assert read(job)==row and all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    release=read(root/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    result=read(root/'measurement.json')
    assert result['directory']==root.name and result['formal']==row['formal']
    assert 'error' not in result, 'Audit original receipts only. Incomplete or ambiguous trial.'

    assert all(result.get(k)==v for k,v in row.items() if k!='sample_hz')
    assert result['passed']==(run['returncode']==0)
    power=read(root/'host-power.json')
    assert power['verified'] and power['uninterrupted']
    evidence=inspect_physical(root,result)
    assert release['retired_scene']==evidence['scene']
    result.update(evidence)
    result['checks']['continuous']=True
    result['checks']['moving']=result['trigger_verified']
    result['checks']['accel']=result['checks']['mechanisms']
    seed=read(root/'seed-storage.json')
    assert seed['pair_revision']==row['stop_variant'] and seed['top_sha256']==row['seed_image']
    assert seed['pair_parent']==row['parent_image'] and seed['pair_builder']==sha(Path(pair_stage.__file__))
    traces={v['Part']:v for v in read(root/'guest-stop-timing.json')}
    sv=traces['server']['At']
    keys=('httpEnter','targetLocated','projectAuthorized','entry','admissionStart','admitted','reload','reloaded','identityConfirmed','save','send','return')
    routed=all(k in sv for k in keys) and all(sv[a]<=sv[b] for a,b in zip(keys,keys[1:]))
    pilot=traces['pilot']['At']
    runner=traces['runner']['At']
    assert traces['pilot']['ID']==traces['server']['ID']==result['execution']
    registry=traces['execution']['At']
    sdk=traces['mujoco']['At']
    assert traces['execution']['ID']+':command'==traces['mujoco']['ID']==result['commands']['stop'][0]
    triggers=[k for k in ('stopReply','replyWatchdog','writerWatchdog','joined','transportError','local') if k in pilot]
    bindings=[k for k in ('committedBinding','readBinding') if k in registry]
    receipts=[k for k in read(root/'guest-stop-timing.json')if k['Part']=='motionWorker']
    dispatch=traces.get('motionWorker',{})
    wake=dispatch.get('At',{})
    matched=(len(receipts)==1 and dispatch['ID']==traces['execution']['ID'] and dispatch.get('task')
             and dispatch.get('tid',0)>0 and wake['ready']<=wake['received']<=wake['queued']<=wake['wake']
             <=registry['entry']<=registry['return']<=wake['end'])
    handoff=(all(k in sv for k in ('queued','resumed','writerDequeued','wireWritten','wireAck'))
        and sv['send']<=sv['queued']<=sv['resumed']<=sv['return']
        and sv['send']<=sv['writerDequeued']<=sv['wireWritten']<=sv['wireAck']
        and sv['writerDequeued']<=pilot['entry']<=sv['wireAck'])
    paired=(handoff and bool(matched) and routed and len(bindings)==1 and len(triggers)==1 and triggers[0] in ('stopReply','replyWatchdog') and 'requestWritten' in pilot and 'stopReply' in runner and 'commitStart' in pilot and 'pairCommit'in pilot and 'pairReused'in runner and 'pairPrepared'in pilot and 'prepared'in registry
            and 'privateWALFull' in pilot and 'privateWALFull' in registry
            and pilot['entry']<=pilot['privateWALFull']<=pilot['pairBegin']
            and registry['lock']<=registry['privateWALFull']<=registry[bindings[0]]<=registry['save']
            and all(k in pilot for k in ('pairTx','skillPinned','actionReturned'))
            and pilot['pairBegin']<=pilot['pairTx']<=pilot['skillPinned']<=pilot['actionReturned']<=pilot['pairPrepared']<=pilot['dispatch']<=runner['http']<=registry['entry']
            and pilot['actionReturned']<=pilot[triggers[0]]<=pilot['commitStart']<=pilot['pairCommit']<=runner['return']
            and runner['http']<=pilot['requestWritten']<=runner['stopReply']<=runner['return']
            and pilot['requestWritten']<=pilot[triggers[0]]
            and (triggers[0]!='stopReply' or runner['stopReply']<=pilot['stopReply'])
            and registry['save']<=registry['prepared']<=registry['sdk']<=sdk['post']<=sdk['return']
            <=registry['commit']<=registry['saved']<=registry['snapshot']<=registry['evidence'])
    timing={k: (pilot[k]-pilot['entry'])/1e6 for k in ('lock','locked','decisions','activeCheck','privateWALFull','ownerCheck','pairBegin','pairTx','skillPinned','actionReturned','pairPrepared','pairCommit','dispatch','commitStart','requestWritten','firstResponseByte','stopReply','replyWatchdog','writerWatchdog','joined','transportError','local') if k in pilot}
    timing.update({'runner_'+k:(v-pilot['entry'])/1e6 for k,v in runner.items()})
    timing.update({'ability_'+k:(v-pilot['entry'])/1e6 for k,v in registry.items()})
    timing.update({'server_'+k:(v-pilot['entry'])/1e6 for k,v in sv.items()})
    timing.update({'worker_'+k:(v-pilot['entry'])/1e6 for k,v in wake.items()})
    timing['sdk_post']=(sdk['post']-pilot['entry'])/1e6
    hashes={str(p.relative_to(root)):sha(p) for p in (root/'loaded-stop').iterdir() if p.is_file()}
    for name in ('guest-stop-timing.json','guest-stop-db.json','studio-session.json','formal-start.json'):
        hashes[name]=sha(root/name)
    assert paired, 'Missing paired stop chain. Audit original before continuing'
    assert all(s.get('locking')=='exclusive' and s['journal']=='wal' and s['synchronous']==2 for s in read(root/'guest-stop-db.json'))
    proof=OUT/(root.name+'-reviewed.json')
    persist(proof,dict(stop_variant=row['stop_variant'],paired=paired,binding=bindings,ms_from_pilot_entry=timing,evidence=evidence,files=hashes,release=sha(root/'exp_a/scene-release.json'),
        terminal=sha(receipt),measurement=sha(root/'measurement.json'),stop_clock=sha(root/'host-stop-timing.jsonl'),
        commands=sha(root/'host-command-receipts.jsonl'),power=sha(root/'host-power.json')))
    terminal=dict(result,protocol=PROTOCOL,stop_variant=row['stop_variant'],paired=paired,binding=bindings,ms_from_pilot_entry=timing,profile=row['profile'],case=CASE,load='idle',scenario='S5',variant='standard',
                  group_round=row['group_round'],index=row['index'],kernel=row['kernel'],seed_image=row['seed_image'],
                  review=sha(proof),started=run['started'],ended=run['ended'])
    persist(root/'result.json',terminal)
    if row['formal']:
        assert evidence['checks']['continuous'] and evidence['checks']['moving'] and evidence['checks']['accel']
        matrix=read(MATRIX)
        c=select(matrix,row['group'])
        assert c['attempted']==row['group_round']-1
        assert all(not set(t['executions']).intersection(terminal['executions'])
                   for z in matrix['formal_cells'] if z['case']==CASE for t in z['trials'])
        c['trials'].append(terminal)
        c['attempted']+=1
        c['missing']-=1
        c['passed'if terminal['passed']else'failed']+=1
        matrix['updated']=run['ended']
        checks(W,matrix)
        replace(MATRIX,matrix)
        summary=summarize(W)
        assert summary['matrix_sha256']==sha(MATRIX)
        replace(W/'formal-coverage-audit.json',summary)
    record=dict(run,paired=paired,binding=bindings,phase='verified',passed=terminal['passed'],review=sha(proof),receipt=sha(receipt),
                result=sha(root/'result.json'),matrix=sha(MATRIX),execution=terminal['execution'],checks=evidence['checks'],
                stop_mm=terminal['request_to_settle_mm'],hold_mm=terminal['hold_mm'],peak_after_hold_mm=terminal['peak_after_hold_mm'],effect_ms=terminal['request_to_effect_ms'],ack_ms=terminal['ack_ms'])
    persist(marker,record)
    replace(STATE,record)
    print('archived',root.name,record['passed'],record['stop_mm'],record['hold_mm'],record['ack_ms'],flush=True)
    return record


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--register',action='store_true')
    parser.add_argument('--preflight',action='store_true')
    args=parser.parse_args()
    assert __debug__
    os.umask(0o077)
    OUT.mkdir(exist_ok=True,parents=True)
    if args.preflight:
        for i in (0,1):
            parent(i)
        print([p.name for p in adapt()])
        return
    with (W/'loaded-stop-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.register:
            with ExitStack()as stack:
                full_lock(stack)
                register()
            return
        assert sha(ORDER)==read(OUT/'registration.json')['order']
        series=read(ORDER)
        assert len(series['runs'])==20 and len(series['qualification'])==2
        previous=series['baseline']
        qualified=set()
        for row in series['qualification']+series['runs']:
            root,job,receipt,mark=paths(row)
            if row['formal']:
                assert qualified=={'Opt2','Opt1+Opt2'}
            if mark.exists():
                result=read(mark)
                assert result['directory']==root.name and result['result']==sha(root/'result.json')
                assert result['review']==sha(OUT/(root.name+'-reviewed.json')) and result['receipt']==sha(receipt)
            else:
                with ExitStack()as stack:
                    full_lock(stack)
                    assert sha(MATRIX)==previous
                    if not receipt.exists():
                        assert not root.exists()and not job.exists()
                        execute(row)
                    result=review(row)
            if not result['passed']:
                raise RuntimeError('Review original failure before next trial '+root.name)
            if not result['paired']:
                raise RuntimeError('Original fallback preserved, inspect paired stop trace '+root.name)
            if not row['formal']:
                qualified.add(row['group'])
            previous=result['matrix']
        assert sha(MATRIX)==previous
        if not (OUT/'completed.json').exists():
            persist(OUT/'completed.json',dict(order=sha(ORDER),matrix=previous,rounds=20))


if __name__=='__main__':
    main()
