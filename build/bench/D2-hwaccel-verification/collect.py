"""Capture an owned run at steady state before reusing its MuJoCo instance."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
p=argparse.ArgumentParser()
p.add_argument("guest",type=Path)
p.add_argument("--release",action="store_true")
args=p.parse_args()
g=args.guest.resolve()
cfg=json.loads((g/"continue-run.json").read_text())
out=Path("build/bench")/cfg["stage"]/"exp_a"
helpers=Path("build/bench/D2-S3-ik-diagnostics-20261209")
def run(name,*params):
    return subprocess.run([sys.executable,"-Bu",str(helpers/name),str(g),*map(str,params)],check=True, stdout=subprocess.DEVNULL if name=="inspect_owned_starry_live.py" else None)
with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(10);s.connect(str(g/"run/qmp.sock"));f=s.makefile("rwb")
    json.loads(f.readline())
    for cmd in ["qmp_capabilities","query-kvm","query-cpus-fast","query-memory-size-summary"]:
        f.write((json.dumps({"execute":cmd,"id":cmd})+"\n").encode());f.flush()
        while True:
            row=json.loads(f.readline())
            if row.get("id")==cmd:break
        (out/(cmd+".json")).write_text(json.dumps(row,indent=2))
        if cmd=="query-kvm": assert row["return"]["enabled"]
    f.close()
limit=time.monotonic()+2600
while not (out/"result.json").exists() and time.monotonic()<limit:
    time.sleep(3)
r=json.loads((out/"result.json").read_text())["s3_live_ai"]; phys=r.get("physical") or {}
steps=[s["status"] for t in r.get("tasks",[]) for s in t.get("subtasks",[])]
summary=dict(status=r.get("status"),steps=steps,prompt_to_end_s=r.get("e2e_wct_s"),ttfp_s=r.get("ttfp_s"),ttfm_s=r.get("ttfm_s"),
    lift_m=phys.get("max_tote_lift_m"),error_mm=phys.get("end_place_err_xy_mm"),released=phys.get("end_grippers_released"),samples=phys.get("sample_count"),
    error=r.get("error"))
print(json.dumps(summary),flush=True)
(out/"audit.json").write_text(json.dumps(summary,indent=2))
if r.get("workflow_id"):
    subprocess.run([sys.executable,"-Bu",str(Path(__file__).parent/"visible_token.py"),str(out/"result.json"),"--guest",str(g)],check=False)
if r.get("workflow_id"):
    run("inspect_owned_starry_live.py",out,"--journals","--save",out/"workflow-terminal.json")
try:
    subprocess.run([sys.executable,"-Bu",str(Path(__file__).parent/"trace_console.py"),str(g),str(out/"ik-terminal.json")],check=True)
except (OSError,subprocess.CalledProcessError) as error:
    (out/"optional-trace-error.txt").write_text(str(error))
    print("Trace unavailable; retaining the completed workflow and physical evidence",flush=True)
if args.release:
    run("close_starry_live.py",out)
