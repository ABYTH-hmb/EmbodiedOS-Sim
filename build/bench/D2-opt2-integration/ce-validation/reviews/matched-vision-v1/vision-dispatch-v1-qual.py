import sys,os
from pathlib import Path
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from run_formal_motion import *
from contextlib import ExitStack
CLOCK=WORK/'vision-dispatch-v1-clock.py'
STATE=WORK/'matched-vision-state.json'
def execute(row):
    nm=row['directory']
    n=row['group_round']
    side=row['side']
    job=Q/'jobs'/(nm+'.json')
    receipt=Q/'runs'/job.name
    log=receipt.with_suffix('.log')
    trial=BENCH/nm
    guest=Path('/tmp')/('eos-'+nm[3:])
    assert not any(f.exists() for f in (trial,guest,job,receipt,log,ROOT/(nm+'-reviewed.json')))
    assert not row['formal']
    pair=read(BENCH/read(WORK/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['verified'] and seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,24)
    persist(job,row)
    cmd=[sys.executable,'-Bu',str(CLOCK),str(row['index']),'--measure=motion','--motion-label='+row['load']+'-'+row['design'],
         '--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],phase='running',formal=False,group=row['group'],load=row['load'],
             design=row['design'],started=stamp(),pid=os.getpid())
    with log.open('x') as out:
        process=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT)
        run.update(runner_pid=process.pid)
        replace(STATE,run)
        rc=process.wait()
    release=trial/'exp_a/scene-release.json'
    measured=trial/'measurement.json'
    ok=bool(rc==0 and measured.is_file() and read(measured)['passed'] and release.is_file() and
            read(release)['guest_released'] and read(release)['scene_released'] and not list(qemu_pids()))
    run.update(phase='needs_audit' if ok else 'needs_review',passed=ok,returncode=rc,ended=stamp())
    persist(receipt,run)
    replace(STATE,run)


import fcntl
os.umask(0o077)
dest=Q/'reviews/matched-vision-v1'
lock=(WORK/'vision-section.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
for row in read(Path(__file__).with_suffix('.json'))['runs']:
    with ExitStack() as stack:
        full_lock(stack)
        assert not list(qemu_pids()) and all(sha(Path(k))==v for k,v in row['source_sha256'].items())
        nm=row['directory']
        assert not (dest/(nm+'-reviewed.json')).exists()
        execute(row)
        td=BENCH/nm
        rc=read(Q/'runs'/(nm+'.json'))
        assert rc==read(STATE) and rc['passed'] and rc['returncode']==0 and not list(qemu_pids())
        m=read(td/'measurement.json')
        a,=m['cases']
        mode,=row['controls']
        assert m['passed'] and all(m['checks'].values()) and a['verified'] and all(a['checks'].values())
        t=read(td/(mode+('-stale' if row['stale'] else '-fresh'))/'timing.json')
        assert t['vision_accepts']==int(not row['stale']) and t['vision_rejects']==int(row['stale'] and mode=='kernel') and t['invocation']==a['locate'] and t['capture']['invocation_id']==a['capture']
        assert a['mode']==mode and a['stale']==row['stale'] and m['common']['verified']
        if not row['stale']:assert a['status']=='succeeded' and 0<=a['age_ms']<=1500
        else:assert a['age_ms']>=2200 and a['status']=='failed' and a['mode']==mode and a['stale'] and a['hold_ms'] is not None and a['hold_ms']>=0
        assert m['max_base_mm']<0.1 and a['samples']>0
        result=dict(directory=nm,group=row['group'],formal=False,verified=True,elapsed_ms=(t['end_ns']-t['capture_begin_ns'])/1e6,age_ms=a['age_ms'],capture=a['capture'],locate=a['locate'],accepts=t['vision_accepts'],rejects=t['vision_rejects'],base_mm=m['max_base_mm'],samples=a['samples'],measurement=sha(td/'measurement.json'),hold_ms=a['hold_ms'],mode=mode)
        persist(dest/(nm+'-reviewed.json'),result)
        print(nm,mode,result['age_ms'],result['hold_ms'],result['rejects'],flush=True)
