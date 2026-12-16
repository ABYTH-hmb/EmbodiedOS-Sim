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
revision='vision-http-v1'
idx=17
root=q/revision
sdk=(src/'mujoco.py').read_text()
sdk=sub(sdk,'import urllib.request','import urllib.request\nimport http.client\nimport threading')
sdk=sub(sdk,'self.endpoint = endpoint.rstrip("/")','self.endpoint = endpoint.rstrip("/")\n        self._vision_local = threading.local()')
sdk=sub(sdk,'    def _request(self,',"    def _vision_get(self, path: str, *, rgb: bool = False, depth: bool = False):\n        # Only reuse the RGB connection once, on the same thread, for its paired depth GET.\n        # Scene reads and all commands remain independent. Never retry a failed request.\n        parsed = urllib.parse.urlsplit(self.endpoint)\n        if parsed.scheme != \"http\" or not parsed.hostname or parsed.username or parsed.password:\n            return self._request(\"GET\", path)\n        conn = getattr(self._vision_local, \"pair\", None) if depth else None\n        if depth:\n            self._vision_local.pair = None\n        reuse = conn is not None and conn.sock is not None\n        if not reuse:\n            conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=self.timeout_seconds)\n        keep = False\n        try:\n            conn.request(\"GET\", parsed.path.rstrip(\"/\") + path,\n                         headers={\"Accept\": \"application/json\", \"Content-Type\": \"application/json\"})\n            resp = conn.getresponse()\n            payload = resp.read()\n            if not 200 <= resp.status < 300:\n                if resp.status == 409:\n                    raise GenerationMismatch(\"Runtime rejected stale generation\")\n                raise BackendRequestError(f\"Vision GET rejected: {resp.status}\")\n            resp.vision_reuse = reuse\n            if rgb and not resp.will_close and conn.sock is not None:\n                old = getattr(self._vision_local, \"pair\", None)\n                if old is not None:\n                    old.close()\n                self._vision_local.pair = conn\n                keep = True\n            return resp, payload\n        except (OSError, http.client.HTTPException) as error:\n            raise BackendUnavailable(\"Vision GET failed\") from error\n        finally:\n            if not keep:\n                conn.close()\n\n"+'    def _request(self,')
sdk=sub(sdk,'response, payload = staged.motion_frame(path) if staged is not None else self._request("GET", path)',"""if motion is None and timed and sensor_id in ('camera.rgb','camera.depth'):
            response, payload = self._vision_get(path, rgb=sensor_id=='camera.rgb', depth=sensor_id=='camera.depth')
        else:
            response, payload = staged.motion_frame(path) if staged is not None else self._request("GET", path)""")
sdk=sub(sdk,'return frame, dict(scene=scene, host_capture_ns=capture, host_serve_ns=serve,','return frame, dict(scene=scene, vision_http_reuse=getattr(response,"vision_reuse",False), host_capture_ns=capture, host_serve_ns=serve,')
sdk=sub(sdk,'raw = self._json("GET", f"/api/v1/scene-instances/{instance}/snapshot")','raw = json.loads(self._vision_get(f"/api/v1/scene-instances/{instance}/snapshot")[1])')
changes={'semantic_robot_sdk_r1pro/backends/mujoco.py':sdk}
# More variants are registered separately. Each uses a new read-only seed, generation and trial path.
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
            parent=read(q/'vision-status-v6'/side/'seal.json')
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
                    assert prior==digest(src/local.name),(side,key,prior)
                    debug('rm '+p,True)
                    debug('write '+str(local)+' '+p,True)
                    debug('set_inode_field '+p+' mode 0100644',True)
                    assert sha(debug('cat '+p))==digest(local)
                    delta[local.stem]=dict(before=prior,after=digest(local))
                subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,image],check=True)
                subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','qcow2','-b',base,image],check=True)
                subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',image,raw],check=True)
            chain=json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
            seal=dict(parent,measurement_revision=root.name,image=str(image),image_inode=image.stat().st_ino,top_sha256=digest(image),bytes_allocated=image.stat().st_blocks*512,chain=chain,modules={**parent['modules'],**delta},measurement_modules={**parent['measurement_modules'],**delta},parent_sha256=parent['top_sha256'])
            persist(path/'seal.json',seal)
            print(side,'image verified',flush=True)
    register()
def register():
    assert not list(qemu_pids())
    clock=w/(revision+'-clock.py')
    launch=dest/(revision+'-qual.py')
    create(clock,sub((w/'vision_clock_v11.py').read_text(),'spec["revision"]=="vision-status-v6"','spec["revision"]=="'+revision+'"'))
    batch=sub((dest/'qual-s4-v9.py').read_text(),'vision_clock_v11.py',clock.name)
    create(launch,batch)
    jobs=[]
    for seed in read(dest/'qual-s4-v9.json')['runs']:
        side=seed['side']
        prior=read(q/'vision-status-v6'/side/'seal.json')
        seal=read(root/side/'seal.json')
        assert prior['top_sha256']==seed['seed_image']==seal['parent_sha256'] and seal['kernel']==seed['kernel'] and digest(Path(seal['image']))==seal['top_sha256']
        name=seed['directory'].rsplit('-r',1)[0]+'-r'+str(idx)
        assert not any(f.exists()for f in (b/name,q/'jobs'/(name+'.json'),q/'runs'/(name+'.json'),Path('/tmp/eos-'+name[3:])))
        row=dict(seed,revision=revision,seed_image=seal['top_sha256'],index=idx,pair=idx-5,directory=name)
        row['source_sha256']={str(f):digest(f)for f in [Path(x)for x in seed['source_sha256']]+[clock,launch,Path(__file__),*root.glob('*.py')]}
        jobs.append(row)
    persist(launch.with_suffix('.json'),dict(runs=jobs,formal=False))
    print('registered', [j['directory'] for j in jobs],flush=True)
    with launch.with_suffix('.log').open('x')as out:
        proc=subprocess.Popen([sys.executable,'-Bu',str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
        print('section',proc.pid,flush=True)
run()
