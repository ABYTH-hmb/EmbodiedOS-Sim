"""Read-only result check plus safe continuation of an already registered matched pair."""
import argparse
from pathlib import Path
from contextlib import ExitStack
import fcntl
import os
import subprocess
import sys
from review_vision_qualification import audit, read, sha, WORK, QUEUE, BENCH, OUT
from run_formal_motion import full_lock, qemu_pids
from audit_carry_windows import persist

def resume(script):
    assert __debug__ and script.parent.resolve() == OUT.resolve()
    entries = read(script.with_suffix('.json'))['runs']
    first,second=entries
    assert first["side"]=="independent" and second["side"]=="joint"
    assert all(not x["formal"] and x["revision"]==first["revision"] and x["index"]==first["index"] for x in entries)
    with ExitStack() as stack:
        lock=stack.enter_context((WORK/'vision-section.lock').open('a'))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        full_lock(stack)
        assert not list(qemu_pids())
        assert all(sha(Path(f))==h for x in entries for f,h in x["source_sha256"].items())
        nm=first['directory']
        assert read(QUEUE/'jobs'/(nm+'.json'))==first
        assert read(WORK/'matched-vision-state.json')==read(QUEUE/'runs'/(nm+'.json'))
        proof=audit(nm)
        assert not proof['passed'] and proof['verified']
        assert proof['outcome'] in ('failed','succeeded')
        assert proof['rejects']==1 or not proof['pressure']
        persist(OUT/(nm+'-timing-audit.json'),proof)
        print(nm,proof['age_ms'],proof['pressure'],proof['http_reuse'],flush=True)
        nm=second["directory"]
        assert not any(p.exists() for p in (QUEUE/'jobs'/(nm+'.json'),QUEUE/'runs'/(nm+'.json'),QUEUE/'runs'/(nm+'.log'),BENCH/nm,Path('/tmp/eos-'+nm[3:])))
        continuation=script.with_name(script.stem+'-joint.py')
        with continuation.open('xb') as out:out.write(script.read_bytes())
        assert sha(continuation)==sha(script)
        persist(continuation.with_suffix('.json'),dict(runs=[second],formal=False,source=sha(script.with_suffix('.json'))))
    with continuation.with_suffix('.log').open('x')as log:
        p=subprocess.Popen([sys.executable,'-Bu',str(continuation)],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print('launched',nm,p.pid)

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('script',type=Path)
    resume(parser.parse_args().script)
