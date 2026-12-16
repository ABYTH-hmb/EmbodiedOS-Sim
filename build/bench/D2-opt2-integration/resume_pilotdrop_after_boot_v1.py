"""Continue the single F2 batch after the preboot refusal in slot one."""
import sys,os,fcntl
from pathlib import Path
from contextlib import ExitStack
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
from verify_matched_pilot_boot import schedule,PRE,INITIAL,FIRST
import run_matched_pilot_drop_v1 as c
from run_formal_motion import read,sha,persist,stamp

def ready():
    series=schedule()
    diag=read(PRE/'diagnostic.json')
    prior=read(c.ORDER)['runs'][0]
    old,job,rec,mark=c.paths(prior)
    assert read(rec)==diag['state']==read(c.STATE) and sha(rec)==diag['run'] and sha(job)==diag['job']
    assert not mark.exists() and not (old/'box-01').exists() and not (old/'formal-start.json').exists()
    assert not (old/'exp_a/fault-ready.json').exists() and not (old/'qemu-identity.json').exists()
    assert read(old/'preboot-termination.json')['submitted'] is False
    assert not list(c.qemu_pids()) and not (PRE/'resume.json').exists() and not (c.OUT/'completed.json').exists()
    assert sha(c.MATRIX)==series['baseline']==read(W/'formal-coverage-audit.json')['matrix_sha256']
    for row in series['runs']:
        root,j,r,m=c.paths(row)
        assert all(sha(Path(p))==v for p,v in row['source_sha256'].items())
        assert not any(p.exists()for p in (root,j,r,m,r.with_suffix('.log'),Path('/tmp')/('eos-'+root.name[3:])))
    return series

def main():
    assert __debug__ and W==c.W.resolve()
    os.umask(0o077)
    with (c.OUT/'pilot-drop-section.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ExitStack()as lock:
            c.full_lock(lock)
            series=ready()
            previous=series['baseline']
            last=read(c.STATE)
            persist(PRE/'resume.json',dict(time=stamp(),order=INITIAL,first=FIRST,previous=previous,
                controller=sha(Path(__file__)),demo=sha(Path('scripts/democtl.sh')),guard=sha(Path('scripts/bench/verify_matched_pilot_boot.py'))))
        for i,row in enumerate(series['runs'],1):
            with ExitStack()as lock:
                c.full_lock(lock)
                assert sha(c.MATRIX)==previous and read(c.STATE)==last and not list(c.qemu_pids())
                assert i==row['index'] and schedule()['runs'][i-1]==row
                assert c.select(read(c.MATRIX),row['group'])['attempted']==row['group_round']-1
                assert not any(p.exists()for p in c.paths(row))
                c.execute(row)
                last=c.review(row)
                assert last==c.archived(row,read(c.MATRIX))
                previous=last['matrix']
        assert sha(c.MATRIX)==previous
        persist(c.OUT/'completed.json',dict(order=INITIAL,supplement=FIRST,matrix=previous,rounds=20))
if __name__=='__main__':
    main()
