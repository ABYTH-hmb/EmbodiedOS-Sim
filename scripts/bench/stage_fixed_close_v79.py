"""Scope fair scheduling priority to the two simultaneous gripper motion reads only."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_fixed_port_v78 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-close-reader-v79"
NAMES=("managed_clearance_transport","mujoco")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text):
    if k=="managed_clearance_transport":
        return once(text,'        return self.request("GET",path,None,{"X-Clearance-Receipt":self.receipt})',"        if SCOPE.get()[0] != \"CloseUntilContact\":\n            return self.request(\"GET\",path,None,{\"X-Clearance-Receipt\":self.receipt})\n        import os, threading, time\n        first = os.getpriority(os.PRIO_PROCESS,0)\n        part = self.close_wire = dict(tid=threading.get_native_id(), before=first,\n                                      begin_ns=monotonic_ns(),cpu0_ns=time.thread_time_ns())\n        changed = False\n        try:\n            if first == 0:\n                try:\n                    os.setpriority(os.PRIO_PROCESS,0,-5)\n                    changed = True\n                except OSError as e:\n                    part[\"priority_error\"] = e.errno\n            part[\"during\"] = os.getpriority(os.PRIO_PROCESS,0)\n            part[\"start_ns\"] = monotonic_ns()\n            return self.request(\"GET\",path,None,{\"X-Clearance-Receipt\":self.receipt},timings=part)\n        finally:\n            if changed:\n                os.setpriority(os.PRIO_PROCESS,0,first)\n            part.update(after=os.getpriority(os.PRIO_PROCESS,0),end_tid=threading.get_native_id(),\n                        end_ns=monotonic_ns(),cpu1_ns=time.thread_time_ns())\n            if part[\"after\"] != first or part[\"tid\"] != part[\"end_tid\"]:\n                raise BackendUnavailable(\"Depth receiver scheduling restore failed\")")
    assert k=='mujoco'
    return once(text,'                               upload_ack_ns=staged.upload_ack_ns if staged else None)', '''                               upload_ack_ns=staged.upload_ack_ns if staged else None,
                               close_wire=getattr(staged,"close_wire",None))''')
def seeds(w):
    a=parent.verify(w)
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a['top_sha256']=='9b81197b693cdf7bf7cddb2101e2fa8b4cbe0e4d80bf5493bd5e994e070cbadc'
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    modules={}
    for k in NAMES:
        f=(parent.target(w)/'managed_clearance_transport.py' if k!='mujoco' else w/'postcompare/s4-v77a/v77/mujoco.py')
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
