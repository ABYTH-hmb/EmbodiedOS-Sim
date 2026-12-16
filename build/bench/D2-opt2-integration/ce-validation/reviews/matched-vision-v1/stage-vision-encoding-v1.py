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
revision='vision-encoding-v1'
idx=31
root=q/revision
origin=q/'vision-cas-v1'
original={'mujoco.py':q/'vision-dispatch-v1/mujoco.py'}
sdk=original['mujoco.py'].read_text()
sdk=sub(sdk,'import http.client','import http.client\nimport hashlib, zlib')
sdk=sub(sdk,'''            conn.request("GET", parsed.path.rstrip("/") + path,
                         headers={"Accept": "application/json", "Content-Type": "application/json"})''','''            opts = {"Accept": "application/json", "Content-Type": "application/json"}
            if path.endswith("/snapshot") and clock is not None and not (rgb or depth):
                opts.update({"Accept-Encoding": "gzip", "X-Native-Vision": "1"})
            conn.request("GET", parsed.path.rstrip("/") + path, headers=opts)''')
sdk=sub(sdk,'        marks.update(snapshot_received=monotonic_ns(), snapshot_bytes=len(payload))\n        raw = json.loads(payload)\n        marks.update(snapshot_decoded=monotonic_ns())','        marks.update(snapshot_received=monotonic_ns(), snapshot_wire_bytes=len(payload),\n                     received_cpu_ns=thread_time_ns())\n        encoding = response.headers.get("Content-Encoding", "identity")\n        if encoding == "gzip":\n            inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)\n            payload = inflater.decompress(payload, 4 * 1024 * 1024 + 1)\n            if (len(payload) > 4 * 1024 * 1024 or not inflater.eof or inflater.unused_data\n                    or inflater.unconsumed_tail or\n                    hashlib.sha256(payload).hexdigest() != response.headers.get("X-Unpacked-SHA256")):\n                raise BackendRequestError("Scene snapshot integrity check failed")\n        elif encoding != "identity":\n            raise BackendRequestError("Unexpected scene snapshot content encoding")\n        marks.update(snapshot_bytes=len(payload), snapshot_encoding=encoding,\n                     snapshot_sha256=hashlib.sha256(payload).hexdigest(),\n                     inflated_ns=monotonic_ns(), inflated_cpu_ns=thread_time_ns())\n        raw = json.loads(payload)\n        marks.update(snapshot_decoded=monotonic_ns(), decoded_cpu_ns=thread_time_ns())')
changes={'semantic_robot_sdk_r1pro/backends/mujoco.py':sdk}
compile(sdk,'sdk','exec')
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
prev=read(dest/'vision-confirm-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r30')
assert any(r['locate_ms']['body']>200 and r['rejects']==1 for r in prev['results'])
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



hook='assert spec.get(\'snapshot_encoding\') and not spec[\'formal\']\napp_source=api.read_text()\nanchor="    app.state.runtime_manager = manager"\nassert app_source.count(anchor)==1\napp_encoded=app_source.replace(anchor,"    # Only the native SDK opts in. Leave all other responses, including the\\n    # browser load, byte-for-byte unchanged. Encode after FastAPI validation.\\n    class NativeSnapshotEncoding:\\n        def __init__(self, app):\\n            self.app = app\\n        async def __call__(self, scope, receive, send):\\n            headers = dict(scope.get(\\"headers\\", ()))\\n            if not (scope[\\"type\\"] == \\"http\\" and scope.get(\\"method\\") == \\"GET\\"\\n                    and scope[\\"path\\"].endswith(\\"/snapshot\\")\\n                    and b\\"/scene-instances/\\" in scope[\\"path\\"].encode()\\n                    and headers.get(b\\"x-native-vision\\") == b\\"1\\"\\n                    and headers.get(b\\"accept-encoding\\") == b\\"gzip\\"):\\n                return await self.app(scope, receive, send)\\n            start = None\\n            async def encoded(message):\\n                nonlocal start\\n                if (message[\\"type\\"] == \\"http.response.start\\" and message[\\"status\\"] == 200\\n                        and b\\"content-encoding\\" not in dict(message[\\"headers\\"])):\\n                    start = message\\n                    return\\n                if start is not None:\\n                    reply, start = start, None\\n                    if message[\\"type\\"] == \\"http.response.body\\" and not message.get(\\"more_body\\"):\\n                        import gzip, hashlib\\n                        body = message[\\"body\\"]\\n                        packed = gzip.compress(body, compresslevel=3, mtime=0)\\n                        if len(packed) < len(body):\\n                            items = [(k,v) for k,v in reply[\\"headers\\"] if k != b\\"content-length\\"]\\n                            items.extend([(b\\"content-encoding\\", b\\"gzip\\"),\\n                                          (b\\"vary\\", b\\"Accept-Encoding, X-Native-Vision\\"),\\n                                          (b\\"content-length\\", str(len(packed)).encode()),\\n                                          (b\\"x-unpacked-sha256\\", hashlib.sha256(body).hexdigest().encode())])\\n                            reply = dict(reply, headers=items)\\n                            message = dict(message, body=packed)\\n                    await send(reply)\\n                await send(message)\\n            await self.app(scope, receive, encoded)\\n    app.add_middleware(NativeSnapshotEncoding)\\n"+anchor)\ncompile(app_encoded,str(api),\'exec\')\napi.write_text(app_encoded)\nsave(out/\'snapshot-encoding.json\',dict(before=hashlib.sha256(app_source.encode()).hexdigest(),after=sha(api)))\n'
code=swap((w/'vision-bounded-v1-clock.py').read_text(),'spec["revision"]=="vision-cas-v1"','spec["revision"]=="vision-encoding-v1"')
anchor='env=dict(os.environ,PYTHONPATH=str(overlay)'
clock=create(w/'vision-encoding-v1-clock.py',swap(code,anchor,hook+anchor))
launch=create(dest/'vision-encoding-v1-qual.py',swap((dest/'vision-confirm-v1-qual.py').read_text(),'vision-bounded-v1-clock.py','vision-encoding-v1-clock.py'))
files=[clock,launch,Path(__file__),*root.glob('*.py')]
jobs=read(dest/'vision-confirm-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r31'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['parent_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=31,pair=26,directory=name,revision=revision,seed_image=seal['top_sha256'],snapshot_encoding=True,registered=fm.stamp())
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
