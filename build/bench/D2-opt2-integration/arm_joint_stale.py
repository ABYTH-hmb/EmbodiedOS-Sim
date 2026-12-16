"""Arm the existing 2.2 s FollowRoute injection in one disposable joint guest."""
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import sys
import time


guest = Path(sys.argv[1])
config = json.loads((guest / "continue-run.json").read_text())
trial = Path("build/bench") / config["stage"]
if not trial.name.startswith("D2-diag-stale-opt12-cycles-"):
    raise ValueError("Expected a dedicated joint stale-motion diagnostic")
required = {"periodic-control-accounting", "vision-frame-gate", "worker-accel", "ability-scheduler"}
if not required.issubset(config["mechanisms"]):
    raise ValueError("Missing joint mechanism")
pid = int((guest / "run/pid").read_text())
channel = guest / "run/console.sock"
if os.fsencode(channel) not in (Path("/proc") / str(pid) / "cmdline").read_bytes():
    raise ValueError("Console belongs to a different guest")
settings = dict(mode="kernel", delay_task="FollowRoute", delay_boundary="motion", delay_ms=2200)
body = shlex.quote(json.dumps(settings, separators=(",", ":")))
path = "/etc/embodied-platform/vision-gate.json"
tag = "POLICY" + secrets.token_hex(5)
cmd = (f"v={body}; p={path}; printf '%s' \"$v\" > \"$p.new\" && mv \"$p.new\" \"$p\" "
       f"&& test \"$(cat \"$p\")\" = \"$v\" && echo {tag[:6]}'{tag[6:]}'")
for attempt in range(2):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(1)
        sock.connect(str(channel))
        sock.sendall(b"\x15" + cmd.encode() + b"\n")
        deadline = time.monotonic() + 8
        data = b""
        while time.monotonic() < deadline and tag.encode() not in data.splitlines():
            try:
                block = sock.recv(8192)
            except socket.timeout:
                continue
            if not block:
                break
            data += block
    if tag.encode() in data.splitlines():
        break
else:
    raise RuntimeError("Guest policy installation or readback failed")
with (trial / "stale-policy-installed.json").open("x") as stream:
    json.dump(dict(pid=pid, mechanisms=config["mechanisms"], settings=settings,
                   kernel=config["kernel_sha256"]), stream, indent=2)
