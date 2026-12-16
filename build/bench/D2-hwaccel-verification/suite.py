"""Run the shipped A-F entry points in order and persist a compact audit after each child."""
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import time
p=argparse.ArgumentParser()
p.add_argument("--guest",type=Path)
p.add_argument("--linux",type=Path)
p.add_argument("--tag",required=True)
p.add_argument("--scale",choices=("probe","design"),default="probe")
p.add_argument("--only",default="abcdef")
p.add_argument("--skip-kernel-gate",action="store_true")
args=p.parse_args()
assert bool(args.guest) != bool(args.linux)
dest=Path("build/bench")/args.tag
dest.mkdir(exist_ok=False,parents=True)
if args.guest:
    cfg=json.loads((args.guest/"continue-run.json").read_text())
    studio="http://127.0.0.1:"+str(cfg["port"])
    runtime="http://127.0.0.1:8036"
    group="starry"
    password=args.guest/"admin-password"
else:
    studio="http://127.0.0.1:19300"
    runtime="http://127.0.0.1:19336"
    group="linux"
    password=args.linux/"admin-password"
common=["--target",group,"--stage-tag",args.tag,"--studio-url",studio,"--runtime-url",runtime,
        "--password-file",str(password),"--exec-timeout","600","--ready-timeout","650"]
full=args.scale=="design"
def audit(letter,j):
    if letter=="a":
        return {k:{"atomic_ok_total":[sum(c["ok_count"] for c in v["cases"].values()),sum(c["iters"] for c in v["cases"].values())],"nav_ok":j["s2_skill_nav"][k]["ok_count"]} for k,v in j["s1_abilities"].items()}
    if letter=="b":
        return {k:[{n:r.get(n) for n in ["gc_stage","success","wct_s","place_error_mm","lift_height_mm","carry_hold_stable","end_grippers_released"]} for r in v["rounds"]] for k,v in j["loads"].items()}
    if letter=="c":
        return {"vision_ok":j["vision_pipeline"]["ok_count"],"gates":{k:{n:v.get(n) for n in ["status","sar","aborted_count","trials"]} for k,v in j["freshness_gate"].items()}}
    if letter=="d":
        return {k:{"success":v["ok_calls"],"total":v["total_calls"],"on_time":v["total_calls"]-v["deadline_misses"]} for k,v in j["platform"].items()}
    if letter=="e":
        return {k:[{n:r.get(n) for n in ["nav_ok","nav_error_mm","set_opening_ok","move_posture_ok","rms_jerk_mps3"]} for r in v["rounds"]] for k,v in j["loads"].items()}
    s=j["f1_safe_stop"];return dict(stop_motion=s.get("motion_started_before_stop"),stop_distance_mm=s.get("stopping_distance_mm"),stop_ack_ms=s.get("stop_ack_ms"),**j["summary"])
cases={"a":["--iters",30 if full else 1,"--s2-iters",10 if full else 1,"--load","both"],
       "b":["--rounds",10 if full else 1,"--load","both"],
       "c":["--iters",10 if full else 1,"--stall-trials",10 if full else 1,"--gate-mode","all" if args.guest and not args.skip_kernel_gate and cfg["expect_embodied"] else "both"],
       "d":["--mode","platform","--via","pilot","--iters",30 if full else 1,"--load","both"],
       "e":["--rounds",10 if full else 1,"--load","both"],"f":[]}
if args.guest and cfg.get("navigation_stop_sha256") and "f" in args.only:
    # Verify the changed stop branch on its first physical trial before spending time on other cases.
    probe=dest/"stop-patch-probe"
    with (dest/"stop-patch-probe.log").open("x") as log:
        result=subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("stop_trials.py")),str(probe),"--guest",str(args.guest),"--rounds","1"],stdout=log,stderr=subprocess.STDOUT)
    if (probe/"result.json").is_file():
        subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("hold_metrics.py")),str(probe)],check=True)
    else:print("stop probe did not finish",result.returncode,flush=True)
for letter in args.only:
    entry=next(Path("scripts/bench").glob(f"exp_{letter}_*.py"))
    out=dest/f"exp_{letter}"
    command=[sys.executable,"-Bu",str(entry),*common,*map(str,cases[letter])]
    start=time.monotonic(); receipt={"command":command,"start":dt.datetime.now().astimezone().isoformat()}
    print(f"START {entry}",flush=True)
    with (dest/(letter+".log")).open("x") as log:
        ret=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    receipt.update(exit_code=ret.returncode,seconds=time.monotonic()-start)
    path=out/"result.json"
    if path.is_file():
        receipt["metrics"]=audit(letter,json.loads(path.read_text()))
    else: receipt["error"]="no result.json"
    (dest/(letter+"-audit.json")).write_text(json.dumps(receipt,indent=2))
    print("END",letter,json.dumps(receipt.get("metrics",receipt.get("error"))),flush=True)
    if ret.returncode:
        print("Diagnostic log:",dest/(letter+".log"),flush=True)
