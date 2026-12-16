"""Measure the original benchmark's four busy workers on a single StarryOS vCPU."""
import json
import multiprocessing
import os
import sys
import threading
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

# The host inserts the exact _cpu_hog function from scripts/bench/common.py here.
# ORIGINAL_CPU_HOG


def burn(index, stop, out):
    class Observe:
        def __init__(self):
            self.seen=0
            self.next_ns=0
        def sample(self, wall, final):
            out.send(dict(worker=index,pid=os.getpid(),tid=threading.get_native_id(),batches=self.seen,
                          wall_ns=wall,cpu_ns=time.thread_time_ns(),final=final))
        def is_set(self):
            wall=time.monotonic_ns()
            if wall>=self.next_ns:
                self.sample(wall,False)
                self.next_ns=wall+400_000_000
            if stop.is_set():
                return True
            self.seen+=1
            return False
    period=Observe()
    try:
        _cpu_hog(period)
        period.sample(time.monotonic_ns(),True)
    finally:
        out.close()


def main(url):
    net=build_opener(ProxyHandler({}))
    def report(phase,**data):
        sample=dict(phase=phase,pid=os.getpid(),guest_ns=time.monotonic_ns(),**data)
        with net.open(url+"?"+urlencode({"sample":json.dumps(sample,separators=(",",":"))}),timeout=10) as resp:
            return resp.read().strip()
    ctx=multiprocessing.get_context("fork")
    stop=ctx.Event()
    workers=[]
    receivers=[]
    latest={}
    initial={}
    try:
        for index in range(4):
            inp,out=ctx.Pipe(duplex=False)
            proc=ctx.Process(target=burn,args=(index,stop,out),daemon=True)
            proc.start()
            out.close()
            workers.append(proc)
            receivers.append(inp)
        def drain():
            for index,conn in enumerate(receivers):
                while conn.poll():
                    try:
                        row=conn.recv()
                    except EOFError:
                        break
                    initial.setdefault(index,row)
                    latest[index]=row
        while True:
            drain()
            if any(p.exitcode is not None for p in workers):
                raise RuntimeError("CPU worker exited during the foreground interval")
            if report("working",initial=list(initial.values()),workers=list(latest.values()))==b"stop":
                break
            time.sleep(.35)
        stop.set()
        for proc in workers:
            proc.join(6)
        drain()
        drained=all(p.exitcode==0 for p in workers) and len(latest)==4 and all(r["final"] for r in latest.values())
        report("released" if drained else "error",workers=list(latest.values()),joined=drained)
    except Exception as error:
        report("error",error=type(error).__name__,detail=str(error)[:180])
    finally:
        stop.set()
        for proc in workers:
            proc.join(3)
            if proc.is_alive():
                proc.terminate()
                proc.join(3)
        for conn in receivers:
            conn.close()


if __name__=="__main__":
    main(sys.argv[1])
