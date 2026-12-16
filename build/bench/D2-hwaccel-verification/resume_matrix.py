"""Continue after a guarded, physically unsuccessful stock Linux trial without replacing its record."""
import json,os,sys,time
from pathlib import Path
import subprocess
from advance import owned_boot,work,cred,prompt
from matrix import run_log,phase
from sim_recovery import isolate
import common

base=Path("/tmp/eos-linux014-qualified/install")
bench=Path("build/bench")
def attempt(label,func,*args):
    try:return func(*args)
    except Exception as err:
        phase(label+"-needs-review")
        with (work/"recovery-errors.jsonl").open("a") as f:f.write(json.dumps(dict(phase=label,type=type(err).__name__,error=str(err)[:400]))+"\n")
        return None

def board():
    phase("Board-r3-result-wait")
    record=bench/"D2-Board-Linux-stock014-r3/result.json"
    expires=time.monotonic()+400
    while not record.is_file() and time.monotonic()<expires:time.sleep(2)
    r=json.loads(record.read_text())
    assert r.get("scene_released") and not r.get("cleanup_error")
    run_log("Board-install-bash",work/"board_bash.py","--image")
    if r["outcome"]!="completed":run_log("Board-stock-with-bash",work/"board_stock.py","4")

def opt1_check():
    guest=Path("/tmp/eos-kw-opt1-3-r4")
    if not guest.exists():
        run_log("Opt1-3s-stage4",work/"stage.py","opt1","3","4")
        run_log("Opt1-3s-stop-dispatch4",work/"stage_stop.py",guest)
    phase("Opt1-3s-qualification")
    proc,record=owned_boot(guest)
    try:
        assert record["status"]=="completed","three-second S3 did not complete"
        attempt("Opt1-verified-load",run_log,"Opt1-verified-load",work/"with_load.py","--guest",guest,"--out",bench/"D2-opt1-3s-guest-load-check","--",sys.executable,"-c","import time;time.sleep(8)")
        attempt("Opt1-loaded-stop-check",run_log,"Opt1-loaded-stop-check",work/"supplement_loaded_stop.py",bench/"D2-opt1-3s-loaded-stop-check","--guest",guest,"--rounds","1")
        if (bench/"D2-opt1-3s-loaded-stop-check/result.json").exists():run_log("Opt1-loaded-stop-metrics",work/"hold_metrics.py",bench/"D2-opt1-3s-loaded-stop-check")
    finally:
        run_log("Opt1-3s-qualification-release",work/"release.py",guest)
        proc.wait(timeout=40)

def linux():
    run_log("Linux-recovery-start",work/"stock_control.py","start")
    try:
        c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(base/"admin-password").read_text().strip(),target="linux");c.login()
        d=bench/"L0-design-short";record=d/"round-03/result.json";failed=json.loads(record.read_text())["s3_live_ai"]
        assert failed["status"]=="paused_stuck"
        isolate(c,failed["workflow_id"],d/"round-03/scene-recovery.json")
        run_log("Linux-short-resume",work/"chain.py","--linux",base,"--tag",d.name,"--prompt",prompt,"--rounds","2","--start-round","4","--credential-file",cred)
        run_log("Linux-short-visible",work/"visible_token.py",*sorted(d.glob("round-*/result.json")),"--linux",base)
        run_log("Linux-short-summary",work/"summarize_s3.py",d)
        run_log("Linux-formal",work/"design_suite.py","--linux",base,"--tag","L0-formal","--only","acdefb")
        for load in ("idle","s4"):
            attempt("Linux-pairs-"+load,run_log,"Linux-pairs-"+load,work/"pairs.py","--linux",base,"--load",load,"--tag","L0-S3-pairs-"+load)
        attempt("Linux-ambiguous",run_log,"Linux-ambiguous",work/"f4_prompt.py",bench/"L0-formal-F4-ambiguous","--linux",base)
        attempt("Linux-reconnect",run_log,"Linux-reconnect",work/"reconnect_linux.py")
    finally:run_log("Linux-stop-after-recovery",work/"stock_control.py","stop")

if __name__=="__main__":
    os.umask(0o077)
    for label,fn in (("Board-recovery",board),("Opt1-three-second",opt1_check),("Linux-baseline",linux)):
        attempt(label,fn)
    for section in ["opt1-formal","fair-formal"]:
        rc=subprocess.run([sys.executable,"-Bu",str(work/"matrix.py"),section]).returncode
        if rc:phase(section+"-needs-review")
    phase("serial-attempts-ended")
