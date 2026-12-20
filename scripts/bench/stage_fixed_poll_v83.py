"""Reuse only the command status GET socket, leaving stop and motion submission untouched."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_wire_v81 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-poll-socket-v83"
NAMES=("mujoco",)
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text):
    assert k=="mujoco"
    text=once(text,'        self._stop_opener = _new_stop_opener()', '''        self._poll_reader = _CommandPoll()
        self._stop_opener = _new_stop_opener()''')
    text=once(text,'''        observed=self._command(
            self._json(
                "GET",
                self._robot_path("commands", urllib.parse.quote(command_id, safe="")),
            )
        )''','''        observed=self._poll_reader.read(self, command_id)''')
    return text+"\n\n"+"class _CommandPoll:\n    \"\"\"One idle read-only connection. No cached command, no replay and no lock over I/O.\"\"\"\n    def __init__(self):\n        import threading\n        self.guard = threading.Lock()\n        self.idle = None\n        self.count = 0\n\n    def read(self, backend, command_id):\n        import os, time, threading, select\n        from r1pro_abilities.managed_clearance_transport import ClearanceTransport\n        start = time.monotonic_ns()\n        cpu = time.thread_time_ns()\n        key = (os.getpid(), backend.endpoint, backend._scene_instance_id, backend.robot_id, command_id)\n        path = backend._robot_path(\"commands\", urllib.parse.quote(command_id, safe=\"\"))\n        with self.guard:\n            previous, self.idle = self.idle, None\n            self.count += 1\n            serial = self.count\n        reused = False\n        ready = None\n        mode = \"fresh\"\n        if previous is not None:\n            old, at, ready, sock, ident, generation = previous\n            mode = \"replaced\"\n            if (key == old and 0 <= start - at <= 2_000_000_000\n                    and sock is not None and ready.connection.sock is sock):\n                try:\n                    reused = not any(select.select([sock], [], [sock], 0)) and sock.fileno() >= 0\n                except (ValueError, OSError):\n                    reused = False\n                mode = \"reuse\" if reused else \"stale\"\n            if not reused:\n                ready.connection.close()\n                ready = None\n        if ready is None:\n            ready = ClearanceTransport(backend, None, None, None)\n            ident = serial\n        receipt = dict(command=command_id, pid=key[0], tid=threading.get_native_id(),\n                       start_ns=start, socket_id=ident, serial=serial, mode=mode)\n        put_back = False\n        try:\n            response, payload = ready.request(\"GET\", path, None, timings=receipt)\n            receipt.update(received_ns=time.monotonic_ns(), size=len(payload), status=response.status)\n            try:\n                value = backend._command(json.loads(payload))\n            except (ValueError, KeyError, TypeError) as problem:\n                raise BackendRequestError(\"Malformed command response\") from problem\n            if value.command_id != command_id or value.robot_id != backend.robot_id:\n                raise BackendRequestError(\"Unmatched command response\")\n            if reused and value.generation != generation:\n                raise GenerationMismatch(\"Command generation changed on a reused socket\")\n            receipt.update(generation=value.generation, state=value.status.value)\n            conn = ready.connection\n            if conn.sock is not None and response.isclosed() and not response.will_close:\n                with self.guard:\n                    if self.idle is None and serial == self.count:\n                        self.idle = (key, time.monotonic_ns(), ready, conn.sock, ident, value.generation)\n                        put_back = True\n            return value\n        finally:\n            if not put_back:\n                ready.connection.close()\n            receipt.update(cpu_ns=time.thread_time_ns()-cpu, end_ns=time.monotonic_ns())\n            block = (json.dumps(receipt, separators=(\",\",\":\"))+\"\\n\").encode()\n            fd = os.open(\"/tmp/embodied-ability-poll-read.jsonl\",\n                         os.O_APPEND|os.O_CREAT|os.O_WRONLY|os.O_CLOEXEC|os.O_NOFOLLOW, 0o600)\n            try:\n                if os.write(fd,block) != len(block):\n                    raise OSError(\"Incomplete command read receipt\")\n            finally:\n                os.close(fd)\n"
def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a['top_sha256']=='0cd3e4463aa01da96457686e293e9bedfd022fc66be974472e8c708c79ce36ce'
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=parent.parent.target(w)/(k+".py")
        assert sha(f)==a["modules"][k]["after"]
        modules[k]=transform(k,f.read_text())
        ast.parse(modules[k])
    return modules
def info(p):return json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',p]))
def stage(w):
    a,b=seeds(w)
    modules=prepare(w,a,b)
    root=read(w.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    dest=target(w);dest.mkdir(parents=True,exist_ok=False)
    image=dest/'seed.img'
    hashes={}
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",a['image'],raw],check=True)
        def debug(cmd,write=False):
            return subprocess.run([DEBUGFS]+(['-w'] if write else [])+['-R',cmd,raw],capture_output=True,check=True).stdout
        for k,src in modules.items():
            f=dest/(k+'.py')
            f.write_text(src)
            p=root+('/semantic_robot_sdk_r1pro/backends/' if k=='mujoco' else '/r1pro_abilities/')+f.name
            before=digest(debug('cat '+p))
            assert before==a['modules'][k]['after']
            debug('rm '+p,True)
            debug('write '+str(f)+' '+p,True)
            cache=str(Path(p).parent)+'/__pycache__/'+k+'.cpython-313.pyc'
            if debug('stat '+cache):debug('rm '+cache,True)
            assert not debug('stat '+cache) and debug('cat '+p)==f.read_bytes()
            hashes[k]=dict(before=before,after=sha(f))
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/providers/local_kinematics.py'))==a['original_solver_sha256']
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/backends/mujoco.py'))==hashes['mujoco']['after']
        subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,image],check=True)
        subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','raw','-b',Path(a['chain'][-1]['filename']).resolve(),image],check=True)
        subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',image,raw],check=True)
    seal=dict(a,top_sha256=sha(image),image=str(image),image_inode=image.stat().st_ino,chain=info(image),
              bytes_allocated=image.stat().st_blocks*512,pair_revision=REV,pair_builder=sha(__file__),
              fixed_parent=a["top_sha256"],fixed_reference=b["top_sha256"],fixed_changes=hashes)
    for key in ('modules','measurement_modules','stop_modules'):
        seal[key]=dict(a[key],**{k:v for k,v in hashes.items() if k in a[key]})
    with (dest/'seal.json').open('x') as f:json.dump(seal,f,indent=2)
    return verify(w)
def verify(w):
    a,b=seeds(w)
    d=target(w);v=read(d/'seal.json')
    p=d/'seed.img'
    assert v['pair_revision']==REV and v['pair_builder']==sha(__file__)
    assert v['fixed_parent']==a['top_sha256'] and v['fixed_reference']==b['top_sha256']
    assert str(p)==v['image'] and p.stat().st_ino==v['image_inode'] and sha(p)==v['top_sha256']
    assert info(p)==v['chain'] and len(v['chain'])==len(a['chain'])==2 and v['chain'][-1]['format']=='raw'
    assert Path(v['chain'][-1]['filename']).resolve()==Path(a['chain'][-1]['filename']).resolve()
    assert all(v[k]==a[k] for k in a.keys()-{'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','stop_modules','pair_revision','pair_builder','fixed_changes','fixed_parent'})
    expected={k:dict(before=a['modules'][k]['after'],after=digest(t.encode())) for k,t in prepare(w,a,b).items()}
    assert v['fixed_changes']==expected
    for key in ('modules','measurement_modules','stop_modules'):
        assert v[key]==dict(a[key],**{k:x for k,x in expected.items() if k in a[key]})
    return v
