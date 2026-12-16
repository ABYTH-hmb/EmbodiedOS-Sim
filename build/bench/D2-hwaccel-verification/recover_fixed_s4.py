"""Recover only missing strong-load trials after an incomplete owned guest console command."""
from pathlib import Path
import json,os,secrets,socket,subprocess,sys,time
w=Path(__file__).parent
g=Path(sys.argv[1]).resolve()
b=Path("build/bench/D2-opt1-formal/exp_b")
assert g==Path("/tmp/eos-kw-opt1-3-r1") and json.loads((g/"continue-run.json").read_text())["expect_embodied"]
console=g/"run/console.sock";pid=int((g/"run/pid").read_text())
assert os.fsencode(console) in Path(f"/proc/{pid}/cmdline").read_bytes()
missing=[i for i in range(1,11) if not (b/f"s4-{i:02}/result.json").exists()]
assert missing
for i in missing:
    bg=b/f"s4-{i:02}-background"
    receipt=json.loads((bg/"result.json").read_text())
    assert not receipt.get("background_last") and not (bg/"foreground.log").exists()
    assert (bg/"console-end.log").read_bytes().rstrip().endswith(b"> \x1b[6n")
marker="D2_BASE_"+secrets.token_hex(5)
with (g/"run/serial.log").open("rb") as log,socket.socket(socket.AF_UNIX) as chan:
    chan.settimeout(2);chan.connect(str(console));log.seek(0,2)
    chan.sendall(b"\n")
    stream=b"";deadline=time.monotonic()+8
    while time.monotonic()<deadline:
        stream+=log.read()
        if b"> \x1b[6n" in stream or b"# \x1b[6n" in stream:break
        time.sleep(.1)
    prompt=stream.rstrip()
    if prompt.endswith(b"> \x1b[6n"):
        chan.sendall(b"\x03")
        time.sleep(.4)
    elif not prompt.endswith(b"# \x1b[6n"):
        raise RuntimeError("An idle top-level or continuation prompt could not be confirmed")
    chan.sendall(("\necho "+marker+"\n").encode())
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        stream+=log.read()
        if marker.encode() in stream.splitlines():break
        time.sleep(.12)
    else:raise RuntimeError("Top-level shell did not return the unique readiness marker")
print("Recovered owned console; missing verified foregrounds",missing,flush=True)
subprocess.run([sys.executable,"-Bu",str(w/"design_suite.py"),"--guest",str(g),"--tag","D2-opt1-formal","--only","b"],check=True)
for i in missing:
    r=json.loads((b/f"s4-{i:02}-background-2/result.json").read_text())
    assert r.get("parallel_activity_observed") and r.get("last_heartbeat_age_s",1e9)<30 and (b/f"s4-{i:02}/result.json").is_file()
