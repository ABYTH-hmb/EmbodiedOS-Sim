"""Measure a foreground bench command under guest-resident or native competition, retaining background counters."""
import argparse
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import subprocess
import sys
import threading
import time
import zipfile
from urllib.parse import urlsplit, parse_qs

def run():
    p=argparse.ArgumentParser()
    p.add_argument("--guest",type=Path);p.add_argument("--linux",type=Path);p.add_argument("--out",type=Path,required=True)
    p.add_argument("cmd",nargs=argparse.REMAINDER);a=p.parse_args()
    assert bool(a.guest)!=bool(a.linux)
    if a.cmd[:1]==["--"]:a.cmd=a.cmd[1:]
    assert a.cmd
    a.out.mkdir(parents=True,exist_ok=False)
    make=io.BytesIO()
    with zipfile.ZipFile(make,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name in ["common.py","exp_a_latency.py"]:z.write(Path("scripts/bench")/name,name)
        z.write(Path(__file__).with_name("load_worker.py"),"__main__.py")
    data=make.getvalue();sha=hashlib.sha256(data).hexdigest();nonce=secrets.token_hex(12)
    now=time.monotonic;start=now();last={};finished=threading.Event();ready=threading.Event()
    class Server(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def contents(self,body):
            self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            uri=urlsplit(self.path)
            if uri.path=="/"+nonce+"/launch" and a.guest:
                self.contents((command+"\n").encode());return
            if uri.path=="/"+nonce+"/archive":
                self.contents(data);return
            if uri.path=="/"+nonce+"/progress" and len(uri.query)<5000:
                values=parse_qs(uri.query).get("stats",[])
                if len(values)==1:
                    self.progress(json.loads(values[0]));return
            self.send_error(404)
        def do_POST(self):
            n=int(self.headers.get("Content-Length") or 0)
            if self.path!="/"+nonce+"/progress" or not 0<n<16384:self.send_error(400);return
            self.progress(json.loads(self.rfile.read(n)))
        def progress(self,stats):
            last.update(stats,elapsed_s=round(now()-start,3))
            with (a.out/"background.jsonl").open("a") as f:f.write(json.dumps(dict(last))+"\n")
            if stats.get("glb_ok") and stats.get("plan_ok") and stats.get("snapshots") and stats.get("alive_cpu_workers")==4 and stats.get("alive_memory_workers")==1:ready.set()
            self.contents(b"end" if finished.is_set() else b"go")
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Server)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    target="starry" if a.guest else "linux"; addr="10.0.2.2" if a.guest else "127.0.0.1"
    public=f"http://{addr}:{server.server_port}/{nonce}"
    proc=None;sock=None;fg=None;reader=None;console_tail=bytearray();done=threading.Event();receipt={"target":target,"sha256":sha,"cpu_workers":4,"mem_limit_mib":128,"mem_chunk_mib":1,
                                        "background_plan_calls_parallel_with_foreground":1,"http_glb_clients":1}
    try:
        if a.guest:
            g=a.guest.resolve();pid=int((g/"run/pid").read_text());sockname=g/"run/console.sock"
            assert os.fsencode(sockname) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
            remote="/tmp/bg-"+nonce
            physics_port=json.loads((g/"continue-run.json").read_text()).get("physics_port",8036)
            args=[public+"/progress","http://127.0.0.1:3000",f"http://10.0.2.2:{physics_port}","/etc/embodied-platform/admin-password",target]
            command=f"umask 077; mkdir {remote} && cd {remote} && wget -q -O load.pyz {public}/archive && echo '{sha}  load.pyz' | sha256sum -c - && LD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/python/bin/python3 -u load.pyz {shlex.join(args)} >run.log 2>&1; tail -c 1200 {remote}/run.log; echo D2_LOAD_DONE_{nonce}=$?"
            sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock.connect(str(sockname));sock.settimeout(2)
            def drain():
                marker=("D2_LOAD_DONE_"+nonce+"=").encode()
                try:
                    while True:
                        try:block=sock.recv(65536)
                        except socket.timeout:continue
                        if not block:break
                        console_tail.extend(block)
                        if len(console_tail)>16384:del console_tail[:-16384]
                        if any(line.startswith(marker) for line in console_tail.splitlines()):break
                except OSError:pass
                finally:done.set()
            reader=threading.Thread(target=drain,daemon=True);reader.start()
            remote_launcher="/tmp/L"+nonce[:8]
            launch=f"wget -qO {remote_launcher} {public}/launch && sh {remote_launcher}"
            for offset in range(0,len(launch),16):
                if offset==0:sock.sendall(b"\n")
                sock.sendall(launch[offset:offset+16].encode())
                time.sleep(.04)
            sock.sendall(b"\n")
        else:
            archive=a.out/"load.pyz";archive.write_bytes(data)
            args=[public+"/progress","http://127.0.0.1:19300","http://127.0.0.1:19336",str(a.linux/"admin-password"),target]
            with (a.out/"worker.log").open("x") as log:
                proc=subprocess.Popen([sys.executable,"-Bu",str(archive),*args],stdout=log,stderr=subprocess.STDOUT)
        if not ready.wait(90):
            receipt["error"]="Background did not confirm live GLB, snapshots and a planning result";return 3
        receipt["background_before_foreground"]=dict(last)
        receipt["foreground_started_s"]=now()-start
        with (a.out/"foreground.log").open("x") as log:
            fg=subprocess.Popen(a.cmd,stdout=log,stderr=subprocess.STDOUT)
            receipt["returncode"]=fg.wait()
        receipt["foreground_finished_s"]=now()-start
        before=receipt["background_before_foreground"]
        receipt["background_at_foreground_end"]=dict(last)
        received_model_data=last.get("glb_stream_bytes",0)>before.get("glb_stream_bytes",0) or last.get("glb_ok",0)>before.get("glb_ok",0)
        receipt["workers_alive_at_foreground_end"]=last.get("alive_cpu_workers")==4 and last.get("alive_memory_workers")==1
        receipt["parallel_activity_observed"]=received_model_data and receipt["workers_alive_at_foreground_end"] and all(last.get(k,0)>before.get(k,0) for k in ("plan_ok","snapshots"))
        receipt["last_heartbeat_age_s"]=receipt["foreground_finished_s"]-last["elapsed_s"]
        return receipt["returncode"] or (0 if receipt["parallel_activity_observed"] and receipt["last_heartbeat_age_s"]<30 else 4)
    finally:
        finished.set()
        if sock is not None:
            done.wait(55)
            sock.close()
            if reader is not None:reader.join(3)
            (a.out/"console-end.log").write_bytes(bytes(console_tail))
        if proc is not None:
            try:proc.wait(60)
            except subprocess.TimeoutExpired:proc.terminate();proc.wait(15)
        receipt["background_last"]=dict(last);receipt["elapsed_s"]=now()-start
        (a.out/"result.json").write_text(json.dumps(receipt,indent=2))
        server.shutdown();server.server_close()
        print(json.dumps(receipt),flush=True)

if __name__=="__main__":raise SystemExit(run())
