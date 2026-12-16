"""Resume unattempted indices 14-20 after a verified upstream failure. Never resend 13."""
import sys,os,fcntl,hashlib,json
from contextlib import ExitStack
from pathlib import Path
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
from verify_matched_pilot_boot import schedule,INITIAL,FIRST,SLEEP04
import run_matched_pilot_drop_v1 as c
from run_formal_motion import read,sha,persist,stamp
from audit_pilotdrop_fail_13 import OUT,archived as failed_archive,PRIOR
def ready():
    assert not list(c.qemu_pids()) and not (OUT/'resume.json').exists() and not (c.OUT/'completed.json').exists()
    series=schedule()
    mat=read(c.MATRIX)
    c.checks(W,mat)
    assert sha(c.MATRIX)==read(W/'formal-coverage-audit.json')['matrix_sha256']=='10788ee6a85806ba5c14b10ffa435618fa1d3df7bb8cafb4000d218c833e298a'
    before=read(OUT/'before.json')
    assert hashlib.sha256((json.dumps(before,ensure_ascii=False,indent=2)+'\n').encode()).hexdigest()==PRIOR
    assert not mat['diagnostic_in_formal_denominator']
    for row in series['runs'][:12]:c.archived(row,mat)
    checked=failed_archive(series['runs'][12],mat)
    assert checked==read(c.STATE) and checked['matrix']==sha(c.MATRIX)
    assert checked['audit']==sha(W/'audit_pilotdrop_fail_13.py')=='ea9789d88b18b469568fb770509aff9d955fa41a2b54bcc325f28b5fa0964a73'
    assert len(series['runs'])==20
    for row in series['runs'][13:]:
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
        for i,row in enumerate(series['runs'][13:],14):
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
        persist(c.OUT/'completed.json',dict(order=INITIAL,supplement=FIRST,sleep04=SLEEP04,matrix=previous,rounds=20,failed=[13],injected=19))
if __name__=='__main__':main()
