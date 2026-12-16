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
revision='vision-cost-v2'
idx=21
root=q/revision
sdk0=q/'vision-http-v1/mujoco.py'
sdk=sdk0.read_text()
sdk=sub(sdk,'        raw = json.loads(self._vision_get(f"/api/v1/scene-instances/{instance}/snapshot")[1])', '''        from time import monotonic_ns, thread_time_ns
        marks = {"snapshot_begin": monotonic_ns(), "snapshot_cpu_begin": thread_time_ns()}
        self._vision_local.snapshot_marks = marks
        response, payload = self._vision_get(f"/api/v1/scene-instances/{instance}/snapshot")
        marks.update(snapshot_received=monotonic_ns(), snapshot_bytes=len(payload))
        raw = json.loads(payload)
        marks.update(snapshot_decoded=monotonic_ns())''')
sdk=sub(sdk,'        return SceneSnapshot(', '        decoded = SceneSnapshot(')
sdk=sub(sdk,'    def execute_plan(self,', '''        marks.update(snapshot_end=monotonic_ns(), snapshot_cpu_end=thread_time_ns())
        return decoded

    def execute_plan(self,''')
sdk=sub(sdk,'            conn.request("GET", parsed.path.rstrip("/") + path,','''            clock = getattr(self._vision_local, "snapshot_marks", None) if path.endswith("/snapshot") else None
            if clock is not None:
                from time import monotonic_ns
                clock["request_begin"] = monotonic_ns()
            conn.request("GET", parsed.path.rstrip("/") + path,''')
sdk=sub(sdk,'            resp = conn.getresponse()', '''            if clock is not None:
                clock["request_sent"] = monotonic_ns()
            resp = conn.getresponse()
            if clock is not None:
                clock["response_headers"] = monotonic_ns()''')
gate=(src/'managed_gate.py').read_text()
gate=sub(gate,'            from .managed_published_depth import published_depth','''            e["snapshot_cost"] = dict(getattr(backend._vision_local,"snapshot_marks",{}))
            e["publication_begin"] = time.monotonic_ns()
            from .managed_published_depth import published_depth''')
gate=sub(gate,'                                           backend._scene_instance_id, generation)','''                                           backend._scene_instance_id, generation)
            e["publication_end"] = time.monotonic_ns()''')
cap=(src/'sensor_capture.py').read_text()
cap=sub(cap,'        candidates = []','''        from time import monotonic_ns, thread_time_ns
        import json, os
        cost = {"invocation": invocation_id}
        candidates = []''')
cap=sub(cap,'            exchange_path = _publish_frame(','''            if sensor_id=="camera.depth":
                cost.update(publish_begin=monotonic_ns(), cpu_begin=thread_time_ns())
            exchange_path = _publish_frame(''')
cap=sub(cap,'            candidate = {','''            if sensor_id=="camera.depth":
                cost["publish_end"]=monotonic_ns()
            candidate = {''')
cap=sub(cap,'            candidates.append(candidate)','''            if sensor_id=="camera.depth":
                cost["clock_end"]=monotonic_ns()
            candidates.append(candidate)''')
cap=sub(cap,'        return self.succeeded(','''        cost["commit_begin"]=monotonic_ns()
        complete = self.succeeded(''')
cap=sub(cap,'            tuple(observations),\n        )','''            tuple(observations),
        )
        cost.update(commit_end=monotonic_ns(),cpu_end=thread_time_ns())
        payload=(json.dumps(cost,separators=(",",":"))+chr(10)).encode()
        fd=os.open("/tmp/embodied-ability-vision-cost.jsonl",os.O_APPEND|os.O_CREAT|os.O_WRONLY|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
        try:
            if os.write(fd,payload)!=len(payload):
                raise OSError("Incomplete capture cost record")
        finally:
            os.close(fd)
        return complete''')
changes={'semantic_robot_sdk_r1pro/backends/mujoco.py':sdk,'r1pro_abilities/managed_gate.py':gate,'r1pro_abilities/handlers/sensor_capture.py':cap}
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
        ind_src=src/'sensor_capture_independent.py'
        def independent_handler(s):
            return sub(sub(s,'from ..managed_cycles import SENSOR, scheduled\\n'.replace('\\n','\n'),''),'    @scheduled(SENSOR, "CaptureRGBD")\\n'.replace('\\n','\n'),'')
        assert ind_src.read_text()==independent_handler((src/'sensor_capture.py').read_text())
        ind_local=(root/'sensor_capture_independent.py').resolve()
        create(ind_local,independent_handler(cap))
        for side in ('independent','joint'):
            parent=read(q/'vision-result-v1'/side/'seal.json')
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
                    if side=='independent' and key=='r1pro_abilities/handlers/sensor_capture.py':
                        local=ind_local
                    p=base_site+'/'+key
                    prior=sha(debug('cat '+p))
                    assert prior==digest(sdk0 if local.name=='mujoco.py' else src/local.name),(side,key,prior)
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
prev=read(dest/'vision-result-v2-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r20')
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

recv=create(w/'vision_receipts_v14.py',swap((w/'vision_receipts_v11.py').read_text(),'("pilot-vision","accel",','("vision-cost","pilot-vision","accel",'))
mc=(w/'vision_measure_v13.py').read_text().replace("from vision_receipts_v11 import","from vision_receipts_v14 import")
measure=create(w/'vision_measure_v14.py',swap(mc,'("gate","vision","scheduler","pilot-vision")','("gate","vision","scheduler","pilot-vision","vision-cost")'))
clock=create(w/'vision-cost-v2-clock.py',swap(swap((w/'vision-result-v2-clock.py').read_text(),'vision_measure_v13.py','vision_measure_v14.py'),'spec["revision"]=="vision-result-v1"','spec["revision"]=="vision-cost-v2"'))
launch=create(dest/'vision-cost-v2-qual.py',swap((dest/'vision-result-v2-qual.py').read_text(),'vision-result-v2-clock.py','vision-cost-v2-clock.py'))
files=[clock,launch,measure,recv,Path(__file__),*root.glob('*.py')]
jobs=read(dest/'vision-result-v2-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r21'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=21,pair=16,directory=name,revision=revision,seed_image=seal['top_sha256'],camera_cost=True,registered=fm.stamp())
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
