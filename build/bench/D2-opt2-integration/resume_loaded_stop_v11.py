"""Resume the unchanged qualified v11 stop batch after a measured miss.
No new registrations, retries, threshold changes, or pass overrides.
"""
import sys,os,fcntl
from pathlib import Path
from contextlib import ExitStack
W=Path(__file__).resolve().parent
sys.path[:0]=[str(W.parents[2]/'scripts/bench'),str(W.parent/'D2-hwaccel-verification')]
import run_matched_loaded_stop_v11 as c
from audit_loaded_stop_preparation_v11 import audit, FAIL
from run_formal_motion import sha,read,persist,stamp
PROTOCOL_SHA='b416ed354f4adb6bf5177ae4058c04771a6fe71357743a7e44c681e3bb1a682b'


def archived(row,mat):
    root,job,receipt,mark=c.paths(row)
    entry=read(mark)
    assert entry['phase']=='verified' and entry['directory']==root.name and entry['formal']==row['formal']
    assert read(job)==row and entry['receipt']==sha(receipt)
    assert sha(root/'result.json')==entry['result']
    proof=c.OUT/(root.name+'-reviewed.json')
    assert entry['review']==sha(proof) and read(proof)['paired']==entry['paired']
    assert read(proof)['measurement']==sha(root/'measurement.json')
    assert all(sha(root/p)==v for p,v in read(proof)['files'].items())
    assert entry['paired'] or (entry.get('classification')==FAIL and row['formal'] and not entry['passed'])
    release=root/'exp_a/scene-release.json'
    assert read(proof)['release']==sha(release) and read(release)['scene_released'] and read(release)['guest_released']
    assert read(root/'result.json')['passed']==entry['passed']
    if row['formal']:
        assert read(root/'result.json')==c.select(mat,row['group'])['trials'][row['group_round']-1]
        if not entry['passed']:
            note=c.OUT/('reconciled-formal-%02d.json'%row['index'])
            rec=read(note)
            assert rec['order']==PROTOCOL_SHA and rec['verified']==entry
            assert rec['preserve_failure'] and not rec['reissue']
            assert rec['evidence']==read(proof)['evidence'] and rec['release']==sha(release)
            if rec['classification']==FAIL:
                assert not entry['paired'] and not entry['injected'] and entry['stop_mm'] is None
                assert read(root/'result.json')['classification']==entry['classification']==FAIL
                assert audit(row)==rec['evidence']
            else:
                assert rec['classification']=='valid_formal_distance_failure' and entry['paired']
                ev=c.inspect_physical(root,read(root/'measurement.json'))
                assert ev['request_to_settle_mm']==entry['stop_mm']>=5 and ev['hold_mm']<5
                assert [k for k,v in entry['checks'].items()if not v]==['request_limit']
    else:
        assert entry['passed']
    return entry


def main():
    assert __debug__ and W==c.W.resolve() and len(sys.argv)==3
    os.umask(0o077)
    n=int(sys.argv[1])
    assert 1<=n<=20
    note=c.OUT/('reconciled-formal-%02d.json'%n)
    assert sha(note)==sys.argv[2] and read(note)['continue_from']==n+1
    assert sha(c.ORDER)==read(c.OUT/'registration.json')['order']==PROTOCOL_SHA
    series=read(c.ORDER)
    runs=series['runs']
    assert len(runs)==20 and len(series['qualification'])==2
    assert not (c.OUT/'completed.json').exists()
    with (W/'loaded-stop-section.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ExitStack()as lock:
            c.full_lock(lock)
            mat=read(c.MATRIX)
            c.checks(W,mat)
            assert not list(c.qemu_pids())
            assert {archived(r,mat)['group'] for r in series['qualification']}=={'Opt2','Opt1+Opt2'}
            for row in runs[:n]:
                entry=archived(row,mat)
            assert entry==read(c.STATE)==read(note)['verified'] and not entry['passed']
            prev=entry['matrix']
            assert prev==sha(c.MATRIX)==read(W/'formal-coverage-audit.json')['matrix_sha256']
            assert sum(c.select(mat,g)['attempted']for g in ('Opt2','Opt1+Opt2'))==n
            for r in runs[n:]:
                root,job,receipt,mark=c.paths(r)
                assert not any(p.exists() for p in (root,job,receipt,mark,receipt.with_suffix('.log'),Path('/tmp')/('eos-'+root.name[3:])))
            persist(c.OUT/('resume-after-%02d.json'%n),dict(time=stamp(),matrix=prev,order=PROTOCOL_SHA,controller=sha(Path(__file__)),review=sha(note),next_index=n+1,remaining=len(runs)-n))
        for i,row in enumerate(runs[n:],start=n+1):
            with ExitStack()as lock:
                c.full_lock(lock)
                assert sha(c.MATRIX)==prev and sha(c.ORDER)==PROTOCOL_SHA
                assert read(c.STATE)==entry and row['index']==i and row['formal']
                assert c.select(read(c.MATRIX),row['group'])['attempted']==row['group_round']-1
                assert not list(c.qemu_pids()) and not any(p.exists() for p in c.paths(row))
                c.execute(row)
                entry=c.review(row)
                if not entry['passed'] or not entry['paired']:
                    raise RuntimeError('Stop at new finding and audit before any further trial '+row['directory'])
                assert entry==archived(row,read(c.MATRIX))
                prev=entry['matrix']
        assert sha(c.MATRIX)==prev
        persist(c.OUT/'completed.json',dict(order=PROTOCOL_SHA,matrix=prev,rounds=20))

if __name__=='__main__':
    main()
