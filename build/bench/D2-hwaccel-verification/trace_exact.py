"""Read the guest's complete solver trace as a byte-exact POST, away from interleaved console logging."""
import hashlib
import http.server
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import sys
import threading

guest=Path(sys.argv[1]).resolve();out=Path(sys.argv[2])
cfg=json.loads((guest/"continue-run.json").read_text());pid=int((guest/"run/pid").read_text())
console=guest/"run/console.sock"
assert os.fsencode(console) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
token=secrets.token_hex(12);received=threading.Event();packet={}
class Receiver(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        n=int(self.headers.get("Content-Length") or 0)
        if self.path!="/"+token or not 0<n<=30000000:
            self.send_error(400);return
        data=self.rfile.read(n);digest=hashlib.sha256(data).hexdigest()
        if digest!=self.headers.get("X-Trace-Hash") or self.headers.get("X-Module-Hash")!=cfg["diagnostic_sha256"] or self.headers.get("X-Marker")!="1":
            self.send_error(409);return
        packet.update(raw=data,digest=digest)
        self.send_response(204);self.end_headers();received.set()
server=http.server.HTTPServer(("127.0.0.1",0),Receiver)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
module="/opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/lib/python3.13/site-packages/semantic_robot_sdk_r1pro/providers/local_kinematics.py"
code=("import hashlib,pathlib,urllib.request; P=pathlib.Path; d=P('/tmp/embodied-ik-stop-cause.jsonl').read_bytes(); " +
      f"req=urllib.request.Request('http://10.0.2.2:{server.server_port}/{token}',data=d,headers={{'X-Trace-Hash':hashlib.sha256(d).hexdigest(),'X-Module-Hash':hashlib.sha256(P({module!r}).read_bytes()).hexdigest(),'X-Marker':str(int(P('/etc/embodied-platform/trace-ik-stop').is_file()))}}); " +
      "urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=20).read()")
try:
    with socket.socket(socket.AF_UNIX) as channel:
        channel.connect(str(console));channel.sendall(("\nLD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/python/bin/python3 -c "+shlex.quote(code)+"\n").encode())
        assert received.wait(45),"No byte-verified trace arrived"
finally:
    server.shutdown();server.server_close()
rows=[json.loads(l) for l in packet["raw"].splitlines() if l]
assert rows and all(r["version"]==1 for r in rows)
out.write_text(json.dumps(dict(guest_pid=pid,module_matches=True,marker_present=True,sha256=packet["digest"],records=rows),indent=2))
print(len(rows),"verified solver records")
