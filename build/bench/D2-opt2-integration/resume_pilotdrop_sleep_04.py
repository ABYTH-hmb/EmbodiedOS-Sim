"""Resume one unchanged registered F2 batch with a replacement only for the interrupted slot."""
import sys,os,fcntl,hashlib,json
from contextlib import ExitStack
from pathlib import Path
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
from verify_matched_pilot_boot import schedule,INITIAL,FIRST,SLEEP04
import run_matched_pilot_drop_v1 as c
from run_formal_motion import read,sha,persist,stamp
from retire_pilotdrop_sleep_04 import OUT,audit
def ready():
    assert not list(c.qemu_pids()) and not (OUT/'resume.json').exists() and not (c.OUT/'completed.json').exists()
    series=schedule()
    mat=read(c.MATRIX)
    c.checks(W,mat)
    before=read(OUT/'before.json')
    assert hashlib.sha256((json.dumps(before,ensure_ascii=False,indent=2)+'\n').encode()).hexdigest()==read(c.OUT/'after-03.json')['matrix']
    assert sha(c.MATRIX)==read(OUT/'registration.json')['matrix']==read(W/'formal-coverage-audit.json')['matrix_sha256']
    diag=read(OUT/'retirement.json')
    assert diag==dict(audit(),observed=diag['observed']) and read(c.STATE)==diag['verified']
    assert mat['formal_cells']==before['formal_cells'] and mat['diagnostic_trials']==before['diagnostic_trials']+[diag]
    assert not mat['diagnostic_in_formal_denominator']
    for row in series['runs'][:3]:c.archived(row,mat)
    for row in series['runs'][3:]:
        assert all(sha(Path(p))==v for p,v in row['source_sha256'].items())
        root,job,receipt,mark=c.paths(row)
        assert not any(p.exists()for p in (root,job,receipt,mark,receipt.with_suffix('.log'),Path('/tmp')/('eos-'+root.name[3:])))
    return series
def main():
    assert __debug__ and W==c.W.resolve()
    os.umask(0o077)
    with (c.OUT/'pilot-drop-section.lock').open('a')as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ExitStack()as scope:
            c.full_lock(scope)
            series=ready()
            previous=sha(c.MATRIX)
            last=read(c.STATE)
            persist(OUT/'resume.json',dict(time=stamp(),order=INITIAL,first=FIRST,sleep04=SLEEP04,previous=previous,controller=sha(Path(__file__)),guard=sha(Path('scripts/bench/verify_matched_pilot_boot.py'))))
        for i,row in enumerate(series['runs'][3:],4):
            with ExitStack()as scope:
                c.full_lock(scope)
                assert sha(c.MATRIX)==previous and read(c.STATE)==last and not list(c.qemu_pids())
                assert i==row['index'] and schedule()['runs'][i-1]==row
                assert c.select(read(c.MATRIX),row['group'])['attempted']==row['group_round']-1
                assert not any(p.exists()for p in c.paths(row))
                c.execute(row)
                last=c.review(row)
                assert last==c.archived(row,read(c.MATRIX))
                previous=last['matrix']
        assert sha(c.MATRIX)==previous
        persist(c.OUT/'completed.json',dict(order=INITIAL,supplement=FIRST,sleep04=SLEEP04,matrix=previous,rounds=20))
if __name__=='__main__':main()
