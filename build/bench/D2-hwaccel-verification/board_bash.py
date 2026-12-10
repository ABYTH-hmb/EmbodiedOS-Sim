"""Provide the distro bash used by the stock ability launchers to the Linux test image."""
import argparse
import hashlib
import http.server
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import threading
parser=argparse.ArgumentParser()
parser.add_argument("--guest");parser.add_argument("--image",action="store_true");a=parser.parse_args()
assert bool(a.guest)!=bool(a.image)
base=Path("/tmp/eos-stock014-board")
binary=Path("/bin/bash").read_bytes();digest=hashlib.sha256(binary).hexdigest()
if a.guest:
    token=secrets.token_hex(16)
    class Server(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path!="/"+token:self.send_error(404);return
            self.send_response(200);self.send_header("Content-Length",str(len(binary)));self.end_headers();self.wfile.write(binary)
    server=http.server.HTTPServer(("127.0.0.1",0),Server)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        cmd=f"test ! -e /bin/bash && wget -q -O /tmp/board.bash http://10.0.2.2:{server.server_port}/{token} && echo '{digest}  /tmp/board.bash' | sha256sum -c - && chmod 755 /tmp/board.bash && mv /tmp/board.bash /bin/bash && /bin/bash --version | head -1"
        subprocess.run([sys.executable,str(Path(__file__).with_name("board_diag.py")),cmd,a.guest],check=True)
    finally:server.shutdown();server.server_close()
else:
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if (proc/"comm").read_text().startswith("qemu-system") and str(base/"stock.img").encode() in (proc/"cmdline").read_bytes():raise RuntimeError("Board image is active")
        except FileNotFoundError:pass
    path=base/"root/bin/bash"
    if not path.exists():shutil.copy2("/bin/bash",path)
    assert path.read_bytes()==binary
    debug=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    def ext(*args):return subprocess.check_output([str(debug),*args,str(base/"stock.img")],stderr=subprocess.DEVNULL)
    if ext("-R","cat /bin/bash")!=binary:
        assert not ext("-R","cat /bin/bash")
        ext("-w","-R",f"write {path} /bin/bash")
    assert hashlib.sha256(ext("-R","cat /bin/bash")).hexdigest()==digest
    print("Verified distro bash in the private stock image",digest)
