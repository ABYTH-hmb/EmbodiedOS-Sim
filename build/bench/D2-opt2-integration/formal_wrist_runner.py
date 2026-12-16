from pathlib import Path
import sys
sys.path.insert(0,str(Path("scripts/bench").resolve()))
from run_formal_motion import *
ROOT=Q/'reviews/matched-wrist-v1'
CLOCK=WORK/'formal_wrist_clock_v1.py'
ORDER=WORK/'matched-wrist-order.json'
STATE=WORK/'matched-wrist-state.json'

def select(matrix,row):
    c,=[v for v in matrix['formal_cells'] if v['group']==row['group'] and v['case']==row['case'] and v['load']=='S4']
    assert c['experiment']=='E' and c['target']==30 and row['case']=='MoveToPosture 连续定位'
    return c

def prepare(i):
    assert __debug__ and sha(ORDER)==read(ROOT/'registration.json')['order'] and 1<=i<=60
    plan=read(ORDER)
    row=plan['runs'][i-1]
    assert row['formal'] and row['index']==i and row['group_round']==(i+1)//2
    assert row['controls']['offset_rad']==(.03 if row['group_round']%2 else -.03)
    assert row['qualification_digest']==sha(ROOT/(row['qualification']+'-review.json'))
    assert all(sha(Path(k))==v for k,v in row['source_sha256'].items())
    if i>1:
        prior=read(ROOT/('after-%02d.json'%(i-1)))
        assert prior==read(STATE) and prior['next_index']==i and prior['phase']=='verified'
    assert sha(MATRIX)==(plan['baseline'] if i==1 else prior['matrix'])
    return row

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
    assert select(read(MATRIX),row)['attempted']==n-1
    pair=read(BENCH/read(WORK/'matched-storage-state.json')['trial']/'paired-geometry-storage.json')
    donor=Path('/tmp')/('eos-'+pair[side][3:])
    seed=read(Q/row['revision']/side/'seal.json')
    assert pair['matched'] and donor.is_dir() and seed['donor_trial']==pair[side]
    assert seed['posture'] and seed['verified'] and seed['navigation'] and seed['kernel']==row['kernel'] and seed['top_sha256']==row['seed_image']
    assert (row['solver_seconds'],row['vcpu'],row['mib'],row['batch_size'])==(3,1,4096,24)
    persist(job,row)
    cmd=[sys.executable,'-Bu',str(CLOCK),str(n),'--measure=motion','--motion-label='+row['load']+'-'+row['design'],
         '--gate','--feedback','--reuse='+str(donor)]
    if side=='joint':cmd+=['--combined','--cycles']
    run=dict(directory=nm,index=row['index'],phase='running',formal=True,group=row['group'],load=row['load'],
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
