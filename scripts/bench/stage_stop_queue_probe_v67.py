"""Isolated native StarryOS StopExecution handoff experiment, stop-queue-probe-v67."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
import stage_stop_af_eager_v64 as previous
from stage_stop_worker_v10 import MODULE, test
from stage_stop_trace import QIMG, DEBUGFS, SRC, read, sha, once, ATOMIC_REV
REV = 'stop-queue-probe-v67'


def patch(text):
    text=once(text,'    def _motion_stop_loop(self):',"    @staticmethod\n    def _switch_marks(timing):\n        import re\n        point = time.monotonic_ns()\n        timing[\"traceRead\"] = point\n        try:\n            with open(\"/sys/kernel/debug/tracing/events/sched/sched_switch/enable\",\"wb\",buffering=0) as gate:\n                timing[\"traceOff\"]=gate.write(b\"0\")\n            with open(\"/sys/kernel/debug/tracing/trace\",\"rb\") as source:\n                data=source.read()\n            owners={}\n            rows=[]\n            for line in data.splitlines():\n                m=re.search(rb\"prev_tid=(\\d+) next_tid=(\\d+) prev_state=(\\d+) ready_ns=(\\d+) handoff_ns=(\\d+)\",line)\n                if not m:continue\n                left,right,reason,ready,handoff=map(int,m.groups())\n                try:\n                    identity=int(line.split(None,1)[0].rsplit(b\"-\",1)[1])\n                except (IndexError,ValueError):identity=0\n                if identity>0:owners[left]=identity\n                rows.append((left,right,reason,ready,handoff))\n            timing[\"traceRows\"]=len(rows)\n            timing[\"traceLast\"]=max((row[4] for row in rows),default=0)\n            timing[\"traceFirst\"]=min((row[4] for row in rows),default=0)\n            targets=(timing[\"producer\"],timing[\"takeTid\"])\n            hits=0\n            for left,right,reason,ready,handoff in rows:\n                prev_tid=owners.get(left,0)\n                next_tid=owners.get(right,0)\n                if prev_tid not in targets and next_tid not in targets: continue\n                if not (timing[\"probeOn\"]<=handoff<=timing[\"takeMono\"]+20000000):continue\n                for name,val in zip((\"from\",\"to\",\"reason\",\"eligible\",\"onCPU\"),(prev_tid,next_tid,reason,ready,handoff)):\n                    timing[name+str(hits)]=val\n                hits+=1\n                if hits>=36:break\n            timing[\"probeHits\"]=hits\n        except (KeyError,OSError,ValueError,IndexError) as e:\n            timing[\"traceErr\"]=getattr(e,\"errno\",None) or -1\n"+'\n    def _motion_stop_loop(self):')
    text=once(text,'            args, at, accepted = self._motion_inbox.get()', '''            sleeping_cpu = time.thread_time_ns()
            args, at, accepted = self._motion_inbox.get()''')
    text=once(text,'            at["wake"] = time.time_ns()', '''            at["wake"] = time.time_ns()
            at["takeMono"] = time.monotonic_ns()
            at["takeTid"] = threading.get_native_id()
            at["takeCPU"] = time.thread_time_ns()
            at["sleepCPU"] = sleeping_cpu''')
    text=once(text,'            accepted.set()', '''            at["signalBegin"] = time.monotonic_ns()
            accepted.set()
            at["signalEnd"] = time.monotonic_ns()
            at["signalCPU"] = time.thread_time_ns()''')
    text=once(text,'                at.update(evidence)', '''                at.update(evidence)
                if at.get("traceEnabled")==1:
                    self._switch_marks(at)''')
    text=once(text,'            timing = {"received": received, "queued": time.time_ns()}', '''            timing = {"received":received,"producer":threading.get_native_id(),"traceEnabled":0}
            import os
            if os.path.exists("/dev/embodied"):
                try:
                    with open("/sys/kernel/debug/tracing/events/sched/sched_switch/enable","wb",buffering=0) as gate:
                        timing["traceEnabled"]=gate.write(b"1")
                except OSError as e: timing["gateErr"]=e.errno
            timing["probeOn"]=time.monotonic_ns()
            timing["putCPU"]=time.thread_time_ns()
            timing["queued"]=time.time_ns()
            timing["putBegin"]=time.monotonic_ns()''')
    text=once(text,'            if accepted.wait(0.005):','''            timing["putEnd"]=time.monotonic_ns()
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
    assert v['worker_67_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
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
              top_sha256=sha(image),chain=chain,pair_revision=REV,worker_67_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
