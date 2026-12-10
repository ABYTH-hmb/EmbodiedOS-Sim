"""Observe the stock single-wrist return under verified same-OS background work."""
from pathlib import Path
import json
import subprocess
import sys

WORK=Path(__file__).parent
BENCH=Path("build/bench")


def run(guest, directory, tag):
    data=BENCH/tag/"exp_e_single_wrist_s4"
    if (data/"result.json").is_file():
        return
    cfg=json.loads((guest/"continue-run.json").read_text()) if guest else {}
    target="starry" if guest else "linux"
    port=cfg["port"] if guest else 19300
    runtime=cfg.get("physics_port",8036) if guest else 19336
    load_dir=data.with_name(data.name+"-background")
    with (WORK/(tag+"-single-wrist.log")).open("x") as log:
        command=[sys.executable,"-Bu",str(WORK/"with_load.py"),"--guest" if guest else "--linux",str(directory),
                 "--out",str(load_dir),"--",sys.executable,"-Bu","scripts/bench/measure_posture_joint.py",
                 "--target",target,"--stage-tag",tag,"--studio-url",f"http://127.0.0.1:{port}",
                 "--runtime-url",f"http://127.0.0.1:{runtime}","--password-file",str(directory/"admin-password"),
                 "--out-dir",str(data),"--rounds","30","--ready-timeout","650","--ability-timeout","180"]
        ret=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    print("Single-wrist return",tag,"driver exit",ret.returncode,flush=True)
