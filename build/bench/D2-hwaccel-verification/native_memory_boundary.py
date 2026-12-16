"""Bound inactive native test-fixture memory only between independently measured blocks."""
from pathlib import Path
from datetime import datetime
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0,"scripts/bench")
import common

WORK=Path(__file__).resolve().parent
LOG=WORK/"native-memory-boundaries.jsonl"


def now():
    return datetime.now().astimezone().isoformat()


def detail(root):
    matches=[]
    executable=os.fsencode(root/"runtime-envs/local-native-mujoco/0.4.0-dev.0/bin/plugin-mujoco")
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if (proc/"comm").read_text().strip()!="plugin-mujoco" or executable not in (proc/"cmdline").read_bytes().split(b"\0"):
                continue
            if (proc/"fd/1").resolve()!=root/"logs/server.log":
                continue
            stats={l.split(":")[0]:int(l.split()[1]) for l in (proc/"status").read_text().splitlines() if l.startswith(("VmRSS:","VmSwap:"))}
            matches.append(dict(pid=int(proc.name),start_tick=(proc/"stat").read_text().rsplit(")",1)[1].split()[19],**stats))
        except (FileNotFoundError,PermissionError,ProcessLookupError):
            pass
    if len(matches)>1:
        raise RuntimeError("More than one physical simulator matched this private installation")
    return matches[0] if matches else {}


def due(root):
    proc=detail(root)
    return bool(proc and (proc["VmRSS"]+proc["VmSwap"])>=4*1024*1024)


def recycle(root,label):
    root=Path(root).resolve()
    if root.parent!=Path("/tmp/eos-linux014-qualified") or not root.name.startswith("recovery-install-"):
        raise RuntimeError("Fixture path does not identify the private benchmark")
    if not due(root):
        return False
    old=detail(root);db=root/"data/semantic.db";old_inode=db.stat().st_ino
    def client():
        c=common.SemanticClient("http://127.0.0.1:19300","http://127.0.0.1:19336","admin",
                                (root/"admin-password").read_text().strip(),target="linux",ready_timeout=300)
        c.login()
        return c
    c=client();pr=c.resolve_project()
    with sqlite3.connect("file:"+str(db)+"?mode=ro",uri=True) as conn:
        busy=conn.execute("SELECT count(*) FROM robot_executions WHERE project_id=? AND status NOT IN ('failed','completed','stopped','interrupted','canceled','cancelled')",(pr,)).fetchone()[0]
    if busy:
        return False
    current=c.runtime("GET","/api/v1/runtime").get("active_instance_id")
    inst=(c.api("GET",f"/api/v1/projects/{pr}/simulation/snapshot").get("simulation") or {}).get("instance") or {}
    if current and not (inst.get("instance_id")==current and inst.get("layout")=="layout_smoke" and str(inst.get("request_id","")).startswith("bench-")):
        raise RuntimeError("The active scene is outside the completed benchmark fixture")
    data=dict(label=label,old=old,project=pr,retired_scene=current,database_inode=old_inode,started=now(),threshold_mib=4096)
    env=dict(os.environ,EOS_BENCH_STOCK_ROOT=str(root))
    def control(mode):
        subprocess.run([sys.executable,"-Bu",str(WORK/"stock_control.py"),mode],env=env,check=True)
    try:
        control("stop")
        survivor=detail(root)
        if survivor:
            if (survivor["pid"],survivor["start_tick"])!=(old["pid"],old["start_tick"]):
                raise RuntimeError("Fixture process identity changed after official service stop")
            idle=c.runtime("GET","/api/v1/runtime")
            if idle.get("active_instance_id") or idle["state"] not in {"ready","idle"}:
                raise RuntimeError("The private simulator did not release its scene")
            os.kill(old["pid"],signal.SIGTERM)
            for _ in range(90):
                if not detail(root):break
                time.sleep(.5)
            else:raise RuntimeError("Idle private simulator still running")
        control("start")
        fresh=client()
        assert fresh.resolve_project()==pr and db.stat().st_ino==old_inode
        fresh.ensure_ready()
        new=detail(root)
        if not new or (old["pid"],old["start_tick"])==(new["pid"],new["start_tick"]):
            raise RuntimeError("No independently verified new private physical process")
        data.update(new=new,ended=now(),restored=True)
    finally:
        with LOG.open("a") as out:out.write(json.dumps(data)+"\n")
    return True


def supervise():
    root=Path("/tmp/eos-linux014-qualified/recovery-install-1")
    pid=419217
    proc=Path("/proc")/str(pid)
    if proc.exists():
        args=(proc/"cmdline").read_bytes().split(b"\0")
        assert b"build/bench/D2-hwaccel-verification/design_suite.py" in args and b"L0-formal" in args
        start=(proc/"stat").read_text().rsplit(")",1)[1].split()[19]
    else:return
    while proc.exists():
        stat=(proc/"stat").read_text().rsplit(")",1)[1].split()
        if stat[19]!=start or stat[0]=="Z":break
        if stat[0]=="T" or not due(root):
            time.sleep(10);continue
        os.kill(pid,signal.SIGSTOP)
        try:
            while True:
                children=(proc/"task"/str(pid)/"children").read_text().split()
                if all((Path("/proc")/c/"stat").read_text().rsplit(")",1)[1].split()[0]=="Z" for c in children):break
                time.sleep(2)
            recycle(root,"after-independent-native-formal-foreground")
        finally:
            if proc.exists() and (proc/"stat").read_text().rsplit(")",1)[1].split()[19]==start:
                os.kill(pid,signal.SIGCONT)
        time.sleep(30)


if __name__=="__main__":
    supervise()
