"""Bounded paired qualification of the historical in-guest Exp-D resident workload."""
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
from native_parallel_measure import review_direct
from match_cohort_rounds import checks

H=B/'D2-hwaccel-verification'
ROOT=Q/'reviews/matched-parallel-v1'
OUT=ROOT/'qualification-v2'
STATE=W/'matched-parallel-state.json'
MATRIX=W/'formal-matrix.json'
ORDER=W/'matched-parallel-qualification-v2.json'
PAST=Q/'reviews/matched-vision-v1/formal-stale-v1'
SOURCE=W/'matched-vision-stale-formal-order.json'
PROTOCOL='matched-parallel-v1'


def create(name, text):
    p=W/('parallel_q2_'+name+'.py')
    compile(text,str(p),'exec')
    if not p.exists():
        with p.open('x') as f:
            f.write(text)
    assert p.read_text()==text
    return p


def adapt():
    """Make each call distinct without changing the official transport, work or deadlines."""
    q1=lambda part:(W/('parallel_q1_'+part+'.py')).read_text()
    probe=q1('probe')
    probe=one(probe,'parallel_q1_workload.py','parallel_q2_workload.py')
    probe=one(probe,'for name in ["resident_direct.py","load_worker.py"]:','''z.write(Path(__file__).with_name("parallel_q2_worker.py"),"load_worker.py")
        for name in ["resident_direct.py"]:''')
    source=q1('workload')
    source=one(source,'import argparse','import argparse\nimport uuid')
    source=one(source,'        res = {}','''        res = {}
        invocation="d-fg-"+uuid.uuid4().hex
        data=dict(spec["input"],invocation_id=invocation)''')
    source=one(source,'client.run_ability_direct(spec["role"], spec["task_name"], spec["input"],',
               'client.run_ability_direct(spec["role"], spec["task_name"], data,')
    source=one(source,'        missed = (not ok)', '''        body=res.get("payload") or {}
        actual=body.get("execution",body)
        missed = (not ok)''')
    source=one(source,'            "task_id": res.get("task_id"),','''            "task_id": res.get("task_id"),
            "invocation": invocation,
            "observed_invocation": actual.get("invocation_id"),
            "business_status": actual.get("status"),
            "business_error": actual.get("error_code"),
            "response_fields": sorted(actual.keys()) if actual.get("invocation_id")!=invocation else [],''')
    # The resident load process issues independent plans via the same local endpoint.
    worker=one((H/'load_worker.py').read_text(),'import json','import json\nimport uuid')
    worker=one(worker,'route["task_name"],route["input"],timeout=12)',
               'route["task_name"],dict(route["input"],invocation_id="d-bg-"+uuid.uuid4().hex),timeout=12)')
    worker=one(worker,'                stats["plan_ok" if reply["status"]','''                out=reply.get("payload") or {}
                execution=out.get("execution",out)
                if execution.get("status")!="succeeded":
                    stats["plan_business_errors"]=stats.get("plan_business_errors",0)+1
                stats["plan_ok" if reply["status"]''')
    pre=q1('prepare').replace('qual-parallel-v1-', 'qual-parallel-v2-').replace('formal-parallel-v1-','formal-parallel-v2-')
    clock=one(q1('clock'),'label=="parallel-Q" and n==1','label=="parallel-Q" and n==2')
    clock=one(clock,'qual-parallel-v1-', 'qual-parallel-v2-')
    clock=one(clock,'matched-parallel-qualification-v1.json','matched-parallel-qualification-v2.json')
    clock=one(clock,'parallel_q1_prepare.py','parallel_q2_prepare.py')
    return tuple(create(k,v) for k,v in [('probe',probe),('workload',source),('prepare',pre),('clock',clock),('worker',worker)])


def prior_review():
    prior=ROOT/'qualification-v1'
    proof=prior/'failure-01-reconciled.json'
    assert sha(proof)=='d8eef74f988d66da00454bf3d771f639858664d9cdbbcfd7d643fbe5067e3bdb'
    receipt=read(proof)
    assert read(STATE)==read(prior/'check-01.json') and receipt['summary_sha256']==sha(prior/'check-01.json')
    assert receipt['scene_released'] and receipt['guest_released'] and receipt['no_pending_framework_task']
    assert not receipt['passed'] and not receipt['formal'] and sha(MATRIX)==receipt['matrix']
    assert sha(B/receipt['directory']/'exp_a/scene-release.json')==receipt['release']
    for row in read(W/'matched-parallel-qualification-v1.json')['runs']:
        assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        if row['index']==2:
            assert not any(p.exists() for p in paths(row)[:3])


def distinct_review(trial, row):
    """Join foreground business invocations with guest records, separately from framework task IDs."""
    samples=read(trial/'direct/result.json')['platform']
    accel=read(trial/'accel-window.json')
    gates=read(trial/'gate-window.json')
    sched=read(trial/'scheduler-window.json')
    summary={}
    ids=set()
    for mode in ['idle','s4']:
        r=samples[mode]
        tasks=r['samples']
        before,after=r['started_ns'],r['finished_ns']
        assert all(t['invocation'].startswith('d-fg-') and t['observed_invocation']==t['invocation']
                   and t['business_status']=='succeeded' for t in tasks)
        for t in tasks:
            assert t['invocation'] not in ids
            ids.add(t['invocation'])
        plans={t['invocation'] for t in tasks[::3]}
        locs={t['invocation'] for t in tasks[1::3]}
        jobs=[x for x in accel if x['invocation'] in plans]
        frames=[x for x in gates if x['invocation'] in locs]
        assert len(jobs)==len(frames)==row['iterations']
        assert {x['invocation'] for x in jobs}==plans and {x['invocation'] for x in frames}==locs
        assert all(x['task']=='PlanRoute' and x['terminal']==3 and x['reaped'] and x['callback_status']=='succeeded'
                   and before<=x['submitted_ns']<=x['finished_ns']<=after for x in jobs)
        assert all(x['task']=='LocateObject' and x['mode']=='kernel' and x['allowed'] and x['buffer_released']
                   and before<=x['check_ns']<=after and 0<=x['age_upper_ns']<=1_500_000_000 for x in frames)
        extra=[x for x in accel if x['invocation'].startswith('d-bg-') and before<=x['submitted_ns']<=after]
        if mode=='s4':
            assert extra and not r['interference_receipt']['latest_during'].get('plan_business_errors',0)
        else:
            assert not extra
        reservations=[x for x in sched if x['invocation'] in locs]
        if row['side']=='joint':
            assert len(reservations)==row['iterations'] and {x['invocation'] for x in reservations}==locs
            assert all(x['registered'] and x['unregistered'] and x['task_class']==1 for x in reservations)
        else:
            assert not sched
        summary[mode]=dict(plans=len(jobs),foreground_locates=len(frames),sensor_reservations=len(reservations),
                           max_age_ms=max(x['age_upper_ns'] for x in frames)/1e6,background_plans=len(extra),
                           job_ids=[x['job']for x in jobs],calls=len(tasks),on_time=sum(not t['deadline_miss']for t in tasks))
    assert len(ids)==6*row['iterations']
    return summary


def paths(row):
    nm=row['directory']
    return B/nm,Q/'jobs'/(nm+'.json'),Q/'runs'/(nm+'.json'),OUT/('check-%02d.json'%row['index'])


def register():
    assert not ORDER.exists()
    prior_review()
    matrix=read(MATRIX)
    checks(W,matrix)
    assert read(PAST/'completed.json')==dict(order=sha(SOURCE),matrix=sha(MATRIX),count=80)
    assert read(W/'matched-vision-state.json')==read(PAST/'after-80.json')
    cells=[t for t in matrix['formal_cells']if t['experiment']=='D']
    assert len(cells)==4 and all(c['missing']==c['target']==30 and c['deadline_ms']==[1000,1000,500]for c in cells)
    probe,workload,pre,clock,worker=adapt()
    jobs=[]
    for i,stem in enumerate(('opt2-feedback','opt12-cycles'),1):
        ancestor=read(SOURCE)['qualification'][i-1]
        sig=read(PAST/('check-%02d.json'%i))
        assert sig['directory']==ancestor['directory'] and sig['passed'] and not ancestor['formal']
        name='D2-qual-parallel-v2-'+stem+'-r2'
        lineage={k:ancestor[k] for k in ('group','revision','side','seed_image','kernel','profile','solver_seconds','vcpu',
                 'mib','clearance_repair','bounded_publication','snapshot_encoding','pending_observation',
                 'depth_clock','paired_producer','camera_cost','capture_cadence','capture_cas','prepared_locate',
                 'sensor_journal','standby_socket','dispatch_cost','capture_terminal')}
        hashes=dict(ancestor['source_sha256'])
        for p in (probe,workload,pre,clock,worker,Q/'vision-worker-v1/service.py',Path(__file__).resolve(),D/'native_parallel_measure.py',H/'guest_framework.py',
                  H/'resident_direct.py',H/'load_worker.py',D/'common.py',D/'exp_d_mixed_concurrency.py',D/'exp_d_metrics.py',
                  D/'exp_a_latency.py',W/'vision_receipts_v14.py',W/'fresh_c1_prepare.py',W/'fresh_c1_clock.py'):
            if str(p) in hashes:
                assert hashes[str(p)]==sha(p)
            hashes[str(p)]=sha(p)
        assert all(sha(Path(k))==v for k,v in hashes.items())
        row=dict(lineage,directory=name,index=i,group_round=2,design='D',formal=False,qualification_only=True,
            protocol=PROTOCOL,prior=ancestor['directory'],baseline=sha(MATRIX),iterations=8,loads=['idle','s4'],
            load='idle+s4',variant='parallel',case='三路并发',scenario='S1',kind='parallel',controls=['kernel'],
            stale=False,delay_ms=0,strict_s4_requested=True,require_continuous_host=True,clock=str(clock),probe=probe.name,
            source_sha256=hashes,deadline_ms=[1000,1000,500],batch_size=3,registered=stamp())
        assert not any(p.exists()for p in paths(row))
        jobs.append(row)
    persist(ORDER,dict(profile='matched-cohort-v1',baseline=sha(MATRIX),runs=jobs))
    persist(OUT/'registration.json',dict(order=sha(ORDER),count=len(jobs),registered=stamp()))
    print('Registered two qualifications. No formal trials.',flush=True)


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
         '--motion-label=parallel-Q','--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':
        cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],group_round=row['group_round'],phase='running',formal=False,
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


def audit(row):
    trial,job,receipt,mark=paths(row)
    rc=read(receipt)
    assert read(job)==row and rc['directory']==trial.name and not rc['formal'] and not list(qemu_pids())
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    release=read(trial/'exp_a/scene-release.json')
    assert release['guest_released'] and release['scene_released']
    m=read(trial/'measurement.json')
    raw=trial/'direct/result.json'
    assert m['directory']==trial.name and not m['formal'] and m['passed']==(rc['returncode']==0)
    assert sha(MATRIX)==row['baseline']
    detail={}
    error=None
    if m['passed']:
        assert all(m['checks'].values()) and review_direct(trial,row)==m['by_load']
        try:
            detail=distinct_review(trial,row)
        except (AssertionError,KeyError,ValueError,TypeError) as exc:
            import traceback
            error=dict(kind=type(exc).__name__,lines=[e.lineno for e in traceback.extract_tb(exc.__traceback__)])
    passed=m['passed'] and error is None
    record=dict(rc,phase='verified' if passed else 'needs_review',passed=passed,detail=detail,error=error,
                counters=m.get('counters'),by_load=m.get('by_load'),receipt=sha(receipt),measurement=sha(trial/'measurement.json'),
                raw=sha(raw)if raw.is_file()else None,release=sha(trial/'exp_a/scene-release.json'),matrix=sha(MATRIX))
    persist(mark,record)
    replace(STATE,record)
    print(trial.name,record['passed'],record['by_load'],record['counters'],flush=True)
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
        print([p.name for p in adapt()])
        return
    with (W/'parallel-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.register:
            with ExitStack()as s:
                full_lock(s)
                register()
            return
        assert sha(ORDER)==read(OUT/'registration.json')['order']
        for row in read(ORDER)['runs']:
            trial,job,receipt,mark=paths(row)
            if mark.exists():
                past=read(mark)
                assert past['passed'] and past['directory']==row['directory'] and past['raw']==sha(trial/'direct/result.json')
                continue
            with ExitStack()as s:
                full_lock(s)
                assert sha(MATRIX)==row['baseline']
                if not receipt.exists():
                    assert not trial.exists() and not job.exists()
                    execute(row)
                result=audit(row)
                if not result['passed']:
                    raise RuntimeError('Preserve qualification and review before any further submission')
        if not (OUT/'completed.json').exists():
            persist(OUT/'completed.json',dict(order=sha(ORDER),count=2,matrix=sha(MATRIX)))


if __name__=='__main__':
    main()
