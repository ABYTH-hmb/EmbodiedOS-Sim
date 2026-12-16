"""Compare priority ordering to FIFO for a real route contending with depth analysis."""
from pathlib import Path
import base64, hashlib, http.server, json, os, re, secrets, shlex, socket, subprocess, sys, threading, time
from scheduler_receipts import read_receipts
sys.path.insert(0,'scripts/bench')
from common import SemanticClient
from exp_a_latency import default_ability_cases
sys.path.insert(0,'build/bench/D2-hwaccel-verification')
from run_live import host_idle, qemu_pids

def get(p): return json.loads(p.read_text())
def put(p,v):
    with p.open('x') as f: json.dump(v,f,indent=2,ensure_ascii=False)
work=Path(__file__).resolve().parent
source=Path('/tmp/eos-opt2-worker-r1')
parent=work.parent/'D2-opt2-worker-r1'
previous=get(parent/'worker-workflow-validation.json')
assert previous['physical_pass'] and previous['queue_verified']
assert get(parent/'exp_a/scene-release.json')['guest_released']
host_idle()
assert not list(qemu_pids())
n=int(sys.argv[1])
guest=Path(f'/tmp/eos-opt2-contention-r{n}')
guest.mkdir(mode=0o700)
for name in ('smp','seed.img','starryos.elf','admin-password'):
    (guest/name).symlink_to((source/name).resolve(strict=True))
cfg=get(source/'continue-run.json')
cfg.update(stage=f'D2-opt2-contention-r{n}',seed_inode=(guest/'seed.img').stat().st_ino)
put(guest/'continue-run.json',cfg)
out=work.parent/cfg['stage']
with (guest/'boot.log').open('x') as log:
    subprocess.run([sys.executable,'-Bu',str(work.parent/'D2-hwaccel-verification/run_live.py'),str(guest),'--preheat-only','--review-seconds','0'],env=dict(os.environ,EMBODIED_QEMU_ACCEL='kvm'),stdout=log,stderr=subprocess.STDOUT,check=True)
pid=int((guest/'run/pid').read_text())
assert b'snapshot=on' in (Path('/proc')/str(pid)/'cmdline').read_bytes()
assert cfg['kernel_sha256'] in (guest/'run/efi.sha256').read_text()
for script in ('capture_smoke.py','verify_sensor_receipts.py'):
    subprocess.run([sys.executable,'-Bu',str(work/script),str(guest)],check=True)
cam=get(out/'verified-camera-artifacts.json')
frame=next(v for v in cam['candidates'] if v['sensor_id']=='camera.depth')
image=frame['exchange_path']
assert re.fullmatch(r'captures/[a-f0-9]+/[a-f0-9-]+[.]png',image)
imghash=cam['published_sha256'][Path(image).name]
client=SemanticClient('http://127.0.0.1:'+str(cfg['port']),'http://127.0.0.1:8036','admin',(guest/'admin-password').read_text().strip(),target='starry')
client.login()
def counters(): return client.get_embodied_status()['counters']
def wait_for(fn, seconds=45):
    until=time.monotonic()+seconds
    while not fn():
        if time.monotonic()>until:raise TimeoutError('Guest check exceeded its observation window')
        time.sleep(.15)
def console(cmd, timeout=20):
    nonce='CK'+secrets.token_hex(6)
    cmd=f"({cmd}); ec=$?; echo {nonce[:2]}'{nonce[2:]}'=$ec"
    buf=b""
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(1)
        sock.connect(str(guest/'run/console.sock'))
        sock.sendall(b"\x15"+cmd.encode()+b"\n")
        limit=time.monotonic()+timeout
        while time.monotonic()<limit:
            try: part=sock.recv(65536)
            except socket.timeout:continue
            if not part: break
            buf+=part
            m=re.search(rb"(?:^|[\r\n])"+nonce.encode()+rb"=(\d+)[\r\n]",buf)
            if m:
                if int(m[1]):raise RuntimeError("Owned guest command failed: "+buf[-950:].decode(errors="replace"))
                return buf[:m.start()].decode(errors='replace')
    raise TimeoutError("Guest console receipt timed out")
code=Path('scripts/bench/worker_queue_contention_guest.py').read_bytes()
uri='/'+secrets.token_hex(16); digest=hashlib.sha256(code).hexdigest()
class Serve(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path!=uri:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Length',str(len(code)));self.end_headers();self.wfile.write(code)
remote='/tmp/queue-'+secrets.token_hex(5)
with http.server.HTTPServer(('127.0.0.1',0),Serve) as server:
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:console(f'mkdir {remote} && wget -qO {remote}/test.py http://10.0.2.2:{server.server_port}{uri} && echo "{digest}  {remote}/test.py" | sha256sum -c -')
    finally:server.shutdown();thread.join()
base=json.loads((work.parent/'D2-S3-ik-diagnostics-20261209/planned-input.json').read_text())['source'].split('/semantic_robot_sdk_r1pro/')[0]
python='LD_LIBRARY_PATH=/opt/embodied-platform/glibc PYTHONPATH='+shlex.quote(base)+' /opt/embodied-platform/python/bin/python3'
case=next(x for x in default_ability_cases() if x['task_name']=='PlanRoute')
def mask(flag):
    expr=f'import os,fcntl,struct; f=os.open("/dev/embodied",os.O_RDWR); fcntl.ioctl(f,9,struct.pack("=I",{flag})); os.close(f)'
    console(python+' -c '+shlex.quote(expr))
    assert counters()['ablation']==flag
assert counters()['ablation']==0
outcomes=[]
try:
    for flag,label in [(0,'priority'),(4,'fifo')]:
        trial=out/label;trial.mkdir()
        mask(flag); before=counters();assert before['accel_used_slots']==0
        bg=remote+'/'+label
        console('img=$(find /var /tmp /root /opt/embodied-platform/robot-bundles -path '+shlex.quote('*/'+image)+' 2>/dev/null | head -n1); test -n "$img" && ('+python+' '+remote+'/test.py "$img" '+imghash+' '+bg+' >'+bg+'.log 2>&1 &)')
        try:
            wait_for(lambda:counters()['accel_used_slots']==2,25)
            result=client.run_ability_debug(case['role'],case['task_name'],case['input'],timeout=90)
            put(trial/'route.json',result)
            wait_for(lambda:counters()['accel_used_slots']==0,30)
            response=console('cat '+bg+'/holder.json; echo; cat '+bg+'/waiting.json; echo')
        except Exception:
            (trial/'background-diagnostic.txt').write_text(console('cat '+bg+'.log; ls '+bg+'; true')[-2500:])
            raise
        jobs=[json.loads(l.strip()) for l in response.splitlines() if l.startswith('{"label"')]
        assert len(jobs)==2
        holder,low=jobs
        rows=read_receipts(guest,'accel')
        route=next(r for r in rows if r['invocation']==result['debug']['invocation_id'])
        after=counters()
        overlap=holder['submitted_ns']<low['submitted_ns']<route['submitted_ns']<holder['finished_ns']
        ordered=(route['finished_ns']<low['finished_ns']) if flag==0 else (low['finished_ns']<route['finished_ns'])
        ok=bool(overlap and ordered and result['status']=='succeeded' and route['reaped'] and all(v['terminal']==3 for v in [holder,low,route]) and holder['barrier_slots']==3 and after['accel_worker_finishes']-before['accel_worker_finishes']==3 and after['accel_worker_grants']-before['accel_worker_grants']==3 and after['accel_used_slots']==0)
        put(trial/'ordering.json',dict(verified=ok,overlap=overlap,order_pass=ordered,baseline=before,final=after,route=route,holder=holder,waiting=low))
        if not ok:raise RuntimeError('Measured order failed; evidence saved')
        outcomes.append([v['near_pixels'] for v in jobs])
finally:
    mask(0)
assert outcomes[0]==outcomes[1]
put(out/'comparison.json',dict(same_image=imghash,same_foreground_counts=outcomes[0],verified=True,returned_mask=counters()['ablation']))
subprocess.run([sys.executable,'-Bu',str(work.parent/'D2-hwaccel-verification/release.py'),str(guest),'--fault-only'],check=True)
