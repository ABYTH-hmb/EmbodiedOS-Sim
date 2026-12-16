"""Keep the initial F1 schedule immutable. Only slot 08 has a confirmed power interruption."""
import os,sys,fcntl,json,hashlib
from contextlib import ExitStack
from pathlib import Path
from retire_loaded_stop_sleep_08 import ROOT,DIAG,MANIFEST,audit
from resume_loaded_stop_v11 import W,PROTOCOL_SHA,sha,persist,stamp,read,archived,c
SEAL='1a7e0830c2cecfeeb3e143e9b22b5df80269dfe65be22e15a7be7c329a6eee66'
def schedule():
    assert sha(c.ORDER)==PROTOCOL_SHA==read(c.OUT/'registration.json')['order']
    assert sha(ROOT/'registration.json')==SEAL
    reg=read(ROOT/'registration.json')
    assert sha(MANIFEST)==reg['manifest'] and sha(DIAG)==reg['diagnostic']
    series=read(c.ORDER)
    assert len(series['runs'])==20 and len(series['qualification'])==2
    runs=series['runs']
    assert read(DIAG)['registration']==runs[7]
    runs[7]=read(MANIFEST)
    assert runs[7]['index']==8 and runs[7]['attempt']==2 and runs[7]['directory']==read(DIAG)['replacement']
    assert all(sha(Path(p))==v for p,v in runs[7]['source_sha256'].items())
    assert all(i==v['index'] and v['formal'] for i,v in enumerate(runs,1))
    return series

def ready(n,receipt):
    series=schedule()
    runs=series['runs']
    mat=read(c.MATRIX)
    c.checks(W,mat)
    assert not list(c.qemu_pids()) and not (c.OUT/'completed.json').exists()
    assert {archived(row,mat)['group'] for row in series['qualification']}=={'Opt2','Opt1+Opt2'}
    for row in runs[:n]:
        prev=archived(row,mat)
    assert sum(c.select(mat,g)['attempted']for g in ('Opt2','Opt1+Opt2'))==n
    assert read(DIAG) in mat['diagnostic_trials'] and not mat['diagnostic_in_formal_denominator']
    if n==7:
        assert receipt==SEAL and prev['passed'] and prev['matrix']==hashlib.sha256((json.dumps(read(ROOT/'before.json'),ensure_ascii=False,indent=2)+'\n').encode()).hexdigest()
        before=read(ROOT/'before.json')
        assert mat['formal_cells']==before['formal_cells'] and mat['diagnostic_trials']==before['diagnostic_trials']+[read(DIAG)]
        check=audit()
        assert dict(check,observed=read(DIAG)['observed'])==read(DIAG)
        entry=check['verified']
        assert read(c.STATE)==entry
        digest=read(ROOT/'registration.json')['matrix']
        log=ROOT/'resume.json'
    else:
        assert 8<=n<=20
        note=c.OUT/('reconciled-formal-%02d.json'%n)
        assert sha(note)==receipt and read(note)['continue_from']==n+1
        entry=prev
        assert entry==read(c.STATE)==read(note)['verified'] and not entry['passed']
        digest=entry['matrix']
        log=c.OUT/('resume-after-%02d.json'%n)
    assert not log.exists() and digest==sha(c.MATRIX)==read(W/'formal-coverage-audit.json')['matrix_sha256']
    for row in runs[n:]:
        root,job,rcpt,mark=c.paths(row)
        assert not any(p.exists()for p in (root,job,rcpt,mark,rcpt.with_suffix('.log'),Path('/tmp')/('eos-'+root.name[3:])))
    return runs,entry,digest,log

def main(n,receipt):
    os.umask(0o077)
    assert __debug__ and W==c.W.resolve()
    with (W/'loaded-stop-section.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ExitStack()as scope:
            c.full_lock(scope)
            runs,entry,digest,log=ready(n,receipt)
            persist(log,dict(time=stamp(),matrix=digest,order=PROTOCOL_SHA,supplement=SEAL,controller=sha(Path(__file__)),review=receipt,next_index=n+1,remaining=len(runs)-n))
        for i,row in enumerate(runs[n:],n+1):
            with ExitStack()as scope:
                c.full_lock(scope)
                assert sha(c.MATRIX)==digest and sha(c.ORDER)==PROTOCOL_SHA and read(c.STATE)==entry
                assert row==schedule()['runs'][i-1]
                assert c.select(read(c.MATRIX),row['group'])['attempted']==row['group_round']-1
                assert not list(c.qemu_pids()) and not any(p.exists() for p in c.paths(row))
                c.execute(row)
                entry=c.review(row)
                if not entry['passed'] or not entry['paired']:
                    raise RuntimeError('Stop at new finding and audit before any further trial '+row['directory'])
                assert entry==archived(row,read(c.MATRIX))
                digest=entry['matrix']
        assert sha(c.MATRIX)==digest
        persist(c.OUT/'completed.json',dict(order=PROTOCOL_SHA,supplement=SEAL,matrix=digest,rounds=20))
if __name__=='__main__':
    main(int(sys.argv[1]),sys.argv[2])
