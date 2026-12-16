"""Finite local execution of the registered E rounds. No timer, retries or resubmission."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if not __debug__:
    raise RuntimeError("Assertions required")
os.umask(0o077)
w=Path(__file__).resolve().parent
os.chdir(w.parents[2])
sys.path.insert(0,str(Path("scripts/bench").resolve()))
import run_formal_motion as fm
from run_formal_motion import read,sha,stamp
from match_cohort_rounds import save
from audit_carry_windows import persist

folder=fm.ROOT
order=w/"matched-motion-formal-order.json"
state=w/"motion-section-state.json"
review=w/"review_matched_motion_timing_v1.py"
program=Path("scripts/bench/run_formal_motion.py")
assert len(sys.argv)==3
start,end=map(int,sys.argv[1:])
assert 47<=start<=end<=80 and (end==60 or (start>=61 and end==80))
assert sha(order)==read(folder/"registered.json")["order"]
runs=read(order)["runs"]
assert len(runs)==80
lock=(w/"motion-section.lock").open("a")
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
assert sha(review)=="d25ea84aef833ab05e8e9f0ab2accbb9f105f88fca1f9f2abe944aeed1eddc69"
assert sha(w/"review_matched_motion_v1.py")=="7a6a2f4a4fb68ff968df108a95e275a7ca2dbb014e61a32d74def227dc1a6c88"
def status(phase):
    save(state,dict(pid=os.getpid(),index=i,first=start,last=end,directory=nm,phase=phase,updated=stamp(),reviewed=last))
last=start-1
for i in range(start,end+1):
    task=runs[i-1]
    nm=task["directory"]
    try:
        assert task["index"]==i and task["formal"] and task["design"]=="E" and task["load"]==("idle" if i<=60 else "S4")
        prev=read(folder/("after-%02d.json"%(i-1)))
        assert prev==read(fm.STATE)==read(folder/("review-status-%02d.json"%(i-1)))["latest"]
        assert prev["phase"]=="verified" and prev["next_index"]==i
        assert not list(fm.qemu_pids()) and not (fm.Q/"priority.active").exists()
        assert not any(x.exists()for x in (fm.BENCH/nm,fm.Q/"jobs"/(nm+".json"),fm.Q/"runs"/(nm+".json"),Path("/tmp")/("eos-"+nm[3:])))
        assert sha(order)==read(folder/"registered.json")["order"]
        assert all(sha(Path(k))==v for k,v in task["source_sha256"].items())
        with (folder/(nm+"-supervisor.log")).open("x")as output:
            status("running")
            subprocess.run([sys.executable,"-Bu",str(program),"--run",str(i)],stdout=output,stderr=subprocess.STDOUT,check=True)
            status("reviewing")
            current=read(folder/("after-%02d.json"%i))
            assert current==read(fm.STATE) and current["phase"]=="verified" and current["passed"]
            assert read(fm.Q/"jobs"/(nm+".json"))==task and read(fm.Q/"runs"/(nm+".json"))["returncode"]==0
            rec=read(folder/(nm+"-reviewed.json"))
            assert rec["verified"] and rec["physical"]["confirmed"] and rec["execution"] and len(set(rec["debug_ids"]))==2
            assert rec["periods"]["matched"] and rec["periods"]["io"]["verified"]
            assert rec["periods"]["jobs"]==(rec["periods"]["samples"] if task["side"]=="joint" else 0)
            if i>60:
                p=rec["pressure"]
                assert len(p["inside"])==3 and p["duration"]>0 and p["planned"]>0 and p["browser"]["streamBytes"]>0
            subprocess.run([sys.executable,"-B",str(review),str(i),"--write"],stdout=output,stderr=subprocess.STDOUT,check=True)
            assert read(folder/("review-status-%02d.json"%i))["latest"]==current
            assert read(folder/("delay-%02d.json"%i))["execution"]==rec["execution"] and not list(fm.qemu_pids())
            last=i
            status("complete" if i==end else "reviewed")
    except BaseException:
        status("needs_review")
        raise
