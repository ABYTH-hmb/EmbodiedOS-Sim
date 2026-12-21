"""Measure FollowRoute on the acknowledged channel without a second connection or priority change."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_poll_v83 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-route-wire-v88"
NAMES=("mujoco","managed_clearance_transport")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text):
    if k=='mujoco':
        return once(text,'close_wire=getattr(staged,"close_wire",None))',
            '''close_wire=getattr(staged,"close_wire",None),
                               **({"route_wire":staged.route_wire} if hasattr(staged,"route_wire") else {}))''')
    assert k=='managed_clearance_transport'
    text=once(text,'from time import monotonic_ns','from time import monotonic_ns, thread_time_ns')
    # No chunks/probe flag. Keep the acknowledged connection and original response.read().
    text=once(text,'        if SCOPE.get()[0] != "CloseUntilContact":','''        if SCOPE.get()[0] == "FollowRoute":
            import threading, time
            stamp = self.route_wire = dict(tid=threading.get_native_id(),
                begin_ns=monotonic_ns(), cpu0_ns=time.thread_time_ns())
            try:
                return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt},timings=stamp)
            finally:
                stamp.update(cpu1_ns=time.thread_time_ns(),end_ns=monotonic_ns(),
                             end_tid=threading.get_native_id())
        if SCOPE.get()[0] != "CloseUntilContact":''')
    for mark in ("sent","headers","body"):
        a='            if timings is not None: timings["'+mark+'_ns"] = monotonic_ns()'
        text=once(text,a,a+'\n            if timings is not None and timings is getattr(self,"route_wire",None): timings["'+mark+'_cpu_ns"] = thread_time_ns()')
    return text

def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a["top_sha256"]=="f6133a00f924a36a437c3a7497cc36c491eea574b94de0a76be8c0a6c103a00a"
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=(parent.target(w)if k=='mujoco' else parent.parent.target(w))/(k+'.py')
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
