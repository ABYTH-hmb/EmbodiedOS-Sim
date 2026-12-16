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
OUT=ROOT/'qualification-v1'
STATE=W/'matched-parallel-state.json'
MATRIX=W/'formal-matrix.json'
ORDER=W/'matched-parallel-qualification-v1.json'
PAST=Q/'reviews/matched-vision-v1/formal-stale-v1'
SOURCE=W/'matched-vision-stale-formal-order.json'
PROTOCOL='matched-parallel-v1'


def create(name, text):
    p=W/('parallel_q1_'+name+'.py')
    compile(text,str(p),'exec')
    if not p.exists():
        with p.open('x') as f:
            f.write(text)
    assert p.read_text()==text
    return p


def make_probe():
    # Original direct launch, login, worker pool, CPU/memory, planning and GLB transport.
    # No credentials are serialized. Only the private simulator port is selected at launch.
    probe=(H/'guest_framework.py').read_text()
    assert probe.count('http://10.0.2.2:8036')==2
    probe=one(probe,'archive=io.BytesIO()','''entry=entry.replace("http://10.0.2.2:8036","http://10.0.2.2:"+str(cfg["physics_port"]))
compile(entry,"__main__.py","exec")
archive=io.BytesIO()''')
    probe=one(probe,'for mode in ["idle","s4"]:', '''for mode in ["idle","s4"]:
    begin_ns=time.monotonic_ns()''')
    probe=one(probe,'results[mode]=dict(error=str(e),kind=type(e).__name__)',
              'results[mode]=dict(kind=type(e).__name__)')
    probe=one(probe,'        if interferer:interferer.stop()', '''        if interferer:interferer.stop()
        if mode in results:
            results[mode].update(started_ns=begin_ns,finished_ns=time.monotonic_ns())
        if mode not in results or results[mode].get("ok_calls")!=3*ITERATIONS:
            break''')
    probe=one(probe,'["common.py","exp_d_mixed_concurrency.py"]','["common.py","exp_d_metrics.py"]')
    probe=one(probe,'    if args.resident:', '''    z.write(Path(__file__).with_name("parallel_q1_workload.py"),"exp_d_mixed_concurrency.py")
    if args.resident:''')
    probe=one(probe,'z.write(Path(__file__).with_name(name),name)',
              'z.write(Path(__file__).parent.parent/"D2-hwaccel-verification"/name,name)')
    probe=one(probe,' || tail -n 10 {remote}/result.log'," || grep -Eo '[[:alnum:]_]+Error:' {remote}/result.log | tail -n 5")
    i=probe.index("if not rows:")
    j=probe.index("result=json.loads",i)
    probe=probe[:i]+'''if len(rows)!=1:
    import re
    classes=[l.strip() for l in lines if re.fullmatch(r"[A-Za-z_]+Error:",l.strip())]
    (out/"diagnostic.json").write_text(json.dumps(dict(error_classes=classes[-5:],results=len(rows),
        finished=any(l.startswith(end+"=")for l in lines))))
    raise SystemExit("no unique completed guest result")
'''+probe[j:]
    src=(D/'exp_d_mixed_concurrency.py').read_text()
    src=one(src,'        t0 = time.monotonic()', '''        res = {}
        t0 = time.monotonic()''')
    src=one(src,'err = str(exc)[:200]','err = type(exc).__name__')
    src=one(src,'            "label": spec["label"],','''            "label": spec["label"],
            "task_id": res.get("task_id"),
            "terminal": res.get("status"),''')
    src=one(src,'    return {\n        "load": load_tag,','''        if round_ok!=concurrency:
            break
    return {
        "load": load_tag,''')
    return create('probe',probe),create('workload',src)


def adapt():
    probe,workload=make_probe()
    prep=(W/'fresh_c1_prepare.py').read_text().replace('matched-vision-v1',PROTOCOL).replace('vision-fresh-','parallel-v1-')
    prep=one(prep,'strict_s4_requested=row["load"]=="S4"', 'strict_s4_requested=True')
    pre=create('prepare',prep)
    src=(W/'fresh_c1_clock.py').read_text()
    i=src.index('    fresh_formal=label')
    j=src.index('\n',src.index('    trial_name=',i))
    src=src[:i]+'''    assert label=="parallel-Q" and n==1
    fresh_formal=False
    trial_name="qual-parallel-v1-"+trial_name'''+src[j:]
    i=src.index('        assert spec["protocol"]=="matched-vision-v1"')
    j=src.index('        if formal_carry:',i)
    src=src[:i]+'''        assert spec["protocol"]=="matched-parallel-v1" and spec["profile"]=="matched-cohort-v1"
        assert spec["revision"]=="vision-poll-v1" and spec["kind"]=="parallel" and not spec["formal"]
        assert spec["group_round"]==n and spec["variant"]=="parallel" and spec["controls"]==["kernel"] and not spec["stale"]
        assert spec==read(w/"matched-parallel-qualification-v1.json")["runs"][spec["index"]-1]
        assert spec["load"]=="idle+s4" and spec["design"]=="D" and spec["iterations"]==8
'''+src[j:]
    src=one(src,'spec["kind"]=="vision"','spec["kind"]=="parallel"')
    src=one(src,'fresh_c1_prepare.py',pre.name)
    src=one(src,'str(w/"fresh_c1_measure.py")','"scripts/bench/native_parallel_measure.py"')
    clock=create('clock',src)
    return probe,workload,pre,clock


def paths(row):
    nm=row['directory']
    return B/nm,Q/'jobs'/(nm+'.json'),Q/'runs'/(nm+'.json'),OUT/('check-%02d.json'%row['index'])


def register():
    assert not ORDER.exists() and not STATE.exists()
    matrix=read(MATRIX)
    checks(W,matrix)
    assert read(PAST/'completed.json')==dict(order=sha(SOURCE),matrix=sha(MATRIX),count=80)
    assert read(W/'matched-vision-state.json')==read(PAST/'after-80.json')
    cells=[t for t in matrix['formal_cells']if t['experiment']=='D']
    assert len(cells)==4 and all(c['missing']==c['target']==30 and c['deadline_ms']==[1000,1000,500]for c in cells)
    probe,workload,pre,clock=adapt()
    jobs=[]
    for i,stem in enumerate(('opt2-feedback','opt12-cycles'),1):
        ancestor=read(SOURCE)['qualification'][i-1]
        sig=read(PAST/('check-%02d.json'%i))
        assert sig['directory']==ancestor['directory'] and sig['passed'] and not ancestor['formal']
        name='D2-qual-parallel-v1-'+stem+'-r1'
        lineage={k:ancestor[k] for k in ('group','revision','side','seed_image','kernel','profile','solver_seconds','vcpu',
                 'mib','clearance_repair','bounded_publication','snapshot_encoding','pending_observation',
                 'depth_clock','paired_producer','camera_cost','capture_cadence','capture_cas','prepared_locate',
                 'sensor_journal','standby_socket','dispatch_cost','capture_terminal')}
        hashes=dict(ancestor['source_sha256'])
        for p in (probe,workload,pre,clock,Path(__file__).resolve(),D/'native_parallel_measure.py',H/'guest_framework.py',
                  H/'resident_direct.py',H/'load_worker.py',D/'common.py',D/'exp_d_mixed_concurrency.py',D/'exp_d_metrics.py',
                  D/'exp_a_latency.py',W/'vision_receipts_v14.py',W/'fresh_c1_prepare.py',W/'fresh_c1_clock.py'):
            if str(p) in hashes:
                assert hashes[str(p)]==sha(p)
            hashes[str(p)]=sha(p)
        assert all(sha(Path(k))==v for k,v in hashes.items())
        row=dict(lineage,directory=name,index=i,group_round=1,design='D',formal=False,qualification_only=True,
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
    if m['passed']:
        assert all(m['checks'].values()) and review_direct(trial,row)==m['by_load']
    record=dict(rc,phase='verified' if m['passed']else 'needs_review',passed=m['passed'],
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
