"""Record depth delivery inside the original request interval, even on refusal."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_close_v79 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-depth-wire-v81"
NAMES=("managed_clearance_transport","managed_placement","managed_gate")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text):
    if k=="managed_placement":
        text=once(text,'    previous = None','''    import time, threading
    previous = None
    wire = {}''')
        text=once(text,'        phase = {}','''        phase = {}
        if kind == "depth":
            if wire or channel.connection.sock is not None:
                raise FrameRejected("Alignment depth requires its own connection")
            wire.update(tid=threading.get_native_id(), begin_ns=sent,
                        cpu0_ns=time.thread_time_ns(),chunks=[])
            phase = wire''')
        text=once(text,'    scope = backend._alignment_get.set(request)','''    request.alignment_wire = wire
    scope = backend._alignment_get.set(request)''')
        return once(text,'        current = channel.connection.sock','''        current = channel.connection.sock
        if kind == "depth":
            wire.update(end_ns=received,cpu1_ns=time.thread_time_ns(),
                        end_tid=threading.get_native_id(),payload=len(body))''')
    if k=="managed_clearance_transport":
        text=once(text,'            self.connection.request(method, self.prefix+path, body=data,','''            probe = timings is not None and "chunks" in timings
            if probe:
                self.connection.connect()
                timings["connected_ns"] = monotonic_ns()
            self.connection.request(method, self.prefix+path, body=data,''')
        return once(text,'            raw = response.read()','''            if probe and response.status == 200 and not response.chunked and response.length is not None:
                from http.client import IncompleteRead
                wanted = timings["content_length"] = response.length
                parts = []
                remaining = wanted
                while remaining:
                    block = response.read1(remaining)
                    timings["chunks"].append((monotonic_ns(), len(block)))
                    if not block:
                        raise IncompleteRead(b"".join(parts),remaining)
                    remaining -= len(block)
                    parts.append(block)
                raw = b"".join(parts)
                if not response.isclosed():
                    response.close()
            else:
                raw = response.read()''')
    assert k=="managed_gate"
    return once(text,'        policy = json.loads(CONFIG.read_text()) if CONFIG.exists() else {"mode": "kernel"}','''        if where == "placement-alignment":
            captured = backend._alignment_get.get()
            e["alignment_wire"] = getattr(captured, "alignment_wire", {})
        policy = json.loads(CONFIG.read_text()) if CONFIG.exists() else {"mode": "kernel"}''')
def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a['top_sha256']=='74ec58a217b01f9346c46484b1ade5ebab33c51b480a0cb20a577ad4381d70dd'
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=(parent.target(w) if k=="managed_clearance_transport" else parent.parent.target(w))/(k+".py")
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
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/backends/mujoco.py'))==a['modules']['mujoco']['after']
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
