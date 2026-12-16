from pathlib import Path
import sys, os, json, subprocess, time, hashlib, tempfile
from contextlib import ExitStack
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from run_formal_motion import full_lock, qemu_pids
from audit_carry_windows import persist
from stage_pilot_reports import QIMG, DEBUGFS
os.umask(0o077)
w=Path('build/bench/D2-opt2-integration')
b=w.parent
q=w/'ce-validation'
d=Path('scripts/bench')
dest=q/'reviews/matched-vision-v1'
read=lambda f:json.loads(f.read_text())
sha=lambda data:hashlib.sha256(data).hexdigest()
digest=lambda f:sha(f.read_bytes())
src=dest/'v6-source'
base_site=read(b/'D2-S3-ik-diagnostics-20261209/planned-input.json')['source'].split('/semantic_robot_sdk_r1pro/')[0]
def sub(text,a,b):
    assert text.count(a)==1,(a[:70],text.count(a))
    return text.replace(a,b,1)
def create(f,s):
    if f.suffix=='.py':
        compile(s,str(f),'exec')
    if not f.exists():
        with f.open('x') as out:out.write(s)
    assert f.read_text()==s
revision='vision-worker-v1'
idx=27
root=q/revision
origin=q/'vision-dispatch-v1'
base=dest/'ability-queue-baseline'
original={'service.py':origin/'service.py','task_server.py':base/'task_server.py','task_manager.py':base/'task_manager.py'}
service=original['service.py'].read_text()
service=sub(service,'                backend.prepare_scene_connection()', '''                backend.prepare_scene_connection()
                # No invocation or reserved budget is taken on the idle worker.
                from ability_py.task_manager import task_manager
                task_manager.prepare_locate()''')
service=sub(service,'            self._scene_backend._vision_local.dispatch_cost = trace','''            from ability_py.task_manager import dispatch_marks
            trace["handoff"] = getattr(dispatch_marks, "current", None)
            self._scene_backend._vision_local.dispatch_cost = trace''')
server=original['task_server.py'].read_text()
server=sub(server,'from flask import Flask, request, jsonify','from time import monotonic_ns\nfrom flask import Flask, request, jsonify')
server=sub(server,'def start_task():\n    try:', 'def start_task():\n    arrived = monotonic_ns()\n    try:')
server=sub(server,'result = task_manager.start_task(task_type, input_data)','result = task_manager.start_task(task_type, input_data, arrived=arrived)')
manager=original['task_manager.py'].read_text()
manager=sub(manager,'import threading','import threading\nfrom time import monotonic_ns\n\ndispatch_marks = threading.local()')
manager=sub(manager,'        self.lock = threading.Lock()', '''        self.lock = threading.Lock()
        self.locate_slot = None

    def prepare_locate(self):
        # One untouched Python thread per paired-frame locate. The callback,
        # registration, status transitions and cancellation remain unchanged.
        with self.lock:
            if self.locate_slot is not None:
                return
            slot = {"signal": threading.Event()}
            def receive():
                slot["ready"] = monotonic_ns()
                slot["signal"].wait()
                task_id, index, data, cancel, marks = slot["job"]
                marks.update(worker_enter=monotonic_ns(), ready=slot["ready"],
                             tid=threading.get_native_id())
                dispatch_marks.current = marks
                try:
                    self._execute_task(task_id, index, data, cancel)
                finally:
                    dispatch_marks.current = None
                    self.prepare_locate()
            worker = threading.Thread(target=receive, daemon=True)
            worker.start()
            self.locate_slot = (slot, worker)''')
manager=sub(manager,'    def start_task(self, index: int, input_data: dict) -> dict:', '''    def start_task(self, index: int, input_data: dict, *, arrived=None) -> dict:
        manager_enter = monotonic_ns()
        paired = (arrived is not None and isinstance(input_data, dict)
                  and isinstance(input_data.get("capture_ref"), dict)
                  and bool(input_data.get("invocation_id")))''')
manager=sub(manager,'            self.task_cancellation[task_id] = cancel_event','''            self.task_cancellation[task_id] = cancel_event
            if paired and self.locate_slot is not None:
                slot, worker = self.locate_slot
                self.locate_slot = None
                self.task_threads[task_id] = worker
                marks = dict(task_id=task_id, invocation=input_data["invocation_id"],
                             request_enter=arrived, manager_enter=manager_enter)
                slot["job"] = (task_id, index, input_data, cancel_event, marks)
                marks["signal"] = monotonic_ns()
                slot["signal"].set()
                return {"task_id": task_id}''')
manager=sub(manager,'            result = task_handler.execute(input_data)','''            handoff = getattr(dispatch_marks, "current", None)
            if handoff is not None:
                handoff["execute"] = monotonic_ns()
            result = task_handler.execute(input_data)''')
changes={'r1pro_abilities/service.py':service,'ability_py/task_server.py':server,'ability_py/task_manager.py':manager}
def run():
    with ExitStack() as stack:
        full_lock(stack)
        assert not list(qemu_pids())
        root.mkdir()
        inputs={}
        for key,code in changes.items():
            local=(root/Path(key).name).resolve()
            create(local,code)
            inputs[key]=local
        for side in ('independent','joint'):
            parent=read(origin/side/'seal.json')
            base=Path(parent['image']).resolve()
            assert parent['verified'] and digest(base)==parent['top_sha256']
            path=(root/side).resolve()
            path.mkdir()
            image=path/'seed.img'
            with tempfile.TemporaryDirectory(dir=path) as tmp:
                raw=Path(tmp)/'source.raw'
                subprocess.run([QIMG,'convert','-f','qcow2','-O','raw',base,raw],check=True)
                def debug(line,write=False):
                    return subprocess.run([DEBUGFS]+(['-w']if write else [])+['-R',line,raw],capture_output=True,check=True).stdout
                delta={}
                for key,local in inputs.items():
                    p=base_site+'/'+key
                    prior=sha(debug('cat '+p))
                    assert prior==digest(original[local.name]),(side,key,prior)
                    debug('rm '+p,True)
                    debug('write '+str(local)+' '+p,True)
                    debug('set_inode_field '+p+' mode 0100644',True)
                    assert sha(debug('cat '+p))==digest(local)
                    delta[Path(key).stem]=dict(before=prior,after=digest(local))
                subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,image],check=True)
                subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','qcow2','-b',base,image],check=True)
                subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',image,raw],check=True)
            chain=json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
            seal=dict(parent,measurement_revision=root.name,image=str(image),image_inode=image.stat().st_ino,top_sha256=digest(image),bytes_allocated=image.stat().st_blocks*512,chain=chain,modules={**parent['modules'],**delta},measurement_modules={**parent['measurement_modules'],**delta},parent_sha256=parent['top_sha256'])
            persist(path/'seal.json',seal)
            print(side,'image verified',flush=True)

st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-dispatch-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r26')
assert all(r['dispatch_ms']['framework']>100 and r['rejects']==1 for r in prev['results'])
run()
sys.path.insert(0,str(w))
import run_formal_motion as fm
def create(p,code):
 compile(code,str(p),'exec')
 if p.exists():assert p.read_text()==code,p
 else:
  with p.open("x")as f:f.write(code)
 return p
def swap(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)



clock=create(w/'vision-worker-v1-clock.py',swap((w/'vision-dispatch-v1-clock.py').read_text(),'spec["revision"]=="vision-dispatch-v1"','spec["revision"]=="vision-worker-v1"'))
launch=create(dest/'vision-worker-v1-qual.py',swap((dest/'vision-dispatch-v1-qual.py').read_text(),'vision-dispatch-v1-clock.py','vision-worker-v1-clock.py'))
files=[clock,launch,Path(__file__),*root.glob('*.py')]
jobs=read(dest/'vision-dispatch-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r27'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=27,pair=22,directory=name,revision=revision,seed_image=seal['top_sha256'],prepared_locate=True,registered=fm.stamp())
 row['source_sha256'].update({str(f):digest(f)for f in files})
 assert not any(p.exists() for p in [b/name, q/'jobs'/(name+'.json'),q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])])
 assert all(digest(Path(p))==h for p,h in row['source_sha256'].items())
assert not list(fm.qemu_pids())
persist(launch.with_suffix('.json'),dict(runs=jobs,formal=False))
with launch.with_suffix('.log').open('x')as out:
 p=subprocess.Popen([sys.executable,'-Bu',str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print(p.pid)

end=time.monotonic()+25
while not (q/'jobs'/(jobs[0]['directory']+'.json')).is_file():
 if p.poll()!=None or time.monotonic()>end:raise RuntimeError('No new registered first guest')
 time.sleep(.4)
with launch.with_suffix('.audit.log').open('x')as out:
 watcher=subprocess.Popen([sys.executable,'-Bu',str(d/'watch_vision_qualification_pair.py'),str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print('watcher',watcher.pid)
