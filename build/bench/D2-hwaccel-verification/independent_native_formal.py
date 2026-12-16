"""Repeat the previously rejected formal block on a new stock database before returning the matrix to its owner."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

work=Path(__file__).parent
root=Path("/tmp/eos-linux014-qualified/recovery-install-1")
receipt=json.loads((work/"Linux-guarded-formal-boundary.json").read_text())
pid=receipt["pid"]
proc=Path("/proc")/str(pid)
def owned_and_stopped():
    assert (proc/"stat").read_text().split()[2:4]==["T",str(receipt["parent"])]
    assert (proc/"stat").read_text().split()[21]==receipt["proc_start_tick"]
    assert b"build/bench/D2-hwaccel-verification/design_suite.py" in (proc/"cmdline").read_bytes().split(b"\0")
    assert all((Path("/proc")/c/"stat").read_text().split()[2]=="Z" for c in (proc/"task"/str(pid)/"children").read_text().split())
owned_and_stopped()
bench=Path("build/bench")
prior=bench/"L0-formal"
rejected=bench/"L0-formal-guarded-entry-r1"
if not rejected.exists():
    assert "ROBOT_BUSY" in (prior/"exp_a/driver-1.log").read_text()
    prior.rename(rejected)
bound=json.loads((bench/"L0-design-short/round-05/installation-boundary.json").read_text())
assert bound["new_platform_verified"]
from matrix import run_log, phase
env=dict(os.environ,EOS_BENCH_STOCK_ROOT=str(root))
run_log("Linux-independent-formal",work/"design_suite.py","--linux",root,"--tag","L0-formal","--only","acdefb",env=env)
owned_and_stopped()
phase("Linux-independent-formal-return-to-pairs")
os.kill(pid,signal.SIGTERM)
os.kill(pid,signal.SIGCONT)
