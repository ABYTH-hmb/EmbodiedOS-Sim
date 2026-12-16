"""Exp-F empty stop, duplicate request and invalid speed. One trial per guest.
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
from native_empty_stop import audit
import stage_stop_wire_v11 as pair_stage
OLD=Q/'reviews/matched-empty-stop-v10'
FAILURE=OLD/'failure-01-reconciled.json'
FAILED_SHA='e8f6e7bf76cc5821bfd3051972e70c3316353f7f8aaad90951e3b62c0e659741'
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize

OUT=Q/'reviews/matched-empty-stop-v11'
STATE=W/'matched-empty-stop-state.json'
ORDER=W/'matched-empty-stop-order-v11.json'
MATRIX=W/'formal-matrix.json'
CASE='空载停止、重复请求及非法参数'
BASE=Q/'reviews/matched-parallel-v1/formal-v1'
PROTOCOL='matched-empty-stop-v11'


def create(p,source):
    compile(source,str(p),'exec')
    if not p.exists():
        with p.open('x')as h:
            h.write(source)
    assert p.read_text()==source
    return p


def adapt():
    prep=(W/'prepare_formal_live.py').read_text()
    prep=prep[:prep.index('if out.name.startswith("D2-qual-loadedstop-")')]+'''assert out.name.startswith(("D2-qual-emptystop-v11-","D2-formal-emptystop-v11-"))
row=json.loads((Path(__file__).resolve().parent/"ce-validation/jobs"/(out.name+".json")).read_text())
assert row["directory"]==out.name and row["protocol"]=="matched-empty-stop-v11"
assert row["formal"]==out.name.startswith("D2-formal-") and row["design"]=="F"
record.pop("model")
record.update(formal=row["formal"],scenario="S5",experiment="F",load="idle",box_in_chain=None,protocol=row["protocol"])
with (out/"formal-start.json").open("x")as h:json.dump(record,h,indent=2)
'''
    prepared=create(W/'empty_stop_v11_prepare.py',prep)
    clock=(W/'run_camera_clock.py').read_text()
    clock=one(clock,'    trial_name="qual-"+measurement+"-"+trial_name','''    assert measurement=="loadedstop" and not formal and not formal_carry
    is_formal="--empty-formal" in sys.argv[2:]
    assert 1<=n<=10 if is_formal else n==1
    trial_name=("formal-" if is_formal else "qual-")+"emptystop-v11-"+trial_name''')
    clock=one(clock,'        if formal_carry:\n            from run_matched_s4_carry', '''        assert spec["protocol"]=="matched-empty-stop-v11" and is_formal==spec["formal"]
        assert spec["group_round"]==n and spec["kind"]=="emptystop" and spec["revision"]=="stop-atomic-v1"
        assert spec==read(w/"matched-empty-stop-order-v11.json")["runs" if is_formal else "qualification"][spec["index"]-1]
        if formal_carry:
            from run_matched_s4_carry''')
    clock=one(clock,'spec["formal"]==formal_carry and not spec["test_delay_ms"]','spec["formal"]==is_formal and not spec["test_delay_ms"]')
    clock=one(clock,"    run('prepare_formal_live.py',guest)\n","    run('empty_stop_v11_prepare.py',guest)\n")
    clock=one(clock,'"scripts/bench/native_measurement.py",str(w),str(guest),measurement',
              '"scripts/bench/native_empty_stop.py",str(w),str(guest)')
    clock=one(clock,'        assert sha(Path(versioned["image"]))==spec["seed_image"]==versioned["top_sha256"]','''        assert sha(Path(versioned["image"]))==spec["parent_image"]==versioned["top_sha256"]
        from stage_stop_wire_v11 import verify as check_pair
        assert spec['side']==("joint" if combined else "independent")
        versioned=check_pair(w,spec['side'],versioned)
        assert versioned['pair_revision']==spec['stop_variant']
        assert sha(Path(versioned["image"]))==spec["seed_image"]==versioned["top_sha256"]''')
    return create(W/'empty_stop_v11_clock.py',clock),prepared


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
    assert not ORDER.exists() and sha(FAILURE)==FAILED_SHA
    assert read(STATE)==read(FAILURE)['verified']==read(OLD/'check-01.json') and not read(STATE)['passed']
    assert read(STATE)['matrix']==sha(MATRIX) and not list(qemu_pids())
    old=read(W/'matched-empty-stop-order-v10.json')
    for row in old['qualification'][1:]+old['runs']:
        assert not any(p.exists() for p in paths(row)[:3])
    prev=read(BASE/'completed.json')
    assert prev['matrix']==sha(MATRIX) and prev['rounds']==120 and prev['requests']==360
    assert read(W/'matched-parallel-state.json')==read(BASE/'after-02.json')
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    clock,prepared=adapt()
    files=[clock,prepared,Path(pair_stage.__file__),Path(pair_stage.previous.__file__),Path(pair_stage.previous.previous.__file__),Path(pair_stage.previous.previous.previous.__file__),FAILURE,Path(__file__).resolve(),W/'scheduler_receipts.py',W/'run_camera_clock.py',
           W/'prepare_formal_live.py',D/'exp_f_safety_fault.py',D/'common.py',D/'stage_stop_trace.py',D/'stage_atomic_stop.py',
           D/'native_empty_stop.py',D/'native_studio_session.py',D/'measurement_kernel.py',D/'release_native_trial.py',
           D/'audit_trajectory_clock.py',D/'studio_host_power.py',D/'match_cohort_rounds.py',D/'summarize_formal_matrix.py']
    hashes={str(p):sha(p)for p in files}
    parents=[parent(i)for i in range(2)]
    created=stamp()
    def make(i,n,idx,formal):
        stem,key,src,child=parents[i]
        tag=('formal' if formal else 'qual')
        name='D2-'+tag+'-emptystop-v11-'+stem+'-r'+str(n)
        assert select(base,src['group'])['missing']==10
        row=dict(src,parent_image=src["seed_image"],seed_image=child['top_sha256'],stop_variant=pair_stage.REV,
            supersedes=sha(FAILURE),directory=name,index=idx,formal=formal,group_round=n,qualification_only=not formal,
            registered=created,prior=src['directory'],kind='emptystop',protocol=PROTOCOL,profile='matched-cohort-v1',
            side=key,case=CASE,variant='standard',experiment='F',controls=['duplicate','invalid','stop'],
            baseline=sha(MATRIX),clock=str(clock),source_sha256=hashes,attempt=1)
        assert not any(p.exists()for p in (*paths(row),Path('/tmp')/('eos-'+name[3:])))
        return row
    qualification=[make(i,1,i+1,False) for i in (0,1)]
    jobs=[make(i,n,2*n-1+pos,True) for n in range(1,11)for pos,i in enumerate((0,1) if n%2 else(1,0))]
    assert len({t['directory']for t in jobs+qualification})==22
    persist(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(created=created,profile='matched-cohort-v1',baseline=sha(MATRIX),qualification=qualification,runs=jobs))
    persist(OUT/'registration.json',dict(created=created,qualification=2,formal=20,order=sha(ORDER)))
    print('Registered two empty-stop qualifications and twenty gated formal trials',flush=True)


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
        cmd+=['--empty-formal']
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
    evidence=audit(root,row)
    assert result['passed']==(run['returncode']==0) and all(result[k]==v for k,v in evidence.items())
    assert release['retired_scene']==evidence['scene']
    seed=read(root/'seed-storage.json')
    assert seed['pair_revision']==row['stop_variant'] and seed['top_sha256']==row['seed_image']
    assert seed['pair_parent']==row['parent_image'] and seed['pair_builder']==sha(Path(pair_stage.__file__))
    traces={v['Part']:v for v in read(root/'empty-stop/stop-trace-window.json')}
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
    receipts=[k for k in read(root/'empty-stop/stop-trace-window.json')if k['Part']=='motionWorker']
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
    hashes={str(p.relative_to(root)):sha(p) for p in (root/'empty-stop').iterdir() if p.is_file()}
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
        assert all(t.get('execution')!=terminal['execution']and t.get('duplicate_execution')!=terminal['duplicate_execution']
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
                stop_mm=terminal['request_to_settle_mm'],hold_mm=terminal['peak_after_hold_mm'],ack_ms=terminal['ack_ms'])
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
    with (W/'empty-stop-section.lock').open('a')as lease:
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
