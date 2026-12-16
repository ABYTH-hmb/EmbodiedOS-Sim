"""Match Pilot's two frame candidates to the managed buffer receipts in the owning guest."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import time

guest = Path(sys.argv[1])
cfg = json.loads((guest / "continue-run.json").read_text())
out = Path("build/bench") / cfg["stage"]
if len(sys.argv)>2:
    requested=Path(sys.argv[2]).resolve(strict=True)
    if requested.parent!=(out/"sensor-series").resolve():
        raise ValueError("Sensor receipt directory must belong to the current guest trial")
    out=requested
run = json.loads((out / "capture-result.json").read_text())
capture = run["capture"]
if capture["status"] not in {"succeeded","completed"}:
    raise ValueError("Capture did not complete")
response = capture["debug"]["result"]
candidates = response["artifact_candidates"]
assert {x["sensor_id"] for x in candidates} == {"camera.rgb","camera.depth"} and len(candidates) == 2
key = hashlib.sha256(capture["debug"]["invocation_id"].encode()).hexdigest()[:20]
assert all(x["exchange_path"].startswith("captures/"+key+"/") for x in candidates)
console = guest / "run/console.sock"
pid = int((guest / "run/pid").read_text())
assert os.fsencode(console) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
tag = "D2REC"+secrets.token_hex(6)
# A fresh image has no prior receipts, and only this invocation is selected.
cmd = (
    "find /var /tmp /root /opt/embodied-platform/robot-bundles -path '*/captures/"+key+"/*.kernel.json' "
    "-exec sh -c 'for f do cat \"$f\"; echo; sha256sum \"${f%.kernel.json}\"; done' sh {} + 2>/dev/null; "
    +"printf '%s%s\\n' D2REC "+tag[5:]+"\n"
)
with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(1); sock.connect(str(console))
    sock.sendall(b"\x15"+cmd.encode())
    buf = b""; end=time.monotonic()+70
    while time.monotonic()<end:
        try: data=sock.recv(16384)
        except socket.timeout: continue
        if not data: break
        buf+=data
        if tag.encode() in buf.splitlines(): break
lines = buf.decode(errors="replace").splitlines()
assert tag in lines, "No completed collection marker"
proofs = {}
hashes = {}
for line in lines:
    if line.startswith('{"handle"'):
        record = json.loads(line)
        proofs[record["artifact"]] = record
    m = re.fullmatch(r"([0-9a-f]{64})\s+(.+)",line)
    if m: hashes[Path(m[2]).name] = m[1]
for frame in candidates:
    name = Path(frame["exchange_path"]).name
    proof = proofs[name]
    assert hashes[name] == proof["sha256"] and proof["sensor_bytes"] == frame["payload_size"]
    assert proof["handle"] and proof["lease"] and proof["released"]
assert run["after"]["buffer_imported_objects"] == run["before"]["buffer_imported_objects"] + len(candidates)
# Background job leases can vary inside an S4 call. The block checks balances after all four loads drain.
for field in (("buffer_used_sensor",) if "--s4-concurrent" in sys.argv[3:] else ("buffer_used_sensor", "buffer_objects", "buffer_closing_bytes")):
    assert run["after"][field] == run["before"][field]
if "--s4-concurrent" not in sys.argv[3:]:
    assert run["after"]["buffer_job_leases"] == run["before"]["buffer_job_leases"]
assert run["after"]["buffer_peak_sensor"] >= max(p["allocated_bytes"] for p in proofs.values())
with (out/"verified-camera-artifacts.json").open("x") as stream:
    json.dump(dict(scene=run['scene'],execution=capture['debug_id'],candidates=candidates,
                   kernel_receipts=proofs,published_sha256=hashes),stream,indent=2)
print("Verified both captures and lease release", [p['sensor_bytes'] for p in proofs.values()])
