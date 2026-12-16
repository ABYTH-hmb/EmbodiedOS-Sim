"""Repeat the repository scenarios in separate receipt directories; existing files remain immutable."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import json
import time
p=argparse.ArgumentParser();p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path);p.add_argument("--tag",required=True);p.add_argument("--only",default="aceb");a=p.parse_args()
dest=Path("build/bench")/a.tag;dest.mkdir(exist_ok=True,parents=True)
sys.path.insert(0,"scripts/bench")
import common
if a.guest:
    cfg=json.loads((a.guest/"continue-run.json").read_text());group="starry";url="http://127.0.0.1:"+str(cfg["port"]);rt="http://127.0.0.1:8036";ps=a.guest/"admin-password"
else:group="linux";url="http://127.0.0.1:19300";rt="http://127.0.0.1:19336";ps=a.linux/"admin-password"
args=["--target",group,"--stage-tag",a.tag,"--studio-url",url,"--runtime-url",rt,"--password-file",str(ps),"--ready-timeout","650","--exec-timeout","600"]
opt, directory = ("--guest", a.guest) if a.guest else ("--linux", a.linux)
work=Path(__file__).parent

def measured_command(command, out, resident):
    if not resident:
        return command
    counter_dir=out.with_name(out.name+"-background")
    idx=1
    while counter_dir.exists():
        idx+=1
        counter_dir=out.with_name(out.name+f"-background-{idx}")
    return [sys.executable,"-Bu",str(work/"with_load.py"),opt,str(directory),"--out",str(counter_dir),"--",*command]

def run(letter,rel,extra,resident=False):
    script=next(Path("scripts/bench").glob(f"exp_{letter}_*.py"))
    out=dest/rel
    if (out/"result.json").exists():
        print("existing",rel,flush=True);return json.loads((out/"result.json").read_text())
    out.mkdir(exist_ok=True,parents=True)
    idx=1
    while (out/f"driver-{idx}.log").exists():idx+=1
    with (out/f"driver-{idx}.log").open("x") as f:
        command=[sys.executable,"-Bu",str(script),*args,"--out-dir",str(out),*extra]
        rc=subprocess.run(measured_command(command,out,resident),stdout=f,stderr=subprocess.STDOUT).returncode
    if rc or not (out/"result.json").exists():
        print("ERROR",rel,rc,flush=True);return {}
    j=json.loads((out/"result.json").read_text())
    print("finished",rel,flush=True)
    return j
if a.tag=="L0-formal" and not (Path("build/bench")/"D2-Board-Linux-stock014-r5").exists() and (work/"matched-retry-before-formal").is_file():
    from matrix import run_log
    base=Path(os.environ.get("EOS_BENCH_STOCK_ROOT","/tmp/eos-linux014-qualified/install")).resolve()
    assert a.linux==base
    run_log("Linux-release-for-board-retry",work/"stock_control.py","stop")
    try:run_log("Board-stock-grasp-retry",work/"board_stock.py","5")
    finally:run_log("Linux-resume-for-formal",work/"stock_control.py","start")
if a.tag=="L0-formal" and (work/"qualify-before-formal").is_file():
    (work/"qualify-before-formal").rename(work/"qualify-before-formal.started")
    subprocess.run([sys.executable,"-Bu",str(work/"qualify_matched.py")],check=True)
if "a" in a.only:
    for load in ["idle","s4"]:
        suffix="" if load=="idle" else "_resident"
        run("a","exp_a"+suffix,["--load","idle","--iters","30","--s2-iters","10"],load=="s4")
        out=dest/("exp_a_supplement"+suffix)
        if not (out/"result.json").exists():
            command=[sys.executable,"-Bu",str(work/"s1_supplement.py"),str(out),opt,str(directory),"--load","idle"]
            rc=subprocess.run(measured_command(command,out,load=="s4")).returncode
            print("additional ability trials",load,rc,flush=True)
if "c" in a.only:
    gate="all" if a.guest and cfg["expect_embodied"] else "both"
    run("c","exp_c",["--iters","10","--stall-trials","10","--gate-mode",gate])
    # Repeat the original visual gate trials with verified resident planning, memory, CPU and GLB loads.
    opt, directory = ("--guest", a.guest) if a.guest else ("--linux", a.linux)
    loaded=dest/"exp_c_resident_load"
    if not (loaded/"result.json").exists():
        cmd=[sys.executable,"-Bu",str(next(Path("scripts/bench").glob("exp_c_*.py"))),*args,"--out-dir",str(loaded),"--iters","10","--stall-trials","10","--gate-mode",gate]
        ret=subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("with_load.py")),opt,str(directory),"--out",str(dest/"exp_c_load_counters"),"--",*cmd])
        print("resident vision trials returned",ret.returncode,flush=True)
if "d" in a.only:
    assert not a.guest
    run("d","exp_d",["--mode","platform","--via","direct","--iters","30","--load","both"])
if "e" in a.only:
    run("e","exp_e",["--rounds","10","--load","idle"])
    run("e","exp_e_resident",["--rounds","10","--load","idle"],True)
    for key in ["exp_e","exp_e_resident"]:
        sample=dest/key/"result.json"
        if sample.is_file():
            subprocess.run([sys.executable,str(work/"e_motion_window.py"),str(sample)],check=True)

if "f" in a.only:
    for i in range(1,11): run("f",f"exp_f/round-{i:02}",[])
    opt, directory = ("--guest", a.guest) if a.guest else ("--linux", a.linux)
    fault=dest/"exp_f/loaded-stop"
    if not (fault/"result.json").exists():
        subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("supplement_loaded_stop.py")),str(fault),opt,str(directory)],check=True)
        subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("hold_metrics.py")),str(fault)],check=True)
if "b" in a.only:
    # Alternate conditions across repetitions. Store each four-step trial before beginning the next.
    for i in range(1,11):
        for load in (("idle","s4") if i%2 else ("s4","idle")):
            data=run("b",f"exp_b/{load}-{i:02}",["--rounds","1","--load","idle"],load=="s4")
            if "loads" in data:
                subprocess.run([sys.executable,"-Bu",str(Path(__file__).with_name("nav_windows.py")),str(dest/f"exp_b/{load}-{i:02}/result.json")],check=True)
                row=data["loads"]["idle"]["rounds"][0]
                print("trial",i,load,row["gc_stage"],row["place_error_mm"],row["wct_s"],flush=True)
