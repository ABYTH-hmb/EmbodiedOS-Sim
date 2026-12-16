import sys,os
from pathlib import Path
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from run_formal_motion import *
from contextlib import ExitStack
CLOCK=WORK/'wrist_clock_v2.py'
STATE=WORK/'matched-wrist-state.json'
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

os.umask(0o077)
with ExitStack() as stack:
    full_lock(stack)
    row=read(Path(__file__).with_suffix('.json'))
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    execute(row)
