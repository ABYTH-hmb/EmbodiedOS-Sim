"""Run the repository's original three-way read-only workload at the guest-local AbilityFramework."""
import argparse
import base64
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
import time
import zipfile
p=argparse.ArgumentParser()
p.add_argument("guest",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--iters",type=int,default=30)
p.add_argument("--resident",action="store_true",help="Measure all background tasks including planning and 3D model transport")
args=p.parse_args()
g=args.guest.resolve()
pid=int((g/"run/pid").read_text())
assert os.fsencode(g/"run/console.sock") in (Path("/proc")/str(pid)/"cmdline").read_bytes()
cfg=json.loads((g/"continue-run.json").read_text())
out=args.out;out.mkdir(exist_ok=False,parents=True)
entry='''import json, os, time, traceback
from pathlib import Path
import common
from exp_d_mixed_concurrency import run_concurrent_round
url="http://127.0.0.1:3000"
client=common.SemanticClient(url,"http://10.0.2.2:8036","admin",Path("/etc/embodied-platform/admin-password").read_text().strip(),target="starry",timeout=12,ability_timeout=15)
client.login()
assert client.get_device().get("status") in {"ready","idle","interrupted"}
assert client.get_af_endpoint().startswith("http://127.0.0.1:")
results={}
for mode in ["idle","s4"]:
    begin_ns=time.monotonic_ns()
    interferer=None
    try:
        if mode=="s4" and RESIDENT:
            from resident_direct import measure
            results[mode]=measure(client,ITERATIONS,[url,"http://10.0.2.2:8036","/etc/embodied-platform/admin-password","starry"])
            continue
        if mode=="s4":
            interferer=common.InterferenceManager(cpu_workers=4,mem_burst_mb=128,studio_pollers=1,studio_url=url,token=client.token,project_id=client.resolve_project(),poll_interval_s=0.5)
            interferer.start()
            time.sleep(.5)
        results[mode]=run_concurrent_round(client,3,ITERATIONS,"direct",mode)
    except Exception as e:
        results[mode]=dict(kind=type(e).__name__)
    finally:
        if interferer:interferer.stop()
        if mode in results:
            results[mode].update(started_ns=begin_ns,finished_ns=time.monotonic_ns())
        if mode not in results or results[mode].get("ok_calls")!=3*ITERATIONS:
            break
print("D2_DIRECT_RESULT "+json.dumps(results,separators=(",",":")),flush=True)
'''.replace("ITERATIONS",str(args.iters)).replace("RESIDENT",repr(args.resident))
entry=entry.replace("http://10.0.2.2:8036","http://10.0.2.2:"+str(cfg["physics_port"]))
compile(entry,"__main__.py","exec")
archive=io.BytesIO()
with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for n in ["common.py","exp_d_metrics.py"]:
        z.write(Path("scripts/bench")/n,n)
    z.write(Path(__file__).with_name("parallel_q2_workload.py"),"exp_d_mixed_concurrency.py")
    if args.resident:
        z.write(Path("scripts/bench/exp_a_latency.py"),"exp_a_latency.py")
        z.write(Path(__file__).with_name("parallel_q2_worker.py"),"load_worker.py")
        for name in ["resident_direct.py"]:
            z.write(Path(__file__).parent.parent/"D2-hwaccel-verification"/name,name)
    z.writestr("__main__.py",entry)
payload=archive.getvalue(); digest=hashlib.sha256(payload).hexdigest()
(out/"probe.pyz").write_bytes(payload)
nonce=secrets.token_hex(7)
class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/"+nonce+"/launch":
            body=(cmd+"\n").encode()
            self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body);return
        if self.path!="/"+nonce:
            self.send_error(404);return
        self.send_response(200);self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
    def log_message(self,*args):pass
server=http.server.HTTPServer(("127.0.0.1",0),Serve)
threading.Thread(target=server.serve_forever,daemon=True).start()
remote="/tmp/d2-framework-"+nonce
end="D2_DIRECT_END_"+nonce
# Only serve a read-only benchmark archive; credentials are read locally by SemanticClient.
cmd=(f"umask 077; mkdir {remote} && cd {remote} && wget -q -O probe.pyz http://10.0.2.2:{server.server_port}/{nonce} "
     f"&& echo '{digest}  probe.pyz' | sha256sum -c - && LD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/python/bin/python3 -u probe.pyz >result.log 2>&1; "
     f"rc=$?; grep '^D2_DIRECT_RESULT ' {remote}/result.log || grep -Eo '[[:alnum:]_]+Error:' {remote}/result.log | tail -n 5; echo {end}=$rc")
with socket.socket(socket.AF_UNIX) as s:
    s.connect(str(g/"run/console.sock"));s.settimeout(2)
    remote_script="/tmp/F"+nonce[:8]
    launcher=f"wget -qO {remote_script} http://10.0.2.2:{server.server_port}/{nonce}/launch && sh {remote_script}"
    s.sendall(b"\n")
    for offset in range(0,len(launcher),16):
        s.sendall(launcher[offset:offset+16].encode());time.sleep(.04)
    s.sendall(b"\n")
    data=b"";deadline=time.monotonic()+1250
    while time.monotonic()<deadline:
        try:
            block=s.recv(262144)
            if not block:break
            data+=block
        except socket.timeout:pass
        if any(l.startswith((end+"=").encode()) for l in data.splitlines()):break
server.shutdown();server.server_close()
lines=data.decode(errors="replace").splitlines();rows=[l for l in lines if l.startswith("D2_DIRECT_RESULT ")]
if len(rows)!=1:
    import re
    classes=[l.strip() for l in lines if re.fullmatch(r"[A-Za-z_]+Error:",l.strip())]
    (out/"diagnostic.json").write_text(json.dumps(dict(error_classes=classes[-5:],results=len(rows),
        finished=any(l.startswith(end+"=")for l in lines))))
    raise SystemExit("no unique completed guest result")
result=json.loads(rows[-1].partition(" ")[2])
(out/"result.json").write_text(json.dumps({"group":cfg["stage"],"iters":args.iters,"source":"guest-local official framework","sha256":digest,"platform":result},indent=2))
for k,v in result.items():print(k,v.get("ok_calls"),v.get("total_calls"),v.get("deadline_misses"),v.get("error"))
