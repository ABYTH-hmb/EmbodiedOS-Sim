"""Read the owned guest's scheduler audit file, checking its SHA-256."""
import base64
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import time

def read_receipts(guest, kind="scheduler", *, skip_lines=0):
    if type(skip_lines) is not int or skip_lines < 0:
        raise ValueError("Receipt offset must be a nonnegative line count")
    with (guest/"run/receipt-audit.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        return _read_locked(guest,kind,skip_lines)

def _read_locked(guest,kind,skip_lines):
    if kind not in ("parallel-time","state-read","vision-cost","pilot-vision","accel", "scheduler", "vision", "gate", "feedback", "candidate-source", "grasp-dispatch", "issued-clearance", "ik-stop", "worker-profile", "stop-trace", "stop-db", "offline-events"):raise ValueError("Unknown receipt stream")
    report_path = "/tmp/embodied-ik-stop-cause.jsonl" if kind == "ik-stop" else f"/tmp/embodied-ability-{kind}.jsonl"
    console = guest / "run/console.sock"
    pid = int((guest/"run/pid").read_text())
    assert os.fsencode(console) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
    for _ in range(2):
        tag = "SCHED"+secrets.token_hex(4)
        code = ("import base64,gzip,hashlib;from pathlib import Path;"
                f"p=Path('{report_path}');raw=p.read_bytes() if p.exists() else b'';"
                + (f"raw=b''.join(raw.splitlines(keepends=True)[{skip_lines}:]);" if skip_lines else "")
                + "a=base64.b64encode(gzip.compress(raw)).decode();"
                f"print('{tag} H',hashlib.sha256(raw).hexdigest(),len(a));"
                f"[print('{tag}',i,a[i:i+100]) for i in range(0,len(a),100)];print('{tag} E')")
        encoded=base64.b64encode(code.encode()).decode("ascii")
        start=("READ"+secrets.token_hex(4)).encode()
        # ash reads one base64 line with its non-interactive read builtin.
        # This avoids typing a program into the prompt while ash queries cursor position.
        command=(b"echo "+start+b"; read v; echo $v | base64 -d | "
                 b"LD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/python/bin/python3")
        buf=b""
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(2);sock.connect(str(console))
            # Synchronize with the owned debug shell before sending a new request.
            # In particular, recover from its continuation prompt after interrupted input.
            ready=("READY"+secrets.token_hex(4)).encode()
            ack=b""
            for recover in (False,True):
                if recover:
                    sock.sendall(b"\x03\n")
                    time.sleep(.15)
                sock.sendall(b"echo "+ready+b"\n")
                deadline=time.monotonic()+4
                while time.monotonic()<deadline and ready not in ack.splitlines():
                    try: chunk=sock.recv(8192)
                    except socket.timeout:continue
                    if not chunk:break
                    ack+=chunk
                if ready in ack.splitlines():break
            if ready not in ack.splitlines():continue
            time.sleep(.55)
            sock.sendall(command+b"\n")
            deadline=time.monotonic()+5
            ack=b""
            while time.monotonic()<deadline and start not in ack.splitlines():
                try: chunk=sock.recv(8192)
                except socket.timeout:continue
                if not chunk:break
                ack+=chunk
            if start not in ack.splitlines():continue
            sock.sendall(encoded.encode("ascii")+b"\n")

            end=time.monotonic()+45
            while time.monotonic()<end:
                try: block=sock.recv(16384)
                except socket.timeout:continue
                if not block:break
                buf+=block
                if (tag+" E").encode() in buf.splitlines():break
        t=tag.encode()
        header=re.search(rb"(?m)^"+t+rb" H ([0-9a-f]{64}) ([0-9]+)\r?$",buf)
        if not header:continue
        parts={int(k):v for k,v in re.findall(rb"(?m)^"+t+rb" (\d+) ([A-Za-z0-9+/=]{1,100})\r?$",buf)}
        if sorted(parts)!=list(range(0,int(header[2]),100)):continue
        raw=gzip.decompress(base64.b64decode(b"".join(parts[k] for k in sorted(parts)),validate=True))
        if hashlib.sha256(raw).hexdigest().encode()==header[1]:
            return [json.loads(line) for line in raw.splitlines()]
    raise RuntimeError("No complete checksummed scheduler telemetry")

if __name__=="__main__":
    guest=Path(sys.argv[1]);out=Path(sys.argv[2])
    rows=read_receipts(guest)
    with out.open("x") as stream:json.dump(rows,stream,indent=2)
    print(len(rows),"scheduler receipts")
