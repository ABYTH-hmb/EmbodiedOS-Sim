"""Own a guest buffer-pressure process for one diagnostic, with timestamped host evidence."""
import fcntl
import hashlib
import http.server
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import threading
import time
from urllib.parse import urlsplit, parse_qs



def _wait_for_console(conn):
    """Confirm a complete shell command before sending the one-shot launcher."""
    started=time.monotonic_ns()
    for attempt in (1,2):
        marker=("S4READY"+secrets.token_hex(10)).encode("ascii")
        # A console echo contains quotes and cannot count as this reply.
        conn.sendall(b"\x15echo '"+marker+b"'\n")
        data=b""
        deadline=time.monotonic()+4
        while time.monotonic()<deadline and len(data)<262144:
            try:
                chunk=conn.recv(8192)
            except socket.timeout:
                break
            if not chunk:
                raise RuntimeError("Guest console disconnected before pressure staging")
            data+=chunk
            if marker in data.split(b"\n")[:-1] or marker+b"\r" in data.split(b"\n")[:-1]:
                # ash queries the terminal position when returning to the prompt.
                # Match the guard used by the existing receipt reader.
                ack=time.monotonic_ns()
                time.sleep(.55)
                return dict(sync_attempts=attempt,started_ns=started,ack_ns=ack)
    raise RuntimeError("No complete guest shell response before pressure staging")


class GuestPressure:
    """Collect a single guest workload through the private console and loopback relay."""
    def qualified(self,data):
        raise NotImplementedError
    def fully_released(self,last):
        raise NotImplementedError

    def __init__(self,guest,trial,*,reuse_pending=False):
        self.reuse_pending=reuse_pending
        self.guest=guest
        self.directory=trial/self.directory_name
        self.resources={}
        self.activation=None
        self.armed=threading.Event()
        self.first_qualified=None
        self.directory.mkdir()
        self.ready=threading.Event()
        self.stop=threading.Event()
        self.terminal=threading.Event()
        self.last={}
        self.server=None
        self.thread=None

    def probe_bytes(self):
        return Path(__file__).with_name(self.program).read_bytes()

    def __enter__(self):
        probe=self.probe_bytes()
        checksum=hashlib.sha256(probe).hexdigest()
        (self.directory/"probe-source.py").write_bytes(probe)
        retry_option=" --retry-pending" if self.reuse_pending else ""
        prefix="/"+secrets.token_hex(12)
        remote="/tmp/s4buf-"+prefix[1:13]
        source=json.loads(Path("build/bench/D2-S3-ik-diagnostics-20261209/planned-input.json").read_text())["source"]
        base=source.split("/semantic_robot_sdk_r1pro/")[0]
        owner=self
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def send(self,body):
                self.send_response(200)
                self.send_header("Content-Length",str(len(body)))
                if self.request_version=="HTTP/0.9":
                    self.wfile.write(body)
                    return
                # Only the isolated BatchPlanning class is imported from this module.
                self._headers_buffer.append(b"\r\n")
                head=b"".join(self._headers_buffer)
                self._headers_buffer=[]
                begin=time.monotonic_ns()
                sent=False
                try:
                    self.wfile.write(head+body)
                    sent=True
                finally:
                    end=time.monotonic_ns()
                    if body in (b"go",b"wait",b"stop"):
                        with (owner.directory/"control-response.jsonl").open("a")as stream:
                            stream.write(json.dumps(dict(begin_ns=begin,end_ns=end,submitted=sent,
                                response=body.decode("ascii"),head_bytes=len(head),body_bytes=len(body)))+"\n")
            def do_GET(self):
                uri=urlsplit(self.path)
                if uri.path==prefix+"/armed" and owner.activation is not None:
                    if not owner.armed.is_set():
                        (owner.directory/"armed.json").write_text(json.dumps(dict(host_received_ns=time.monotonic_ns())))
                        owner.armed.set()
                    reply=b"stop" if owner.stop.is_set() else b"go" if owner.activation.is_set() else b"wait"
                    self.send(reply)
                    if reply==b"stop":owner.terminal.set()
                    return
                if uri.path.startswith(prefix+"/") and uri.path[len(prefix):] in owner.resources:
                    self.send(owner.resources[uri.path[len(prefix):]])
                    return
                if uri.path in (prefix+"/probe",prefix+"/launch",prefix+"/process-exit"):
                    route=uri.path.rsplit("/",1)[1]
                    event=dict(event=route,host_received_ns=time.monotonic_ns())
                    if route=="process-exit":
                        event["returncode"]=int(parse_qs(uri.query)["rc"][0])
                    with (owner.directory/"bootstrap.jsonl").open("a") as out:
                        out.write(json.dumps(event)+"\n")
                    self.send({"probe":probe,"launch":launcher.encode(),"process-exit":b"ok"}[route])
                    if route=="process-exit" and event["returncode"]!=0:
                        owner.terminal.set()
                    return
                if uri.path!=prefix+"/progress":self.send_error(404);return
                data=json.loads(parse_qs(uri.query)["sample"][0])
                data["host_received_ns"]=time.monotonic_ns()
                with (owner.directory/"samples.jsonl").open("a") as out:out.write(json.dumps(data)+"\n")
                owner.last=data
                if not owner.ready.is_set() and owner.qualified(data):
                    owner.first_qualified=data
                    owner.ready.set()
                self.send(b"stop" if owner.stop.is_set() else b"go")
                if data["phase"] in ("released","error"):owner.terminal.set()
        self.server=http.server.HTTPServer(("127.0.0.1",0),Handler)
        url=f"http://10.0.2.2:{self.server.server_port}{prefix}"
        wait_gate=""
        if self.activation is not None:
            wait_gate=(f'while :; do gate="$(wget -qO - {url}/armed)" || exit 3; '
                       'case "$gate" in go) break ;; stop) exit 0 ;; wait) sleep .2 ;; *) exit 4 ;; esac; done; ')
        launcher=(f"set -e\nmkdir {remote}\nwget -qO {remote}/probe.py {url}/probe\n"
                  f"echo '{checksum}  {remote}/probe.py' | sha256sum -c - >/dev/null\n"
                  f"(rc=0; {wait_gate}LD_LIBRARY_PATH=/opt/embodied-platform/glibc PYTHONPATH={shlex.quote(base)} "
                  f"/opt/embodied-platform/python/bin/python3 {remote}/probe.py {url}/progress{retry_option} || rc=$?; "
                  f'if [ "$rc" -ne 0 ]; then wget -qO - "{url}/process-exit?rc=$rc"; fi) '
                  f">{remote}/run.log 2>&1 </dev/null &\n")
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        try:
            channel=self.guest/"run/console.sock"
            pid=int((self.guest/"run/pid").read_text())
            assert os.fsencode(channel) in (Path("/proc")/str(pid)/"cmdline").read_bytes()
            command=f"wget -qO {remote}.sh {url}/launch && sh {remote}.sh"
            with (self.guest/"run/receipt-audit.lock").open("a") as lock, socket.socket(socket.AF_UNIX) as conn:
                fcntl.flock(lock,fcntl.LOCK_EX)
                conn.settimeout(4)
                conn.connect(str(channel))
                sync=_wait_for_console(conn)
                sync["send_begin_ns"]=time.monotonic_ns()
                for i in range(0,len(command),16):
                    conn.sendall(command[i:i+16].encode())
                    time.sleep(.02)
                conn.sendall(b"\n")
                sync["send_end_ns"]=time.monotonic_ns()
                with (self.directory/"console-sync.json").open("x") as output:
                    json.dump(sync,output,indent=2)
                if self.activation is None:
                    self.wait_ready(time.monotonic()+60)
                else:
                    deadline=time.monotonic()+60
                    while not self.armed.is_set() and not self.terminal.is_set() and time.monotonic()<deadline:
                        self.armed.wait(.2)
                    if not self.armed.is_set():raise RuntimeError("Guest bootstrap failed to stage "+self.directory_name)
        except BaseException:
            self.close()
            raise
        return self

    def wait_ready(self,deadline):
        while not self.ready.is_set() and not self.terminal.is_set() and time.monotonic()<deadline:
            self.ready.wait(.2)
        if not self.ready.is_set():
            raise RuntimeError("Guest workload did not reach its measured readiness condition: "+self.directory_name)
        pid=int((self.guest/"run/pid").read_text())
        checksum=hashlib.sha256((self.directory/"probe-source.py").read_bytes()).hexdigest()
        with (self.directory/"start.json").open("x") as output:
            json.dump(dict(guest_pid=pid,guest_program_sha256=checksum,first_qualified=self.first_qualified),output,indent=2)

    def close(self):
        self.stop.set()
        self.terminal.wait(12)
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        released=bool(self.terminal.is_set() and self.last.get("phase")=="released" and
                      self.fully_released(self.last))
        (self.directory/"end.json").write_text(json.dumps(dict(terminal_received=self.terminal.is_set(),
                released=released,last=self.last),indent=2))
        return released

    def __exit__(self,typ,value,tb):
        released=self.close()
        if not released and typ is None:raise RuntimeError("Guest workload cleanup was not acknowledged: "+self.directory_name)

class BufferPressure(GuestPressure):
    directory_name="background-buffer"
    program="s4_buffer_guest.py"

    def qualified(self,data):
        return data["phase"]=="holding" and data["acquired"]>0 and data["held_bytes"]>0 and data["edquot"]>0

    def fully_released(self,last):
        return last["acquired"]==last["released"] and last["held_bytes"]==0


class BatchPlanning(GuestPressure):
    directory_name="background-planning"
    program="s4_batch_guest.py"

    def __init__(self,guest,trial,snapshot,scene,robot,baseline,batch_size):
        super().__init__(guest,trial)
        self.started_workers=set()
        self.observed_wait=False
        config=dict(scene=scene, generation=snapshot["generation"], robot_id=robot, batch_size=batch_size,
                    endpoints=[g["pose"]["position_m"][:2] for g in baseline["route_goals"]])
        if len(config["endpoints"])!=2 or snapshot.get("instance_id",scene)!=scene:
            raise ValueError("Real scene and two reference stations required")
        model={k:snapshot[k] for k in ("generation","objects","coordinate_frame") if k in snapshot}
        for path,doc,name in [("/input",config,"input.json"),
                              ("/api/v1/scene-instances/"+scene+"/snapshot",model,"map-snapshot.json")]:
            content=json.dumps(doc,separators=(",",":")).encode()
            (self.directory/name).write_bytes(content)
            self.resources[path]=content

    def qualified(self,data):
        for event in data.get("events",[]):
            if event.get("terminal")==3 and event.get("reaped") and event.get("paths",0)>0:
                self.started_workers.add(event["worker"])
                self.observed_wait |= bool(event.get("last_queued_ns"))
        return len(self.started_workers)==2 and self.observed_wait

    def fully_released(self,last):
        return last.get("joined") and last.get("jobs",0)>0

class CpuContention(GuestPressure):
    directory_name="background-cpu"
    program="s4_cpu_guest.py"

    def probe_bytes(self):
        import inspect
        from common import _cpu_hog
        original=inspect.getsource(_cpu_hog).encode()
        (self.directory/"original-cpu-loop.py").write_bytes(original)
        template=super().probe_bytes()
        assert template.count(b"# ORIGINAL_CPU_HOG")==1
        return template.replace(b"# ORIGINAL_CPU_HOG",original)

    def qualified(self,data):
        first={r["worker"]:r for r in data.get("initial",[])}
        current=data.get("workers",[])
        return (len(first)==len(current)==4 and {r["worker"] for r in current}==set(range(4)) and
                all(r["batches"]>first[r["worker"]]["batches"] and r["cpu_ns"]>first[r["worker"]]["cpu_ns"] for r in current))

    def fully_released(self,last):
        return last.get("joined") and len(last.get("workers",[]))==4 and all(r["final"] for r in last["workers"])
