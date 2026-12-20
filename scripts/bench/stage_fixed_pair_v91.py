"""Lossless paired observation on an acknowledged connection. Keep both native camera publications."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_route_v88 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-pair-deflate-v91"
NAMES=("managed_depth_pair","managed_clearance_transport")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text):
    if k=="managed_depth_pair":
        text=once(text, 'def acquire(backend,', '''def unpack_observation(response, wire):
    import hashlib, zlib
    begin = monotonic_ns()
    h = response.headers
    limit = 16 * 1024 * 1024
    size = int(h["X-Pair-Size"])
    if not (h["Content-Encoding"] == "deflate" and 0 < size <= limit
            and 0 < len(wire) == int(h["Content-Length"]) <= limit):
        raise ValueError("Invalid paired observation framing")
    decoder = zlib.decompressobj()
    plain = decoder.decompress(wire, size + 1)
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(plain) != size:
        raise ValueError("Incomplete or excess observation data")
    digest = hashlib.sha256(plain).hexdigest()
    if digest != h["X-Pair-Digest"]:
        raise ValueError("Observation digest mismatch")
    return plain, dict(wire_bytes=len(wire), raw_bytes=len(plain), digest=digest,
                       encode_ns=int(h["X-Pair-Encode-Ns"]), decode_ns=monotonic_ns()-begin)

def acquire(backend,''')
        text=once(text, '        response, payload = channel.prepare(generation,command)',
                    '        response, payload = channel.prepare(generation,command)\n        upload_times["pair_wire"] = channel.pair_wire')
        return once(text,'    doc = json.loads(payload)', '''    payload, codec = unpack_observation(response, payload)
    upload_times["pair_codec"] = codec
    doc = json.loads(payload)''')
    assert k=="managed_clearance_transport"
    original='        return self.post(self.backend._robot_path("clearance-observe")+"?"+query,b"",{"X-Clearance-Receipt":self.receipt})'
    text=once(text,original,'''        import threading
        stamp = self.pair_wire = dict(tid=threading.get_native_id(),begin_ns=monotonic_ns(),cpu0_ns=thread_time_ns())
        try:
            stamp["start_ns"] = monotonic_ns()
            return self.request("POST",self.backend._robot_path("clearance-observe")+"?"+query,
                                b"",{"X-Clearance-Receipt":self.receipt,"Accept-Encoding":"deflate"},timings=stamp)
        finally:
            stamp.update(end_tid=threading.get_native_id(),end_ns=monotonic_ns(),cpu1_ns=thread_time_ns())''')
    assert text.count('timings is getattr(self,"route_wire",None)')==3
    return text.replace('timings is getattr(self,"route_wire",None)',
                        '(timings is getattr(self,"route_wire",None) or timings is getattr(self,"pair_wire",None))')

def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a["top_sha256"]=="f5d4ac264958088bcd9a950ef1ca8814578724b25fa26d489e5416f5e1095289"
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=(parent.target(w)if k=='managed_clearance_transport' else w.parents[2]/'platform/guest')/(k+'.py')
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
