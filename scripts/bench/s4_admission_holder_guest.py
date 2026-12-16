"""Hold the native accelerator's 32 queue entries in a post-workflow diagnostic."""
import ctypes as ct
import errno
import json
import os
import sys
import time
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

from r1pro_abilities.managed_accel import Status, check, library


def main(endpoint):
    lib=library()
    opener=build_opener(ProxyHandler({}))

    def report(phase, **fields):
        row=dict(phase=phase,pid=os.getpid(),guest_ns=time.monotonic_ns(),**fields)
        url=endpoint+"?"+urlencode({"sample":json.dumps(row,separators=(",",":"))})
        with opener.open(url,timeout=8) as response:
            return response.read().strip()

    jobs=[]
    closed=[]
    rejected=False
    error=None
    try:
        for _ in range(33):
            job=ct.c_uint64()
            try:
                check(lib.emb_acc_worker_submit(3,60_000_000_000,ct.byref(job)))
            except OSError as exc:
                if exc.errno!=errno.EDQUOT or job.value:
                    raise
                rejected=True
                break
            jobs.append(job.value)
        if len(set(jobs))!=32 or not rejected:
            raise RuntimeError("Expected exactly the 32 kernel queue entries")
        deadline=time.monotonic()+25
        while report("holding",slots=len(jobs),admission_errno=errno.EDQUOT)!=b"stop":
            if time.monotonic()>=deadline:
                raise TimeoutError("Queue control hold expired")
            time.sleep(.10)
    except Exception as exc:
        error=type(exc).__name__
    finally:
        for job in reversed(jobs):
            status=Status()
            try:
                check(lib.emb_acc_query(job,ct.byref(status)))
                initial=status.state
                if initial==1:
                    check(lib.emb_acc_cancel(job))
                elif initial==2:
                    check(lib.emb_acc_worker_finish(job,0))
                check(lib.emb_acc_query(job,ct.byref(status)))
                terminal=status.state
                check(lib.emb_acc_reap(job))
                closed.append(dict(job=job,initial=initial,terminal=terminal,reaped=True))
            except OSError as exc:
                closed.append(dict(job=job,errno=exc.errno,reaped=False))
                error=type(exc).__name__
        report("error" if error else "released",slots=len(jobs),admission_errno=errno.EDQUOT if rejected else None,
               closed=closed,error=error)


if __name__=="__main__":
    main(sys.argv[1])
