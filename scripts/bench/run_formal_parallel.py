"""Matched Exp-D resident benchmark. One guest per group, 30 rounds per load.

Score every deadline miss, including successful late completions. Never launch
another guest if a submission lacks its terminal or its mechanism evidence.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack

import run_matched_parallel_distinct as qual
from run_formal_motion import (WORK as W, BENCH as B, Q, full_lock, qemu_pids,
                               replace, read, persist, stamp, sha)
from run_formal_vision_fresh import one, D
from native_parallel_measure import review_direct
from match_cohort_rounds import checks
from summarize_formal_matrix import summarize

STATE=qual.STATE
MATRIX=qual.MATRIX
OUT=qual.ROOT/'formal-v1'
ORDER=W/'matched-parallel-formal-order.json'
REFERENCE='dddb93cd6a963cf414e00ff58f4d5f4f27a7e9f1036121a6d81064600b9d377e'


def exact(path, data):
    if not path.exists():
        persist(path,data)
    assert read(path)==data


def adapt():
    src=(W/'parallel_q2_clock.py').read_text()
    src=one(src,'label=="parallel-Q" and n==2','label=="parallel-D" and n==1')
    src=one(src,'    fresh_formal=False','    fresh_formal=True')
    src=one(src,'trial_name="qual-parallel-v2-"','trial_name="formal-parallel-v2-"')
    src=one(src,'spec["kind"]=="parallel" and not spec["formal"]',
            'spec["kind"]=="parallel" and spec["formal"] and not spec["qualification_only"]')
    src=one(src,qual.ORDER.name,ORDER.name)
    src=one(src,'spec["iterations"]==8','spec["iterations"]==30')
    p=W/'parallel_formal_v1_clock.py'
    compile(src,str(p),'exec')
    if not p.exists():
        with p.open('x')as f:
            f.write(src)
    assert p.read_text()==src
    return p


def paths(row):
    nm=row['directory']
    return B/nm,Q/'jobs'/(nm+'.json'),Q/'runs'/(nm+'.json'),OUT/('after-%02d.json'%row['index'])


def select(matrix, group, load):
    cell,=[c for c in matrix['formal_cells'] if c['experiment']=='D' and c['group']==group and c['load']==load]
    assert cell['target']==30 and cell['variant']=='parallel' and cell['requests_per_round']==3
    assert cell['requests']==['PlanRoute','LocateObject','GetRobotState'] and cell['deadline_ms']==[1000,1000,500]
    return cell


def check_sources(row):
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())


def verified_parent(parent):
    root,job,receipt,mark=qual.paths(parent)
    proof=read(mark)
    assert read(job)==parent and proof['passed'] and not proof['formal'] and proof['directory']==root.name
    assert read(receipt)['returncode']==0 and sha(receipt)==proof['receipt']
    assert sha(root/'measurement.json')==proof['measurement'] and sha(root/'direct/result.json')==proof['raw']
    assert sha(root/'exp_a/scene-release.json')==proof['release']
    release=read(root/'exp_a/scene-release.json')
    assert release['scene_released'] and release['guest_released']
    check_sources(parent)
    assert review_direct(root,parent)==proof['by_load'] and qual.distinct_review(root,parent)==proof['detail']
    return mark


def qualify():
    assert read(qual.OUT/'completed.json')==dict(order=REFERENCE,count=2,matrix=sha(MATRIX))
    assert sha(qual.ORDER)==REFERENCE
    parents=read(qual.ORDER)['runs']
    assert len(parents)==2 and read(STATE)==read(qual.paths(parents[-1])[3])
    assert [row['group'] for row in parents]==['Opt2','Opt1+Opt2']
    for parent in parents:
        verified_parent(parent)
    return parents


def register():
    assert not ORDER.exists() and not list(qemu_pids())
    base=read(MATRIX)
    checks(W,base)
    assert summarize(W)['matrix_sha256']==sha(MATRIX)
    parents=qualify()
    clock=adapt()
    jobs=[]
    for i,parent in enumerate(parents,1):
        for load in ('idle','S4'):
            assert select(base,parent['group'],load)['missing']==30
        name=parent['directory'].replace('D2-qual-','D2-formal-').replace('-r2','-r1')
        assert name.startswith('D2-formal-parallel-v2-')
        hashes=dict(parent['source_sha256'])
        for p in (clock,Path(__file__).resolve(),D/'summarize_formal_matrix.py',D/'match_cohort_rounds.py'):
            if str(p) in hashes:
                assert hashes[str(p)]==sha(p)
            hashes[str(p)]=sha(p)
        row=dict(parent,formal=True,qualification_only=False,directory=name,index=i,group_round=1,
                 iterations=30,clock=str(clock),source_sha256=hashes,registered=stamp(),prior=parent['directory'],
                 qualification_digest=sha(qual.paths(parent)[3]),baseline=sha(MATRIX),
                 method='resident-direct-distinct',call_success='completed and business succeeded within budget',
                 round_success='all three calls within their respective budgets',attempt=1)
        assert not any(p.exists() for p in (*paths(row),Path('/tmp')/('eos-'+name[3:])))
        jobs.append(row)
    exact(OUT/'initial-matrix.json',base)
    persist(ORDER,dict(profile='matched-cohort-v1',baseline=sha(MATRIX),runs=jobs,
                       qualification=REFERENCE,rounds=120,calls=360))
    persist(OUT/'registration.json',dict(order=sha(ORDER),rounds=120,calls=360,registered=stamp()))
    print('registered resident sessions',len(jobs),'rounds',120,flush=True)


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
    assert seed['verified'] and seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,3)
    persist(job,row)
    cmd=[sys.executable,'-Bu',row['clock'],str(row['group_round']),'--measure=motion',
         '--motion-label=parallel-D','--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':
        cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=True,
             group=row['group'],load=row['load'],design='D',started=stamp(),pid=os.getpid())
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
    root,job,receipt,mark=paths(row)
    run=read(receipt)
    assert read(job)==row and run['directory']==root.name and run['formal'] and not list(qemu_pids())
    check_sources(row)
    assert run['returncode']==0, 'Preserve the failed session for original receipt reconciliation'
    release=read(root/'exp_a/scene-release.json')
    start=read(root/'formal-start.json')
    assert start['formal'] and start['experiment']=='D' and start['kernel']==row['kernel']
    assert start['resources']==dict(vcpu=1,mib=4096,acceleration='kvm',solver_wall_s=3)
    assert start['gate']=='kernel' and start['delay_ms']==0 and start['load']=='idle+s4'
    assert release['guest_released'] and release['scene_released'] and start['scene']==release['retired_scene']
    m=read(root/'measurement.json')
    assert m['directory']==root.name and m['formal'] and m['passed'] and all(m['checks'].values())
    assert m['max_base_mm']<.1 and m['trajectory_samples']>0 and m['no_motion'] and m['balanced']
    assert m['by_load']==review_direct(root,row)
    raw=read(root/'direct/result.json')
    assert raw['sha256']==sha(root/'direct/probe.pyz')
    detail=qual.distinct_review(root,row)
    accel=read(root/'accel-window.json')
    frames=read(root/'gate-window.json')
    sched=read(root/'scheduler-window.json')
    counters=m['counters']
    before,after=[read(root/('counters-'+k+'.json'))for k in ('before','after')]
    assert all(after[k]-before[k]==v for k,v in counters.items())
    assert len(accel)==len({x['job']for x in accel})==len({x['invocation']for x in accel})==counters['accel_terminal']
    assert all(x['reaped'] and x['terminal']==3 and x['callback_status']=='succeeded' for x in accel)
    assert len(frames)==60==counters['vision_frame_accepts'] and not counters['vision_frame_rejects']
    assert len(sched)==(60 if row['side']=='joint' else 0)
    assert all(x['scene']==start['scene'] and x['generation']==start['generation']for x in frames)
    evidence={k:sha(root/k) for k in ('direct/result.json','direct/probe.pyz','measurement.json','trajectory.jsonl',
              'exp_a/scene-release.json','formal-start.json','gate-window.json','accel-window.json','scheduler-window.json',
              'counters-before.json','counters-after.json','host-power.json')}
    proof=OUT/(root.name+'-reviewed.json')
    exact(proof,dict(registered=sha(job),receipt=sha(receipt),detail=detail,evidence=evidence,counters=counters,
                     raw=sha(root/'direct/result.json'),qualification=row['qualification_digest']))
    result=[]
    for mode,load in [('idle','idle'),('s4','S4')]:
        samples=raw['platform'][mode]['samples']
        for n in range(1,31):
            calls=samples[(n-1)*3:n*3]
            plan,loc,state=calls
            assert all(x['round']==n and x['ok'] and x['business_status']=='succeeded' for x in calls)
            a,=[x for x in accel if x['invocation']==plan['invocation']]
            g,=[x for x in frames if x['invocation']==loc['invocation']]
            elapsed=a['finished_ns']-a['submitted_ns']
            assert elapsed>=0 and a['reaped']
            count=sum(not x['deadline_miss']for x in calls)
            directory=root/'rounds'/('%s-%02d'%(mode,n))
            directory.mkdir(exist_ok=True,parents=True)
            rec=dict(formal=True,group=row['group'],load=load,group_round=n,directory=str(directory.relative_to(B)),
                     session=root.name,case=row['case'],scenario='S1',design='D',variant='parallel',attempt=1,
                     protocol=row['protocol'],profile=row['profile'],started=run['started'],ended=run['ended'],
                     scene=start['scene'],generation=start['generation'],review=sha(proof),execution=plan['invocation'],
                     requests=calls,job=a['job'],kernel_job_elapsed_ns=elapsed,kernel_deadline_ns=a['deadline_ns'],
                     kernel_job_in_budget=elapsed<=a['deadline_ns'],age_upper_ms=g['age_upper_ns']/1e6,
                     mechanism_verified=True,load_verified=True,task_successes=3,request_hits=count,passed=count==3)
            exact(directory/'result.json',rec)
            result.append(rec)
    assert len(result)==60 and len({r['execution']for r in result})==60
    exact(root/'verified-rounds.json',result)
    return result


def archive(row,previous):
    root,job,receipt,mark=paths(row)
    results=review(row)
    matrix=read(MATRIX)
    written=sha(MATRIX)!=previous
    totals={}
    for load in ('idle','S4'):
        group=row['group']
        cell=select(matrix,group,load)
        records=[r for r in results if r['load']==load]
        assert len(records)==30
        passed=sum(r['passed']for r in records)
        if written:
            assert cell['trials']==records and cell['attempted']==30 and cell['passed']==passed
        else:
            assert cell['attempted']==0 and cell['missing']==30 and not cell['trials']
            cell.update(trials=records,attempted=30,passed=passed,failed=30-passed,missing=0)
        totals[load]=dict(rounds=30,passed=passed,failed=30-passed,requests=90,
                          on_time=sum(r['request_hits'] for r in records),successful=sum(r['task_successes']for r in records))
    all_ids=[t['invocation']for c in matrix['formal_cells'] if c['experiment']=='D' for r in c['trials']for t in r['requests']]
    assert len(all_ids)==len(set(all_ids))==row['index']*180
    checks(W,matrix)
    if not written:
        matrix['updated']=results[-1]['ended']
        replace(MATRIX,matrix)
    table=summarize(W)
    assert table['matrix_sha256']==sha(MATRIX)
    replace(W/'formal-coverage-audit.json',table)
    record=dict(phase='verified',formal=True,index=row['index'],group=group,directory=root.name,
                design='D',totals=totals,measured=60,receipt=sha(receipt),review=results[0]['review'],
                records=sha(root/'verified-rounds.json'),matrix=sha(MATRIX),previous=previous,ended=results[-1]['ended'])
    exact(mark,record)
    replace(STATE,record)
    print('archived',group,totals,flush=True)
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
        print(adapt().name,len(qualify()),'qualified sessions verified')
        return
    with (W/'parallel-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.register:
            with ExitStack()as stack:
                full_lock(stack)
                register()
            return
        assert sha(ORDER)==read(OUT/'registration.json')['order']
        series=read(ORDER)
        assert len(series['runs'])==2 and series['qualification']==sha(qual.ORDER)==REFERENCE
        previous=series['baseline']
        for row in series['runs']:
            root,job,receipt,mark=paths(row)
            if mark.exists():
                record=read(mark)
                assert record['previous']==previous and record['directory']==row['directory'] and record['measured']==60
                assert sha(root/'verified-rounds.json')==record['records'] and sha(receipt)==record['receipt']
                previous=record['matrix']
                continue
            with ExitStack()as stack:
                full_lock(stack)
                parent=read(qual.ORDER)['runs'][row['index']-1]
                assert sha(verified_parent(parent))==row['qualification_digest']
                assert parent['seed_image']==row['seed_image'] and parent['kernel']==row['kernel']
                if not receipt.exists():
                    assert sha(MATRIX)==previous and not root.exists() and not job.exists()
                    assert read(STATE)==(read(qual.OUT/'check-02.json') if row['index']==1 else read(OUT/'after-01.json'))
                    execute(row)
                previous=archive(row,previous)['matrix']
        assert previous==sha(MATRIX)
        exact(OUT/'completed.json',dict(order=sha(ORDER),matrix=previous,rounds=120,requests=360))


if __name__=='__main__':
    main()
