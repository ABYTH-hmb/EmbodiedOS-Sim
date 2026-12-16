"""Continue with verified project ownership across the fault-test scene replacement."""
import os
import time
from pathlib import Path
import json
from advance import call, owned_boot, live, suite, work, wait_path
def active_coordinator():
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if b"build/bench/D2-hwaccel-verification/advance.py" in (proc/"cmdline").read_bytes().split(b"\0"):
                return True
        except FileNotFoundError:pass
    return False
while active_coordinator():time.sleep(5)
old=Path("/tmp/eos-kw-opt1-24-r1")
if not Path("build/bench/D2-opt1-KVM-waypoint24-r1/exp_a/scene-release.json").is_file():
    call(work/"stop_trials.py","build/bench/D2-opt1-stop-10","--guest",old)
    call(work/"release.py",old)
guest=Path("/tmp/eos-kw-fair-3-r1")
d=Path("build/bench/D2-fair-KVM-waypoint3-r1/exp_a")
if not (d/"scene-release.json").is_file():
    proc,record=owned_boot(guest)
    print("Fair",record,flush=True)
    if record["status"]!="completed":raise RuntimeError("Inspect failed Fair natural language run")
    suite(guest,"D2-fair-KVM-waypoint3-suite-r1")
    call(work/"guest_framework.py",guest,"build/bench/D2-fair-KVM-direct-30","--iters","30")
    call(work/"stop_trials.py","build/bench/D2-fair-stop-10","--guest",guest)
    live(guest,"D2-fair-KVM-design-short",5)
    call(work/"release.py",guest)
    proc.wait(timeout=35)
