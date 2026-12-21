"""Isolated native StarryOS StopExecution handoff experiment, stop-worker-slot-v68."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
import stage_stop_af_eager_v64 as previous
from stage_stop_worker_v10 import MODULE, test
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once, ATOMIC_REV
REV = 'stop-worker-slot-v68'


def patch(text):
    # _motion_slot remains held until the worker has finished. Exactly one
    # producer may publish one item. Primitive locks may be released by a
    # different thread. A release before acquire is retained without polling.
    text=once(text,'        self._motion_inbox = queue.SimpleQueue()', '''        self._motion_item = None
        self._motion_door = threading.Lock()
        self._motion_door.acquire()''')
    text=once(text,'            args, at, accepted = self._motion_inbox.get()', '''            sleeping_cpu = time.thread_time_ns()
            self._motion_door.acquire()
            args, at, accepted = self._motion_item
            self._motion_item = None''')
    text=once(text,'            at["wake"] = time.time_ns()', '''            at["wake"] = time.time_ns()
            at["takeMono"] = time.monotonic_ns()
            at["takeTid"] = threading.get_native_id()
            at["takeCPU"] = time.thread_time_ns()
            at["sleepCPU"] = sleeping_cpu
            at["singleSlot"] = int(self._motion_door.locked() and self._motion_slot.locked() and self._motion_item is None)''')
    text=once(text,'            accepted.set()', '''            at["signalBegin"] = time.monotonic_ns()
            accepted.set()
            at["signalEnd"] = time.monotonic_ns()
            at["signalCPU"] = time.thread_time_ns()''')
    text=once(text,'''            timing = {"received": received, "queued": time.time_ns()}
            self._motion_inbox.put(((task_id, index, input_data, cancel_event), timing, accepted))
            if accepted.wait(0.005):''','''            timing = {"received":received,"producer":threading.get_native_id()}
            timing["putCPU"]=time.thread_time_ns()
            timing["queued"]=time.time_ns()
            timing["putBegin"]=time.monotonic_ns()
            self._motion_item = ((task_id, index, input_data, cancel_event), timing, accepted)
            self._motion_door.release()
            timing["putEnd"]=time.monotonic_ns()
            timing["postedCPU"]=time.thread_time_ns()
            timing["waitBegin"]=time.monotonic_ns()
            if accepted.wait(0.005):''')
    text=once(text,'                timing["dequeueTimedOut"] = time.time_ns()', '''                timing["dequeueTimedOut"] = time.time_ns()
            timing["waitEnd"]=time.monotonic_ns()
            timing["producerEnd"]=threading.get_native_id()
            timing["observedCPU"]=time.thread_time_ns()''')
    compile(text,MODULE,'exec')
    return text

def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json')
    image=dest/'seed.img'
    assert sha(image)==v['top_sha256'] and image.stat().st_ino==v['image_inode'] and str(image)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
    assert v['worker_68_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
    assert v['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert len(v['chain'])==len(parent['chain'])==2 and v['chain'][-1]['format']=='raw' and Path(v['chain'][-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
    change=dict(before=sha(dest/'original.py'),after=sha(dest/'task_manager.py'))
    assert change['before']==parent['modules'][MODULE]['after']!=change['after']
    assert (dest/'task_manager.py').read_text()==patch((dest/'original.py').read_text())
    for k in ('modules','stop_modules','measurement_modules'):
        assert v[k]==dict(parent[k],**{MODULE:change})
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert v[k]==parent[k]
    return v

def stage(work,group='joint'):
    assert __debug__ and group=='joint'
    q=work.resolve()/'ce-validation'
    atomic=read(q/ATOMIC_REV/group/'seal.json')
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    assert sha(base)==parent['top_sha256']
    dest=q/REV/group
    dest.mkdir(parents=True,exist_ok=False)
    new=dest/'task_manager.py'
    original=q/'stop-worker-nice-v47'/group/'task_manager.py'
    assert sha(original)==parent['modules'][MODULE]['after']
    (dest/'original.py').write_bytes(original.read_bytes())
    new.write_text(patch(original.read_text()))
    test(new.read_text())
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        path=root+"/"+MODULE
        assert debug("cat "+path)==original.read_bytes()
        debug("rm "+path,True)
        debug("write "+str(new)+" "+path,True)
        cache=str(Path(path).parent/"__pycache__/task_manager.cpython-313.pyc")
        if debug("stat "+cache):debug("rm "+cache,True)
        assert not debug("stat "+cache) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(parent["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,worker_68_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
