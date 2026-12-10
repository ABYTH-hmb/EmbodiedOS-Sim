"""Try the public firmware ablation controls in an idle owned guest and time the same framework workload when supported."""
from pathlib import Path
import hashlib,http.server,json,os,secrets,socket,subprocess,sys,threading,time
sys.path.insert(0,"scripts/bench")
import common
w=Path(__file__).parent
guest=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
cfg=json.loads((guest/"continue-run.json").read_text());assert cfg["expect_embodied"]
gpid=int((guest/"run/pid").read_text());console=guest/"run/console.sock"
assert os.fsencode(console) in (Path("/proc")/str(gpid)/"cmdline").read_bytes()
c=common.SemanticClient("http://127.0.0.1:"+str(cfg["port"]),"http://127.0.0.1:8036","admin",(guest/"admin-password").read_text().strip(),target="starry",timeout=30)
c.login();device=c.get_device();assert device["status"] in {"ready","idle","interrupted"}
if device.get("current_execution_id"):
    previous=c.get_robot_execution(device["current_execution_id"])["execution"]
    assert previous["status"] in {"completed","failed","stopped","interrupted","canceled","cancelled"} and previous.get("robot_id",c.robot_id)==c.robot_id
original=c.get_embodied_status();initial=original["counters"]["ablation"]
src=out/"set.c";src.write_text("""#include "libembodied.h"
#include <stdio.h>
#include <errno.h>
#include <stdlib.h>
int main(int argc,char **argv) {
    if(argc!=2)return 2;
    unsigned int version=0;
    if(emb_open()<0 || emb_negotiate(&version)<0)return 3;
    int flag=atoi(argv[1]); errno=0;
    int rc=emb_set_ablation((unsigned int)flag); int saved=errno;
    printf("D2_ABLATE %u %d %d %d\\n",version,flag,rc,saved);
    emb_close();return 0;
}
""")
lib=Path("source/tgoskits/apps/starry/embodied-runtime/libembodied")
binary=out/"set-mode"
subprocess.run([str(Path.home()/"local/bin/x86_64-linux-musl-gcc"),"-O2","-static","-I",str(lib/"include"),str(src),str(lib/"libembodied.c"),"-o",str(binary)],check=True)
payload=binary.read_bytes();sha=hashlib.sha256(payload).hexdigest()
nonce=secrets.token_hex(8);remote="/tmp/d2-abl-"+nonce
class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/"+nonce:
            body=payload
        elif self.path=="/"+nonce+"/install":
            body=(install+"\n").encode()
        else:
            self.send_error(404);return
        self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
server=http.server.HTTPServer(("127.0.0.1",0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
def command(cmd):
    marker="D2_OK_"+secrets.token_hex(7)
    # QEMU also preserves the entire console in serial.log. Read this command's
    # new bytes only. An echoed shell expression or an incomplete line is not a receipt.
    console_log=guest/"run/serial.log"
    with console_log.open("rb") as logged, socket.socket(socket.AF_UNIX) as channel:
        logged.seek(0,os.SEEK_END)
        channel.connect(str(console))
        wire=("\n"+cmd+"; echo "+marker+"=$?\n").encode()
        for offset in range(0,len(wire),16):
            channel.sendall(wire[offset:offset+16]);time.sleep(.04)
        channel.setblocking(False)
        pending={"socket":b"", "serial_log":b""}
        replies=[]
        start=time.monotonic()
        deadline=start+150
        while time.monotonic()<deadline:
            try:
                live=channel.recv(65536)
            except BlockingIOError:
                live=b""
            for source,chunk in (("socket",live),("serial_log",logged.read())):
                if not chunk:continue
                lines=(pending[source]+chunk).split(b"\n")
                pending[source]=lines.pop()
                for raw in lines:
                    line=raw.rstrip(b"\r").decode(errors="replace")
                    if line.startswith("D2_ABLATE ") and line not in replies:replies.append(line)
                    prefix=marker+"="
                    if line.startswith(prefix) and line[len(prefix):].isdigit():
                        code=int(line[len(prefix):])
                        with (out/"command-receipts.jsonl").open("a") as log:
                            log.write(json.dumps(dict(marker=marker,source=source,status=code,elapsed_s=time.monotonic()-start,reply=replies))+"\n")
                        if code:raise RuntimeError(f"Guest command returned exit status {code}")
                        return replies
            time.sleep(.05)
    with (out/"command-receipts.jsonl").open("a") as log:
        log.write(json.dumps(dict(marker=marker,status="timeout",elapsed_s=time.monotonic()-start,reply=replies))+"\n")
    raise RuntimeError("Guest console has no complete exit-status receipt before timeout")
def change(flag):
    lines=command(remote+" "+str(flag))
    for l in lines:
        if l.startswith("D2_ABLATE "):
            ver,seen,rc,error=map(int,l.split()[1:]);assert seen==flag
            return {"abi_version":ver,"flag":flag,"rc":rc,"errno":error}
    raise RuntimeError("missing guest result")
receipts={"before":original,"cases":{}}
try:
    install=f"umask 077; wget -q -O {remote} http://10.0.2.2:{server.server_port}/{nonce} && echo '{sha}  {remote}' | sha256sum -c - && chmod 700 {remote}"
    launcher="/tmp/A"+nonce[:8]
    command(f"wget -qO {launcher} http://10.0.2.2:{server.server_port}/{nonce}/install && sh {launcher}")
    for label,flag in [("enabled",0),("CS",1),("CM",2),("CA_candidate",4)]:
        r=change(flag);r["observed_before"]=c.get_embodied_status()["counters"]
        receipts["cases"][label]=r
        (out/"result.json").write_text(json.dumps(receipts,indent=2))
        if r["rc"]==0 and flag in {0,1,2}:
            assert r["observed_before"]["ablation"]==flag
            subprocess.run([sys.executable,"-Bu",str(w/"guest_framework.py"),str(guest),str(out/label),"--iters","30"],check=True)
        r["observed_after"]=c.get_embodied_status()["counters"];receipts["cases"][label]=r
        (out/"result.json").write_text(json.dumps(receipts,indent=2))
finally:
    server.shutdown();server.server_close()
    try:
        receipts["restored"]=change(initial);receipts["after"]=c.get_embodied_status()
        assert receipts["restored"]["rc"]==0 and receipts["after"]["counters"]["ablation"]==initial
    finally:(out/"result.json").write_text(json.dumps(receipts,indent=2))
