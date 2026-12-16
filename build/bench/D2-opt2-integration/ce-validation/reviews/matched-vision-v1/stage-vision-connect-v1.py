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
revision='vision-connect-v1'
idx=23
root=q/revision
origin=q/'vision-journal-v1'
sdk0=q/'vision-cost-v2/mujoco.py'
svc=sub((origin/'service.py').read_text(),'        self.sdk = sdk','''        self.sdk = sdk
        self._scene_backend = None
        if role == AbilityRole.OBJECT_PERCEPTION:
            backend = getattr(self.sdk.sensors, "backend", None)
            if hasattr(backend, "prepare_scene_connection"):
                self._scene_backend = backend
                backend.prepare_scene_connection()''')
svc=sub(svc,'    def close(self) -> None:', '''    def close(self) -> None:
        if self._scene_backend is not None:
            self._scene_backend._take_scene_standby(discard=True)''')
sdk=sub(sdk0.read_text(),'        self._vision_local = threading.local()', '''        self._vision_local = threading.local()
        self._scene_lock = threading.Lock()
        self._scene_standby = None''')
sdk=sub(sdk,'    def _vision_get(', '    def prepare_scene_connection(self):\n        """Open only a TCP socket. Never send a scene request ahead of LocateObject."""\n        from time import monotonic_ns\n        parsed = urllib.parse.urlsplit(self.endpoint)\n        if parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password:\n            return\n        conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=self.timeout_seconds)\n        try:\n            conn.connect()\n        except (OSError, http.client.HTTPException):\n            conn.close()\n            return\n        with self._scene_lock:\n            old = self._scene_standby\n            self._scene_standby = (self.endpoint, monotonic_ns(), conn)\n        if old:\n            old[2].close()\n\n    def _take_scene_standby(self, discard=False):\n        import select\n        with self._scene_lock:\n            entry, self._scene_standby = self._scene_standby, None\n        if entry:\n            endpoint, ready, candidate = entry\n            try:\n                if (not discard and self.endpoint == endpoint and candidate.sock is not None\n                        and not select.select([candidate.sock], [], [], 0)[0]):\n                    return candidate, ready\n            except (OSError, ValueError):\n                pass\n            candidate.close()\n        return None, 0\n\n'+'    def _vision_get(')
sdk=sub(sdk,'        reuse = conn is not None and conn.sock is not None','''        ready_ns = 0
        if path.endswith("/snapshot") and not rgb and not depth:
            conn, ready_ns = self._take_scene_standby()
        reuse = conn is not None and conn.sock is not None''')
sdk=sub(sdk,'                clock["request_begin"] = monotonic_ns()','''                clock["standby_ns"] = ready_ns
                clock["request_begin"] = monotonic_ns()''')
changes={'r1pro_abilities/service.py':svc,'semantic_robot_sdk_r1pro/backends/mujoco.py':sdk}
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
                    assert prior==digest(origin/local.name if local.name=='service.py' else sdk0),(side,key,prior)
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
prev=read(dest/'vision-journal-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r22')
assert all(r['locate_ms']['request']>100 and r['sensor_journal']['mode']=='wal' for r in prev['results'])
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


clock=create(w/'vision-connect-v1-clock.py',swap((w/'vision-journal-v1-clock.py').read_text(),'spec["revision"]=="vision-journal-v1"','spec["revision"]=="vision-connect-v1"'))
launch=create(dest/'vision-connect-v1-qual.py',swap((dest/'vision-journal-v1-qual.py').read_text(),'vision-journal-v1-clock.py','vision-connect-v1-clock.py'))
files=[clock,launch,Path(__file__),*root.glob('*.py')]
jobs=read(dest/'vision-journal-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r23'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=23,pair=18,directory=name,revision=revision,seed_image=seal['top_sha256'],standby_socket=True,registered=fm.stamp())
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
