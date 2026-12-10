"""Advance only after collecting the current instance's terminal records."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import time
import os
import socket
from urllib.request import build_opener, ProxyHandler
os.umask(0o077)
root=Path.cwd()
work=Path("build/bench/D2-hwaccel-verification")
helpers=Path("build/bench/D2-S3-ik-diagnostics-20261209")
cred = Path(os.environ.get("DEEPSEEK_API_KEY_FILE") or (Path.home() / ".config/embodied-sim/deepseek-key"))
prompt="把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果"
def call(*words):
    print(datetime.datetime.now().astimezone().isoformat(),str(words[0]),"starting",flush=True)
    subprocess.run([sys.executable,"-Bu",*map(str,words)],check=True)
def wait_path(path,seconds):
    limit=time.monotonic()+seconds
    while time.monotonic()<limit:
        if path.is_file():return
        time.sleep(4)
    raise RuntimeError(f"Missing result {path}")
def wait_suite(tag):
    wait_path(Path("build/bench")/tag/"f-audit.json",4500)
def release(guest):
    cfg=json.loads((guest/"continue-run.json").read_text())
    out=Path("build/bench")/cfg["stage"]/"exp_a"
    call(helpers/"close_starry_live.py",guest,out)
def owned_boot(guest):
    cfg=json.loads((guest/"continue-run.json").read_text())
    out=Path("build/bench")/cfg["stage"]/"exp_a"
    log_path=work/(cfg["stage"]+"-outer.log")
    counter=1
    while log_path.exists():
        counter+=1
        log_path=work/(cfg["stage"]+f"-outer-{counter}.log")
    with log_path.open("x") as log:
        proc=subprocess.Popen([sys.executable,"-Bu",str(work/"run_live.py"),str(guest),"--credential-file",str(cred),"--review-seconds","86400"],
                         env=dict(os.environ,EMBODIED_QEMU_ACCEL="kvm"),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        limit=time.monotonic()+300
        while not (out/"boot-evidence.json").is_file():
            if proc.poll() is not None:raise RuntimeError(f"Boot failed {proc.returncode}, see outer log")
            if time.monotonic()>limit:raise RuntimeError("Boot evidence timed out")
            time.sleep(2)
        with (work/(cfg["stage"]+"-observer.log")).open("x") as obs_log:
            observer=subprocess.Popen([sys.executable,"-Bu",str(helpers/"attach_s3_observer.py"),str(guest),str(out)],stdout=obs_log,stderr=subprocess.STDOUT)
            call(work/"collect.py",guest)
            observer.wait(timeout=120)
        return proc,json.loads((out/"audit.json").read_text())
def live(guest,tag,rounds):
    call(work/"chain.py","--guest",guest,"--tag",tag,"--prompt",prompt,"--rounds",rounds,"--credential-file",cred)
def suite(guest,tag):
    call(work/"suite.py","--guest",guest,"--tag",tag)
if __name__=="__main__":
    old=Path("/tmp/eos-kw-opt1-24-r1")
    wait_suite("D2-opt1-KVM-waypoint24-suite-r1")
    # The precise release prompt is also evaluated without adding entity identifiers.
    wait_path(Path("build/bench/D2-opt1-KVM-direct-30/result.json"),1250)
    live(old,"D2-opt1-KVM-design-short",5)
    release(old)
    time.sleep(3)
    guest=Path("/tmp/eos-kw-fair-3-r1")
    proc,record=owned_boot(guest)
    print("Fair baseline:",record,flush=True)
    if record["status"]!="completed":
        sys.exit("Fair workflow needs investigation")
    suite(guest,"D2-fair-KVM-waypoint3-suite-r1")
    call(work/"guest_framework.py",guest,"build/bench/D2-fair-KVM-direct-30","--iters","30")
    live(guest,"D2-fair-KVM-design-short",5)
    release(guest)
    proc.wait(timeout=35)
