import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
os.umask(0o077)
work=Path("build/bench/D2-hwaccel-verification")
base=Path("/tmp/eos-kvm-comparison-l0")
tag="L0-KVM-comparison-suite-r1"
cred = Path(os.environ.get("DEEPSEEK_API_KEY_FILE") or (Path.home() / ".config/embodied-sim/deepseek-key"))
fair=Path("build/bench/D2-fair-KVM-waypoint3-r1/exp_a/scene-release.json")
while not fair.is_file():time.sleep(10)
assert json.loads(fair.read_text())['guest_released']
def call(*words,env=None):
    subprocess.run([sys.executable,"-Bu",*map(str,words)],env=env,check=True)
call("scripts/bench/start_l0_isolated.py","--root",base)
try:
    # Run the same detailed, revision-locked natural-language request used by the guests.
    tag_live="L0-KVM-comparison-S3"
    call("scripts/bench/exp_a_latency.py","--target","linux","--stage-tag",tag_live,"--studio-url","http://127.0.0.1:18300",
         "--runtime-url","http://127.0.0.1:18336","--password-file",base/"admin-password","--mode","live-ai","--ready-timeout","600",
         env=dict(os.environ,DEEPSEEK_API_KEY=cred.read_text().strip()))
    call(work/"suite.py","--linux",base,"--tag",tag)
    call(work/"chain.py","--linux",base,"--tag","L0-design-short","--prompt","把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果",
         "--rounds",5,"--credential-file",cred)
finally:
    sys.path.insert(0,"scripts/bench")
    import common
    client=common.SemanticClient("http://127.0.0.1:18300","http://127.0.0.1:18336","admin",(base/"admin-password").read_text().strip(),target="linux")
    client.login();client.api("DELETE","/api/v1/settings/keys/deepseek",expected=(200,204,404))
    call("scripts/bench/stop_l0_isolated.py","--root",base)
