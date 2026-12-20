"""Receive one lossless paired stream while retaining both original clocks and admission gates."""
from pathlib import Path
import ast, json, subprocess, tempfile
from stage_stop_trace import DEBUGFS, QIMG
from stage_fixed_locate_v92 import read, sha, digest, once, info
from stage_verify_entry_v112 import verify as parent
REV = 'stream-pair-v120'
NAMES = ('managed_clearance_transport','managed_depth_pair')

def target(w):
    return w.resolve() / 'ce-validation' / REV / 'joint'

BODY120='            if (timings is not None and timings is getattr(self,"pair_wire",None)\n                    and response.status == 200 and response.getheader("X-Pair-Stream") == "zlib-pair-1"):\n                if not response.chunked or response.getheader("Content-Length") is not None:\n                    raise BackendUnavailable("Unexpected pair stream framing")\n                prefix = int(response.getheader("X-Pair-Prefix"))\n                if not 0 < prefix <= 16777216:\n                    raise BackendUnavailable("Invalid depth prefix length")\n                parts = []\n                total = 0\n                while True:\n                    block = response.read1(min(65536,16777216 + 65 - total))\n                    if not block:\n                        break\n                    total += len(block)\n                    if total > 16777216 + 64:\n                        raise BackendUnavailable("Oversized pair stream")\n                    if total >= prefix and "prefix_ns" not in timings:\n                        timings["prefix_ns"] = monotonic_ns()\n                    parts.append(block)\n                if not response.isclosed() or total <= prefix + 64:\n                    raise BackendUnavailable("Incomplete pair stream")\n                raw = b"".join(parts)\n                timings["prefix_bytes"] = prefix\n                timings["parts"] = len(parts)\n            elif probe and response.status == 200 and not response.chunked and response.length is not None:'
DECODE120='    if h.get("X-Pair-Stream") == "zlib-pair-1":\n        import struct\n        if len(wire) <= 64 or len(wire) > limit+64 or not response.chunked or h.get("Content-Length") is not None:\n            raise ValueError("Invalid streamed pair length")\n        magic,size,packed,prefix,encode_ns,served,digest = struct.unpack(">4sIIIQQ32s",wire[-64:])\n        if not (magic==b"EP01" and 0<size<=limit and 0<prefix<packed==len(wire)-64\n                and int(h["X-Pair-Prefix"])==prefix and encode_ns>0 and served>0):\n            raise ValueError("Invalid streamed pair footer")\n        decoder = zlib.decompressobj()\n        plain = decoder.decompress(wire[:-64],size+1)\n        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail\n                or len(plain)!=size or hashlib.sha256(plain).digest()!=digest):\n            raise ValueError("Invalid streamed observation content")\n        return plain,dict(wire_bytes=len(wire),raw_bytes=size,digest=digest.hex(),\n                          wire_sha=hashlib.sha256(wire).hexdigest(),served_ns=served,prefix_bytes=prefix,\n                          encode_ns=encode_ns,decode_ns=monotonic_ns()-begin,protocol="zlib-pair-1")'
def prepare(w,a):
    orig=w/'ce-validation'
    paths=[orig/'release-reader-v97/joint/managed_clearance_transport.py', orig/'fixed-pair-deflate-v91/joint/managed_depth_pair.py']
    assert all(sha(p)==a['modules'][k]['after'] for k,p in zip(NAMES,paths))
    transport,pair=[p.read_text()for p in paths]
    transport=once(transport,'            if probe and response.status == 200 and not response.chunked and response.length is not None:',BODY120)
    pair=once(pair,'    size = int(h["X-Pair-Size"])',DECODE120+'\n    size = int(h["X-Pair-Size"])')
    pair=once(pair,'    served = int(response.headers["X-Semantic-Served-Mono-Ns"])','    served = codec["served_ns"] if codec.get("protocol")=="zlib-pair-1" else int(response.headers["X-Semantic-Served-Mono-Ns"])')
    ast.parse(transport);ast.parse(pair)
    return dict(zip(NAMES,[transport,pair]))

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
