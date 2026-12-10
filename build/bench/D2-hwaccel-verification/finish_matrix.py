"""Collect remaining independent cohorts in order after the current Fair worker releases the shared simulator."""
import json,os,sys,subprocess,time
from pathlib import Path
from advance import cred,work,prompt
from matrix import phase,run_log
import sqlite3
sys.path.insert(0,"scripts/bench")
import common
from visible_token import moment
from datetime import datetime

bench=Path("build/bench");stockbase=Path("/tmp/eos-linux014-qualified")
stock=stockbase/"recovery-install-1"
def attempt(label,*cmd,env=None):
    try:run_log(label,*cmd,env=env);return True
    except Exception as err:
        phase(label+"-needs-review")
        with (work/"recovery-errors.jsonl").open("a") as f:f.write(json.dumps(dict(phase=label,error=str(err)[:400]))+"\n")
        return False

def old_times():
    d=bench/"L0-design-short";db=stockbase/"install/data/semantic.db"
    with sqlite3.connect("file:"+str(db)+"?mode=ro",uri=True) as c:
        for src in sorted(d.glob("round-*/result.json")):
            out=src.with_name("visible-text-time.json")
            if out.exists():continue
            s=json.loads(src.read_text())["s3_live_ai"];cid=s.get("conversation_id")
            start=c.execute("SELECT MIN(created_at) FROM chat_messages WHERE session_id=? AND json_extract(message_json,'$.role')='user'",(cid,)).fetchone()[0]
            if not start:continue
            r=c.execute("SELECT ts,sequence,json_extract(payload,'$.run_id') FROM events WHERE session_id=? AND type='message.delta' AND LENGTH(json_extract(payload,'$.text'))>0 ORDER BY sequence LIMIT 1",(cid,)).fetchone()
            if not r:continue
            def stamp(val):return val.split(" +",1)[0].replace(" ","T")+"Z"
            model=c.execute("SELECT model FROM chat_messages WHERE session_id=? AND run_id=? AND model IS NOT NULL AND model<>'' LIMIT 1",(cid,r[2])).fetchone()
            if not model or model[0]!=s["model"]:continue
            a,b=stamp(start),stamp(r[0]);out.write_text(json.dumps(dict(status="measured",source="read-only retired service database",model=model[0],conversation_id=cid,run_id=r[2],message_created=a,first_visible_delta=b,event_sequence=r[1],server_visible_text_latency_s=(moment(b)-moment(a)).total_seconds()),indent=2))
def native():
    env=dict(os.environ,EOS_BENCH_STOCK_ROOT=str(stock))
    assert not stock.exists(),"recovery install must be fresh"
    if not attempt("Linux-clean-install",work/"install_stock.py","-clean-r1",env=env):return
    if not attempt("Linux-clean-start",work/"stock_control.py","start",env=env):return
    try:
        d=bench/"L0-design-short";old_times()
        c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",(stock/"admin-password").read_text().strip(),target="linux");c.login()
        orig=json.loads((d/"round-03/result.json").read_text())["s3_live_ai"]
        pr=c.resolve_project()
        previous="proj-fc2d0b3e-50b2-46c7-ac32-35c2ce1af5a5"
        assert pr!=previous and (stock/"data/semantic.db").stat().st_ino!=(stockbase/"install/data/semantic.db").stat().st_ino
        (d/"deployment-boundary.json").write_text(json.dumps(dict(continued_at_round=4,previous_project=previous,new_project=pr,previous_workflow=orig["workflow_id"],old_root=str(stockbase/"install"),new_root=str(stock),note="new installation of the identical stock release; original paused record retained"),indent=2))
        attempt("Linux-clean-short",work/"chain.py","--linux",stock,"--tag",d.name,"--prompt",prompt,"--start-round","4","--rounds","2","--credential-file",cred,env=env)
        attempt("Linux-clean-short-summary",work/"summarize_s3.py",d,env=env)
        attempt("Linux-clean-formal",work/"design_suite.py","--linux",stock,"--tag","L0-formal","--only","acdefb",env=env)
        for load in ("idle","s4"):
            attempt("Linux-clean-pairs-"+load,work/"pairs.py","--linux",stock,"--load",load,"--tag","L0-S3-pairs-"+load,env=env)
        attempt("Linux-clean-ambiguous",work/"f4_prompt.py",bench/"L0-formal-F4-ambiguous","--linux",stock,env=env)
        attempt("Linux-clean-reconnect",work/"reconnect_linux.py",env=env)
    finally:attempt("Linux-clean-stop",work/"stock_control.py","stop",env=env)
if __name__=="__main__":
    os.umask(0o077);old_times()
    marker=work/"resume-driver.pid";pid=int(marker.read_text());path=Path("/proc")/str(pid)/"stat"
    token=path.read_text().split()[21] if path.exists() else None
    phase("remaining-cohorts-waiting-for-Fair")
    while path.exists() and path.read_text().split()[21]==token:time.sleep(8)
    from urllib.request import build_opener,ProxyHandler
    net=build_opener(ProxyHandler({}))
    rt=json.load(net.open("http://127.0.0.1:8036/api/v1/runtime",timeout=8))
    assert not rt.get("active_instance_id"),"remaining owned scene needs collection before switching platforms"
    native()
    attempt("Opt1-original-budget-formal",work/"matrix.py","opt1-formal")
    for filename,args in [("overview.py",[]),("short_report.py",[]),("formal_report.py",[]),("verify_report.py",[])]:
        subprocess.run([sys.executable,str(work/filename),*args],check=True)
    phase("remaining-cohorts-ended")
