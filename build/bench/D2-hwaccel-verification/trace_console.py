"""Read checksummed, numbered chunks of the compressed diagnostic file over the owned serial port."""
import base64,datetime,gzip,hashlib,json,os,re,secrets,shlex,socket,sys,time
from pathlib import Path
g=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);cfg=json.loads((g/"continue-run.json").read_text());pid=int((g/"run/pid").read_text());console=g/"run/console.sock"
assert os.fsencode(console) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
module="/opt/embodied-platform/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/lib/python3.13/site-packages/semantic_robot_sdk_r1pro/providers/local_kinematics.py"
for attempt in range(3):
    tag="IK"+secrets.token_hex(3);t=tag.encode()
    src=(f"import gzip,base64,hashlib;from pathlib import Path as P;h=lambda d:hashlib.sha256(d).hexdigest();assert h(P({module!r}).read_bytes())=={cfg['diagnostic_sha256']!r} and P('/etc/embodied-platform/trace-ik-stop').exists();"
         f"d=P('/tmp/embodied-ik-stop-cause.jsonl').read_bytes(); b=base64.b64encode(gzip.compress(d)).decode(); print('{tag} H',h(d),len(b));[print('{tag}',i,b[i:i+120]) for i in range(0,len(b),120)];print('{tag} E')")
    cmd="LD_LIBRARY_PATH=/opt/embodied-platform/glibc /opt/embodied-platform/python/bin/python3 -c "+shlex.quote(src)
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(2);sock.connect(str(console));sock.sendall(("\n"+cmd+"\n").encode())
        buf=b"";deadline=time.monotonic()+50
        while time.monotonic()<deadline:
            try:
                block=sock.recv(65536)
                if not block:break
                buf+=block
            except socket.timeout:pass
            if t+b" E" in buf.splitlines():break
    header=re.search(rb"(?m)^"+t+rb" H ([a-f0-9]{64}) ([0-9]+)\r?$",buf)
    if not header:continue
    parts={int(m[1]):m[2] for m in re.finditer(rb"(?m)^"+t+rb" (\d+) ([A-Za-z0-9+/=]{1,120})\r?$",buf)}
    size=int(header[2])
    if sorted(parts)!=list(range(0,size,120)):continue
    try:d=gzip.decompress(base64.b64decode(b"".join(parts[k] for k in sorted(parts)),validate=True))
    except (ValueError,OSError,EOFError):continue
    digest=hashlib.sha256(d).hexdigest()
    if digest.encode()!=header[1]:continue
    break
else:raise RuntimeError("Could not retrieve all checksummed solver chunks")
rows=[json.loads(l) for l in d.splitlines() if l]
info=json.loads((out.parent/"supplemental-observation.json").read_text())["authoritative_workflow"]
def ns(s):
    secs,frac=s.removesuffix("Z").split(".") if hasattr(s,"removesuffix") else s[:-1].split(".")
    base=datetime.datetime.strptime(secs,"%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    return int(base.timestamp())*10**9+int(frac.ljust(9,"0")[:9])
lo,hi=ns(info["created_at"]),ns(info["ended_at"])
scoped=[r for r in rows if lo<=r["wall_end_unix_ns"]<=hi];assert scoped
out.write_text(json.dumps(dict(guest_pid=pid,module_matches=True,marker_present=True,raw_sha256=digest,total_guest_records=len(rows),workflow_id=info["id"],records=scoped),indent=2))
print("verified exact solver trace",len(scoped),"of",len(rows))
