"""Move creation of the ordinary motion stop worker to task registration.
No command, receipt, admission check or physics is moved to the host.
While busy, the original per-request thread remains the compatibility path.
"""
import os,sys,tempfile,hashlib,subprocess,json
from pathlib import Path
import stage_stop_trace as old
import stage_stop_target_v9 as previous
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once
REV='stop-worker-v10'
MODULE='ability_py/task_manager.py'

def patch(body):
    body=once(body,'import threading\n','import threading\nimport queue\nimport time\nimport json\n')
    body=once(body,'        self.lock = threading.Lock()','''        self.lock = threading.Lock()
        self._motion_worker = None
        self._motion_slot = threading.Lock()
        self._motion_inbox = queue.SimpleQueue()''')
    body=once(body,'            self.task_registry.update(tasks)','''            self.task_registry.update(tasks)
            names = {getattr(t, "_task_name", "") for t in self.task_registry.values()}
            if (self._motion_worker is None and "FollowRoute" in names
                    and "StopExecution" in names):
                worker = threading.Thread(target=self._motion_stop_loop, daemon=True,
                                          name="motion-stop")
                worker.start()
                self._motion_worker = worker

    def _motion_stop_loop(self):
        ready = time.time_ns()
        while True:
            args, at = self._motion_inbox.get()
            at["wake"] = time.time_ns()
            at["ready"] = ready
            try:
                self._execute_task(*args)
            finally:
                at["end"] = time.time_ns()
                try:
                    item = dict(Part="motionWorker", ID=args[2].get("invocation_id"),
                                At=at, task=args[0], tid=threading.get_native_id())
                    with open("/tmp/embodied-ability-stop-trace.jsonl", "a") as trace:
                        trace.write(json.dumps(item) + "\\n")
                except (OSError, TypeError, ValueError, AttributeError):
                    pass
                finally:
                    ready = time.time_ns()
                    self._motion_slot.release()
''')
    body=once(body,'        if index not in self.task_registry:', '''        received = time.time_ns()
        if index not in self.task_registry:''')
    body=once(body,'        thread = threading.Thread(','''        # Only placement of the worker changes. The real pending task and its
        # unique cancellation event already exist. Never enqueue a second copy.
        worker = self._motion_worker
        if (worker is not None and getattr(self.task_registry[index], "_task_name", None) == "StopExecution"
                and worker.is_alive() and self._motion_slot.acquire(blocking=False)):
            with self.lock:
                self.task_threads[task_id] = worker
            self._motion_inbox.put(((task_id, index, input_data, cancel_event),
                                    {"received": received, "queued": time.time_ns()}))
            return {"task_id": task_id}

        thread = threading.Thread(''')
    compile(body,MODULE,'exec')
    return body


def test(text):
    # Run a fresh process so the test cannot leave a daemon in the builder.
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        mod=tmp/'ability_py';mod.mkdir()
        (mod/'__init__.py').touch()
        (mod/'task_interface.py').write_text('class TaskInterface: pass\n')
        (mod/'task_manager.py').write_text(text.replace('/tmp/embodied-ability-stop-trace.jsonl',str(tmp/'trace')))
        test_body=r'''
from ability_py.task_manager import TaskManager
import threading,time,json
from pathlib import Path
class Handler:
    def __init__(self,name):
        self._task_name=name
        self.called=[]
        self.hold=threading.Event()
        self.enter=threading.Event()
    def execute(self,d):
        self.called.append((d["invocation_id"],threading.get_native_id()))
        if d.get("hold"):
            self.enter.set()
            assert self.hold.wait(2)
        if d.get("bad"):raise ValueError("validation")
        return {"value": d["invocation_id"]}
m=TaskManager()
stop=Handler("StopExecution")
route=Handler("FollowRoute")
m.register_tasks({1:route,2:stop})
thread=m._motion_worker
assert thread and thread.is_alive()
m.register_tasks({1:route,2:stop})
assert m._motion_worker is thread
def finish(key):
    limit=time.monotonic()+3
    while time.monotonic()<limit:
        row=m.get_task_info(key)
        if row["status"]!="running":return row
        time.sleep(.001)
    raise RuntimeError("timeout")
a=m.start_task(2,dict(invocation_id="one",hold=True))["task_id"]
assert stop.enter.wait(2) and m.get_task_info(a)["status"]=="running"
b=m.start_task(2,dict(invocation_id="two"))["task_id"]
assert a!=b and finish(b)["status"]=="completed" and stop.called[1][1]!=thread.native_id
assert m.cancel_task(a)
stop.hold.set()
assert finish(a)["status"]=="cancelled"
assert m._motion_slot.acquire(timeout=1)
m._motion_slot.release()
c=m.start_task(2,dict(invocation_id="bad",bad=True))["task_id"]
assert finish(c)["status"]=="failed"
assert m._motion_slot.acquire(timeout=1)
m._motion_slot.release()
d=m.start_task(2,dict(invocation_id="good"))["task_id"]
assert finish(d)["payload"]["value"]=="good"
assert m._motion_slot.acquire(timeout=1)
m._motion_slot.release()
e=m.start_task(1,dict(invocation_id="route"))["task_id"]
assert finish(e)["status"]=="completed" and route.called[0][1]!=thread.native_id
assert [k for k,_ in stop.called]==["one","two","bad","good"]
assert [v for k,v in stop.called if k!="two"]==[thread.native_id]*3
events=[json.loads(x) for x in Path("trace").read_text().splitlines()]
assert [v['ID']for v in events]==["one","bad","good"]
assert all(e['At']['queued']<=e['At']['wake']<=e['At']['end'] for e in events)
m2=TaskManager();m2.register_tasks({2:stop})
assert m2._motion_worker is None
print('PASS motion task identity, reuse, overlap, cancellation, failure, recovery and route isolation')
'''
        subprocess.run([sys.executable,'-B','-c',test_body],cwd=tmp,check=True)


def verify(work,group,parent):
    dest=work.resolve()/'ce-validation'/REV/group
    seal=read(dest/'seal.json')
    image=dest/'seed.img'
    atomic=parent
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    name=MODULE
    assert atomic==read(dest.parents[1]/old.ATOMIC_REV/group/'seal.json')
    assert parent['verified'] and sha(base)==parent['top_sha256']==seal['worker_parent'] and atomic['top_sha256']==seal['pair_parent']
    assert seal['pair_builder']==sha(Path(__file__)) and seal['pair_revision']==REV
    assert sha(image)==seal['top_sha256'] and image.stat().st_ino==seal['image_inode'] and str(image)==seal['image']
    assert seal['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(seal['chain'][1]['filename']).resolve()==base.resolve()
    change=dict(before=sha(dest/'original.py'),after=sha(dest/'task_manager.py'))
    assert change['before']!=change['after'] and name not in parent['modules']
    assert (dest/'task_manager.py').read_text()==patch((dest/'original.py').read_text())
    for k in ('modules','stop_modules','measurement_modules'):
        assert seal[k]==dict(parent[k],**{name:change})
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256','modules','stop_modules','measurement_modules'}:
        assert parent[k]==seal[k]
    return seal


def stage(work,group):
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    q=work.resolve()/'ce-validation'
    atomic=read(q/old.ATOMIC_REV/group/'seal.json')
    inode_reader_kernel(work.resolve(),group,atomic,atomic['control_kernel'])
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    assert sha(base)==parent['top_sha256']
    dest=q/REV/group
    dest.mkdir(exist_ok=False)
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name=MODULE
    new=dest/'task_manager.py'
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        for path in [root+"/"+MODULE]:
            original=debug("cat "+path)
            assert original and name not in parent['modules']
            (dest/'original.py').write_bytes(original)
            before=hashlib.sha256(original).hexdigest()
            new.write_text(patch(original.decode()))
            test(new.read_text())
            debug("rm "+path,True)
            debug("write "+str(new)+" "+path,True)
            cache=str(Path(path).parent/"__pycache__/task_manager.cpython-313.pyc")
            if debug("stat "+cache):debug("rm "+cache,True)
            assert not debug("stat "+cache) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,worker_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print(group,seal["top_sha256"][:14],flush=True)


if __name__=='__main__':
    os.umask(0o077)
    w=Path(sys.argv[1]).resolve()
    target=w/'ce-validation'/REV
    assert (w/'ce-validation/reviews/matched-empty-stop-v9/failure-01-reconciled.json').is_file()
    target.mkdir(exist_ok=False)
    for group in ('independent','joint'):
        stage(w,group)
