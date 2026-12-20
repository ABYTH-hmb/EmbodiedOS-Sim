"""One scoped read connection for location snapshot and post-request observation."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_pair_v91 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-locate-channel-v92"
NAMES=("object_perception","mujoco")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def before_hash(a,k):
    if k=='object_perception':return "6b9bb69435014c7dfd0899cd6249166b207e273975c90b5b1572d0c205869a7b"
    return a['modules'][k]['after']
def transform(k,text):
    if k=='object_perception':
        start=text.index("        first = self.sdk.state.scene_snapshot()")
        stop=text.index("            item = _resolve(",start)
        part=text[start:stop]
        assert part.count('decision = authorize')==1
        # Keep the observed object resolution in its original branch, outside the link.
        replacement='''        from contextlib import nullcontext
        with (self.sdk.sensors.backend.location_reads() if task_name=="LocateObject" else nullcontext()):
'''+''.join('    '+s if s.strip() else s for s in part.splitlines(True))+'        if task_name == "LocateObject":\n'
        return once(text,part,replacement)
    assert k=='mujoco'
    text=once(text,'class MujocoBackend:',"from contextlib import contextmanager as _contextmanager\n\nclass _LocateLink:\n    \"\"\"One caller, one snapshot and one post-request depth read. Never retry.\"\"\"\n    def __init__(self, backend, invocation):\n        from http.client import HTTPConnection, HTTPSConnection\n        import threading\n        self.tid = threading.get_native_id()\n        self.inv = invocation\n        self.source = (backend.endpoint, backend.robot_id, backend._scene_instance_id)\n        parsed = urllib.parse.urlsplit(backend.endpoint)\n        if parsed.scheme not in (\"http\", \"https\") or not parsed.hostname or not invocation:\n            raise ValueError(\"Invalid location transport\")\n        typ = HTTPSConnection if parsed.scheme == \"https\" else HTTPConnection\n        self.connection = typ(parsed.hostname, parsed.port, timeout=backend.timeout_seconds)\n        self.prefix = parsed.path.rstrip(\"/\")\n        self.trace = dict(tid=self.tid, invocation=invocation, requests=[])\n        self.bound = None\n\n    def fetch(self, backend, path):\n        from http.client import HTTPException\n        from time import monotonic_ns, thread_time_ns\n        import threading\n        rows = self.trace[\"requests\"]\n        if (threading.get_native_id() != self.tid or len(rows) > 1 or\n                self.source != (backend.endpoint, backend.robot_id, backend._scene_instance_id)):\n            raise BackendUnavailable(\"Unexpected location transport identity\")\n        if not rows:\n            scene = urllib.parse.quote(self.source[2], safe=\"\")\n            if path != f\"/api/v1/scene-instances/{scene}/snapshot\":\n                raise BackendUnavailable(\"Location snapshot mismatch\")\n        else:\n            expected = backend._robot_path(\"sensors\",\"camera.depth\",\"frames\",\"latest\",\"content\")\n            query = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query,strict_parsing=True)\n            if (path.partition(\"?\")[0] != expected or query != {\"motion_generation\":[str(self.gen)],\"motion_command\":[self.inv+\":locate\"]}\n                    or self.connection.sock is None or self.connection.sock is not self.bound):\n                raise BackendUnavailable(\"Location observation binding mismatch\")\n        item = dict(reused=bool(rows),begin_ns=monotonic_ns(),cpu0_ns=thread_time_ns())\n        rows.append(item)\n        try:\n            self.connection.request(\"GET\",self.prefix+path,headers={\"Content-Type\":\"application/json\",\"Accept\":\"application/json\"})\n            item.update(sent_ns=monotonic_ns(),sent_cpu_ns=thread_time_ns())\n            response = self.connection.getresponse()\n            item.update(headers_ns=monotonic_ns(),headers_cpu_ns=thread_time_ns())\n            payload = response.read()\n            item.update(body_ns=monotonic_ns(),body_cpu_ns=thread_time_ns(),status=response.status,\n                        length=len(payload),end_tid=threading.get_native_id())\n        except (OSError, HTTPException) as exc:\n            raise BackendUnavailable(\"Location read failed\") from exc\n        if response.status != 200:\n            if response.status == 409:\n                try:\n                    err = json.loads(payload).get(\"error\",{})\n                except (ValueError, AttributeError):\n                    err = {}\n                if isinstance(err,dict) and (err.get(\"code\")==\"generation_mismatch\" or \"generation\" in str(err.get(\"message\",\"\")).lower()):\n                    raise GenerationMismatch(\"Location scene changed\")\n            raise BackendRequestError(f\"Runtime location request failed ({response.status})\")\n        if not item[\"reused\"]:\n            raw = json.loads(payload)\n            if (raw[\"instance_id\"] != self.source[2] or response.will_close or self.connection.sock is None):\n                raise BackendUnavailable(\"Snapshot session changed\")\n            self.gen = raw[\"generation\"]\n            self.bound = self.connection.sock\n        return response,payload\n\n"+'\nclass MujocoBackend:')
    text=once(text,'    _alignment_get = ',"    _locate_get = _ContextVar(\"read_location_once\", default=None)\n\n    @_contextmanager\n    def location_reads(self):\n        from r1pro_abilities.managed_gate import SCOPE\n        task, inv = SCOPE.get()\n        if task != \"LocateObject\" or self._locate_get.get() is not None or self._alignment_get.get() is not None:\n            raise BackendUnavailable(\"Invalid location invocation\")\n        link = _LocateLink(self,inv)\n        mark = self._locate_get.set(link)\n        try:\n            yield\n        finally:\n            self._locate_get.reset(mark)\n            link.connection.close()\n\n"+'    _alignment_get = ')
    text=once(text,'            read = self._alignment_get.get()', '''            link = self._locate_get.get()
            if link is not None:
                return link.fetch(self,path)
            read = self._alignment_get.get()''')
    text=once(text,'                               single_staged=staged is not None,','''                               **({"locate_wire":self._locate_get.get().trace} if self._locate_get.get() is not None else {}),
                               single_staged=staged is not None,''')
    return text

def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a["top_sha256"]=="bb172dc20a8deba35a18cad754d6b0f595c415ba8ac40ff96a04f04c877df137"
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=(w/'postcompare/s4-v92a/object_perception.before.py' if k=='object_perception' else w/'ce-validation/fixed-route-wire-v88/joint/mujoco.py')
        assert sha(f)==before_hash(a,k)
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
            p=root+('/semantic_robot_sdk_r1pro/backends/' if k=='mujoco' else '/r1pro_abilities/handlers/')+f.name
            before=digest(debug('cat '+p))
            assert before==before_hash(a,k)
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
    expected={k:dict(before=before_hash(a,k),after=digest(t.encode())) for k,t in prepare(w,a,b).items()}
    assert v['fixed_changes']==expected
    for key in ('modules','measurement_modules','stop_modules'):
        assert v[key]==dict(a[key],**{k:x for k,x in expected.items() if k in a[key]})
    return v
