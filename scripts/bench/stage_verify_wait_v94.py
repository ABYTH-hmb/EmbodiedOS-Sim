"""Same read-only state GET, periodically recheck readability before decoding the response."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
from stage_stop_trace import DEBUGFS,QIMG
from stage_fixed_locate_v92 import read,sha,digest,once,info
REV="verify-wait-v94"
NAMES=("tool_load","managed_clearance_transport")
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def parent(w):
    d=read(w/'ce-validation/fixed-locate-channel-v92/joint/seal.json')
    assert d['top_sha256']=='d1fb463cb68c79cb20ece7ae2a4f50ce8076c770c796668ff8255f8246c15738'==sha(d['image'])
    return d
def prepare(w,a):
    base=w/'ce-validation'
    tl=base/'fixed-v77-port-v78/joint/tool_load.py'
    ct=base/'fixed-pair-deflate-v91/joint/managed_clearance_transport.py'
    assert all(sha(p)==a['modules'][p.stem]['after']for p in (tl,ct))
    step='        response, raw = channel.request("GET", path, None, timings=timings)'
    src=once(tl.read_text(),step,'''        if field == "verify_state_reads" and last_socket is not None and last_socket is channel.connection.sock:
            channel.load_wait_deadline = trace.info["load_deadline_ns"]
'''+step)
    assert src.split('def _wait_for_tool_load')[1]==tl.read_text().split('def _wait_for_tool_load')[1]
    code=once(ct.read_text(),'class ClearanceTransport:','def _load_response_wait(sock, timings, deadline_ns):\n    # Recheck readability of the same request, never send a new one.\n    # Use finite waits inside both the original I/O and admission windows.\n    import select\n    start = monotonic_ns()\n    cpu = thread_time_ns()\n    limit = sock.gettimeout()\n    if limit is not None:\n        deadline_ns = min(deadline_ns, start + int(limit * 1e9))\n    checks = 0\n    ready = False\n    worst_ns = 0\n    while True:\n        before = monotonic_ns()\n        remaining = deadline_ns - before\n        if remaining <= 0:\n            break\n        readable, _, _ = select.select([sock], [], [], min(remaining, 50000000) / 1e9)\n        checks += 1\n        worst_ns = max(worst_ns, monotonic_ns() - before)\n        if readable:\n            ready = True\n            break\n    end = monotonic_ns()\n    timings["load_wait"] = dict(begin=start, end=end, loops=checks, ready=ready, max_ns=worst_ns,\n                                cpu_ns=thread_time_ns()-cpu, ceiling_ns=deadline_ns)\n    if limit is not None:\n        left = limit - (end-start)/1e9\n        if left <= 0:\n            raise TimeoutError("Timed out waiting for the original state response")\n        sock.settimeout(left)\n    return limit\n\n\nclass ClearanceTransport:')
    patch='''            wait_limit = getattr(self, "load_wait_deadline", None)
            if wait_limit is None:
                response = self.connection.getresponse()
            else:
                assert method == "GET" and data is None and timings is not None and path.endswith("/state")
                sock = self.connection.sock
                limit = _load_response_wait(sock, timings, wait_limit)
                try:
                    response = self.connection.getresponse()
                finally:
                    if limit is not None and self.connection.sock is sock:
                        sock.settimeout(limit)'''
    code=once(code,'            response = self.connection.getresponse()',patch)
    assert code.replace(patch,'            response = self.connection.getresponse()').split('class ClearanceTransport:')[1]==ct.read_text().split('class ClearanceTransport:')[1]
    ast.parse(src);ast.parse(code)
    return dict(tool_load=src,managed_clearance_transport=code)
def stage(w):
    a=parent(w)
    modules=prepare(w,a)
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
            p=root+'/r1pro_abilities/'+f.name
            before=digest(debug('cat '+p))
            assert before==a['modules'][k]['after']
            debug('rm '+p,True)
            debug('write '+str(f)+' '+p,True)
            cache=str(Path(p).parent)+'/__pycache__/'+k+'.cpython-313.pyc'
            if debug('stat '+cache):debug('rm '+cache,True)
            assert not debug('stat '+cache) and debug('cat '+p)==f.read_bytes()
            hashes[k]=dict(before=before,after=sha(f))
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/providers/local_kinematics.py'))==a['original_solver_sha256']
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/backends/mujoco.py'))==a['modules']['mujoco']['after']
        subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,image],check=True)
        subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','raw','-b',Path(a['chain'][-1]['filename']).resolve(),image],check=True)
        subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',image,raw],check=True)
    seal=dict(a,top_sha256=sha(image),image=str(image),image_inode=image.stat().st_ino,chain=info(image),
              bytes_allocated=image.stat().st_blocks*512,pair_revision=REV,pair_builder=sha(__file__),
              fixed_parent=a["top_sha256"],fixed_reference=a["fixed_reference"],fixed_changes=hashes)
    for key in ('modules','measurement_modules','stop_modules'):
        seal[key]=dict(a[key],**{k:v for k,v in hashes.items() if k in a[key]})
    with (dest/'seal.json').open('x') as f:json.dump(seal,f,indent=2)
    return verify(w)

def verify(w):
    a=parent(w);d=target(w);v=read(d/'seal.json');img=d/'seed.img'
    assert v['pair_builder']==sha(__file__) and v['pair_revision']==REV
    assert v['image']==str(img) and v['top_sha256']==sha(img) and v['image_inode']==img.stat().st_ino
    assert v['fixed_parent']==a['top_sha256'] and v['fixed_reference']==a['fixed_reference']
    changes={'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','stop_modules','pair_revision','pair_builder','fixed_parent','fixed_changes'}
    assert set(v)==set(a) and all(v[k]==a[k] for k in a.keys()-changes)
    assert Path(info(img)[-1]['filename']).resolve()==Path(a['chain'][-1]['filename']).resolve()
    assert set(v['fixed_changes'])==set(NAMES)
    for k,content in prepare(w,a).items():
        path=d/(k+'.py')
        assert content==path.read_text() and v['fixed_changes'][k]==dict(before=a['modules'][k]['after'],after=sha(path))
    for key in ('modules','measurement_modules','stop_modules'):
        assert v[key]==dict(a[key],**{k:v['fixed_changes'][k] for k in NAMES if k in a[key]})
    return v
