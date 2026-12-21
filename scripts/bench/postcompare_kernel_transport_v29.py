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


def paths(row):
    name=row['directory']
    marker=OUT/(('after-'if row['formal']else'check-')+'%02d.json'%row['index'])
    return B/name,Q/'jobs'/(name+'.json'),Q/'runs'/(name+'.json'),marker


def execute(row):
    assert not row['formal'] and row['qualification_only'] and row['group']=='Opt1+Opt2'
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
    assert seed['verified'] and not seed['navigation'] and seed['kernel']==row['baseline_kernel']!=row['kernel'] and seed['top_sha256']==row['parent_image']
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
    assert not row['formal'] and row['qualification_only']
    assert read(root/'exp_a/boot-evidence.json')['kernel_sha256']==row['kernel']==read(root/'formal-start.json')['kernel']
    assert read(root/'kernel-transition.json')['image_unchanged']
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
    record=dict(run,paired=paired,binding=bindings,phase='verified',passed=terminal['passed'],review=sha(proof),receipt=sha(receipt),
                result=sha(root/'result.json'),matrix=sha(MATRIX),execution=terminal['execution'],checks=evidence['checks'],
                stop_mm=terminal['request_to_settle_mm'],hold_mm=terminal['peak_after_hold_mm'],ack_ms=terminal['ack_ms'])
    persist(marker,record)
    replace(STATE,record)
    print('archived',root.name,record['passed'],record['stop_mm'],record['hold_mm'],record['ack_ms'],flush=True)
    return record


