"""Audit a registered two-guest vision qualification. Never submit an already attempted job."""
from pathlib import Path
import argparse
import fcntl
import os
import time
from review_vision_qualification import audit,read,sha,WORK,QUEUE,OUT,BENCH
from audit_carry_windows import persist
from resume_vision_qualification_pair import resume


def watch(script):
    assert __debug__ and script.parent.resolve()==OUT.resolve() and script.name.endswith('-qual.py')
    pair=read(script.with_suffix('.json'))
    assert pair['formal'] is False and len(pair['runs'])==2
    first,second=pair['runs']
    assert first['side']=='independent' and second['side']=='joint'
    assert all(not row['formal'] and row['index']==first['index'] and row['revision']==first['revision']
               and row['load']=='S4' and not row['stale'] and row['controls']==['kernel']
               and row['source_sha256'][str(script)]==sha(script) for row in (first,second))
    assert (QUEUE/'jobs'/(first['directory']+'.json')).is_file()
    deadline=time.monotonic()+1800
    with script.with_suffix('.audit.lock').open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        results=[]
        for row in (first,second):
            name=row['directory']
            receipt=QUEUE/'runs'/(name+'.json')
            while not receipt.is_file():
                if time.monotonic()>deadline:
                    raise TimeoutError('No terminal receipt for '+name+'; left any live process intact')
                time.sleep(4)
            time.sleep(2)
            assert read(QUEUE/'jobs'/receipt.name)==row
            result=audit(name)
            persist(OUT/(name+'-timing-audit.json'),result)
            results.append(result)
            print(name,result["passed"],result["age_ms"],result["pressure"],
                  result.get("capture_terminal_used"),result.get("browser_progress"),flush=True)
            if row is first and not result["passed"]:
                if row.get("capture_terminal") and not result["capture_terminal_used"]:
                    raise RuntimeError("No proof of the requested fast path. Review before continuing.")
                if not (QUEUE/'jobs'/(second['directory']+'.json')).exists():
                    resume(script)
        persist(script.with_suffix('.audit.json'),dict(formal=False,paired=True,
            both_passed=all(x['passed'] for x in results),results=results))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("script",type=Path)
    watch(parser.parse_args().script)
