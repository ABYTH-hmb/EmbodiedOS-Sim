"""Isolate read-only single-command polling from physical stop dispatch."""
import os,sys,hashlib,json,tempfile,subprocess,ast
from pathlib import Path
import stage_stop_profile_fd_v45 as previous
import stage_stop_trace as original_sdk
from stage_stop_trace import QIMG,DEBUGFS,SRC,read,sha,once,ATOMIC_REV
REV='stop-read-unlock-v46'
MODULE='execution'
def patch(body):
    body=once(body,'        self._lock = RLock()', '''        self._lock = RLock()
        self._refresh_lane = RLock()
        self._observation = None''')
    body=once(body,'        self._db.close()', '''        with self._refresh_lane, self._lock:
            self._db.close()''')
    body=once(body,'''    def refresh(self, sdk: R1ProSDK, invocation_id: str) -> ExecutionRecord:
        with self._lock:''','''    def refresh(self, sdk: R1ProSDK, invocation_id: str) -> ExecutionRecord:
        # Refresh readers stay serialized. Stop never takes the reader lane.
        with self._refresh_lane, self._lock:''')
    body=once(body,'''            try:
                feedback = list(sdk.commands.feedback(record.command_id))
                command = sdk.commands.get(record.command_id)
            except BackendUnavailable:''','''            optimistic = (
                self._private_stop_wal and not self._db.in_transaction
                and record.status in (ExecutionStatus.RUNNING, ExecutionStatus.ACCEPTED)
                and record.invocation_id == invocation_id
                and record.command_id == invocation_id + ":command"
                and tuple(command_ids) == (record.command_id,)
            )
            try:
                if optimistic:
                    import time
                    cmd = record.command_id
                    # Retain both the object and its fields. A stop, observation
                    # update or replacement invalidates the entire response.
                    def snapshot(item):
                        return (item.invocation_id, item.command_id, item.command_ids,
                                item.request_digest, item.status, item.phase,
                                item.updated_at, item.feedback_cursor)
                    before = snapshot(record)
                    watch = dict(begin=time.time_ns(), done=0, feedback=0, result=0)
                    self._observation = (invocation_id, cmd, watch)
                    failure = None
                    self._lock.release()
                    try:
                        feedback = list(sdk.commands.feedback(cmd))
                        watch["feedback"] = time.time_ns()
                        command = sdk.commands.get(cmd)
                        watch["result"] = time.time_ns()
                    except (BackendUnavailable, KeyError, RobotSDKError) as error:
                        failure = error
                    finally:
                        self._lock.acquire()
                        watch["done"] = time.time_ns()
                    current = self._require(invocation_id)
                    if current is not record or snapshot(current) != before:
                        return current
                    if failure is not None:
                        raise failure
                else:
                    feedback = list(sdk.commands.feedback(record.command_id))
                    command = sdk.commands.get(record.command_id)
            except BackendUnavailable:''')
    body=once(body,'''                f1_at["lock"] = f1_time.time_ns()''','''                f1_at["lock"] = f1_time.time_ns()
                f1_at["splitReader"] = 1
                last = self._observation
                if last and last[0] == invocation_id and last[1] == invocation_id + ":command":
                    f1_at["readBegin"] = last[2]["begin"]
                    f1_at["readDone"] = last[2]["done"]
                    f1_at["readFeedback"] = last[2]["feedback"]
                    f1_at["readResult"] = last[2]["result"]
                    f1_at["readPending"] = int(not last[2]["done"])''')
    return body

def test(text):
    import types,threading,enum,unittest.mock
    import io
    compile(text,'execution.py','exec')
    def load():
        # Host Python 3.8 substitutes the external SDK types only. The guest
        # image below always receives the original imports and type definitions.
        class FakeError(Exception):pass
        mod=types.ModuleType('_registry_v30')
        mod.RobotSDKError=FakeError
        mod.BackendUnavailable=type("Timeout",(FakeError,),{})
        mod.CommandState=enum.Enum("CommandState",{k:k.lower() for k in
            "ACCEPTED RUNNING STOPPED SUCCEEDED FAILED INTERRUPTED UNKNOWN CANCELLED".split()},type=str)
        sys.modules[mod.__name__]=mod
        test_text=text[:text.index('from semantic_robot_sdk_core import')]+text[text.index('def _now()'):]
        test_text=test_text.replace('from enum import StrEnum','from enum import Enum\nclass StrEnum(str,Enum): pass')
        exec(compile(test_text,'execution.py','exec'),mod.__dict__)
        return mod
    api=load()
    for outcome in ('running','timeout','missing','changed','clean','failed_hold'):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'state.db'
            out=io.StringIO()
            class Sink(io.StringIO):
                def __exit__(self,*a): pass
            out=Sink()
            with unittest.mock.patch('builtins.open',return_value=out):
                r=api.ExecutionRegistry(path)
                rec=api.ExecutionRecord('ONE','FollowRoute','digest','navigate','ONE:command','base',
                                        api.ExecutionStatus.RUNNING,.3,'running')
                r._records['ONE']=rec;r._save(rec)
                start=threading.Event();finish=threading.Event();done=threading.Event()
                calls=[];errors=[]
                def feedback(cmd):
                    assert cmd=='ONE:command'
                    start.set()
                    assert finish.wait(3)
                    if outcome=='timeout':raise api.BackendUnavailable()
                    if outcome=='missing':raise KeyError(cmd)
                    return []
                ns=types.SimpleNamespace
                def stop(cmd):
                    calls.append(cmd)
                    return ns(status=api.CommandState.STOPPED,progress=.4,reason='ok')
                sdk=ns(commands=ns(feedback=feedback,get=lambda c: ns(status=api.CommandState.RUNNING,progress=.6)),
                       safety=ns(stop_and_hold=stop),state=ns(snapshot=lambda:ns(in_hold=outcome!='failed_hold')))
                def run(fn):
                    try:fn()
                    except BaseException as e:errors.append(e)
                def halt():
                    r.stop(sdk,'ONE','test')
                    done.set()
                th=threading.Thread(target=run,args=(lambda:r.refresh(sdk,'ONE'),))
                th.start();assert start.wait(2)
                try:
                    if outcome=='changed':
                        assert r._lock.acquire(timeout=1)
                        try:
                            rec.feedback_cursor=5;r._save(rec)
                        finally:r._lock.release()
                    elif outcome!='clean':
                        st=threading.Thread(target=run,args=(halt,));st.start()
                        assert done.wait(2),errors
                        st.join()
                        assert calls==['ONE:command']
                finally:finish.set();th.join(4)
                assert not th.is_alive() and not errors,errors
                if outcome=='changed':assert rec.feedback_cursor==5 and rec.progress==.3
                elif outcome=='clean':assert rec.progress==.6 and not calls
                else:
                    expect=api.ExecutionStatus.INTERRUPTED if outcome=='failed_hold' else api.ExecutionStatus.STOPPED
                    assert rec.status==expect and rec.progress==.4
                    assert json.loads(out.getvalue().splitlines()[-1])['At']['readPending']==1
                r.close()
                again=api.ExecutionRegistry(path);saved=again._require('ONE')
                assert saved.status==rec.status and saved.feedback_cursor==rec.feedback_cursor
                again.close()
    print('PASS stop during read, missing, timeout, stale cursor, normal read, unconfirmed hold, durable reload',flush=True)

def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json')
    image=dest/'seed.img'
    assert sha(image)==v['top_sha256'] and image.stat().st_ino==v['image_inode'] and str(image)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
    assert v['read_unlock_parent']==parent['top_sha256'] and v['pair_parent']==atomic['top_sha256']
    assert v['chain']==json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
    assert Path(v['chain'][1]['filename']).resolve()==Path(parent['image']).resolve()
    change=dict(before=sha(dest/'original.py'),after=sha(dest/'execution.py'))
    assert change['before']==parent['modules'][MODULE]['after']!=change['after']
    assert (dest/'execution.py').read_text()==patch((dest/'original.py').read_text())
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
    new=dest/'execution.py'
    original=q/'stop-snapshot-v8'/group/'execution.py'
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
        path=root+"/"+original_sdk.PY_PATHS[MODULE]
        assert debug("cat "+path)==original.read_bytes()
        debug("rm "+path,True)
        debug("write "+str(new)+" "+path,True)
        cache=str(Path(path).parent/"__pycache__/execution.cpython-313.pyc")
        if debug("stat "+cache):debug("rm "+cache,True)
        assert not debug("stat "+cache) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,read_unlock_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{MODULE:dict(before=sha(original),after=sha(new))})
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    assert verify(work,group,atomic)==seal
    print('verified',group,REV,seal['top_sha256'][:14],flush=True)
