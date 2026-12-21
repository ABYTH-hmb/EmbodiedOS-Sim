from stage_fixed_locate_v92 import DEBUGFS,QIMG,read,sha,digest,info
from pathlib import Path
import json,tempfile,subprocess,hashlib
REV="plan-scope-v95"
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def verify(w):
    d=target(w)
    base=read(w/'ce-validation/fixed-locate-channel-v92/joint/seal.json')
    proof=read(w/'postcompare/chain-v95a/rebuild.json')
    v=read(d/'seal.json');img=d/'seed.img'
    name='semantic-server'
    assert v['pair_builder']==sha(__file__) and v['pair_revision']==REV
    assert v['image']==str(img) and v['top_sha256']==sha(img) and v['image_inode']==img.stat().st_ino
    assert v['fixed_parent']==base['top_sha256']==sha(base['image'])
    assert proof['rebuilt']==proof['unchanged_binary']==base['modules'][name]['after']
    assert sha(d.parent/'server/bin/semantic-server')==proof['candidate']
    assert v['fixed_changes']=={name:dict(before=proof['rebuilt'],after=proof['candidate'])}
    changes={'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','stop_modules','pair_revision','pair_builder','fixed_parent','fixed_changes'}
    assert set(v)==set(base) and all(v[k]==base[k] for k in base.keys()-changes)
    assert Path(info(img)[-1]['filename']).resolve()==Path(base['chain'][-1]['filename']).resolve()
    for k in ('modules','stop_modules','measurement_modules'):
        assert v[k]==dict(base[k],**v['fixed_changes'])
    return v
def stage(w):
    w=w.resolve();dest=target(w)
    parent=read(w/'ce-validation/fixed-locate-channel-v92/joint/seal.json')
    assert parent['top_sha256']==sha(parent['image'])=='d1fb463cb68c79cb20ece7ae2a4f50ce8076c770c796668ff8255f8246c15738'
    base=Path(parent['image']);work=w
    dest.mkdir(exist_ok=False)
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name='semantic-server'
    new=dest.parent/'server/bin'/name
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"base.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(cmd,write=False):
            args=[DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw]
            return subprocess.run(args,capture_output=True,check=True).stdout
        for path in ["/opt/embodied-platform/bin/semantic-server"]:
            before=hashlib.sha256(debug("cat "+path)).hexdigest()
            assert before==parent['modules'][name]['after']
            debug("rm "+path,True)
            debug("write "+str(new)+" "+path,True)
            debug("set_inode_field "+path+" mode 0100755",True)
            assert b"0755" in debug("stat "+path) and debug("cat "+path)==new.read_bytes()
        solver=debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(parent["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=dict(parent,image=str(image),image_inode=image.stat().st_ino,bytes_allocated=image.stat().st_blocks*512,
              top_sha256=sha(image),chain=chain,pair_revision=REV,fixed_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)))
    for k in ('modules','stop_modules','measurement_modules'):
        seal[k]=dict(parent[k],**{name:dict(before=before,after=sha(new))})
    seal['fixed_changes']={name:dict(before=before,after=sha(new))}
    with (dest/'seal.json').open('x') as f:json.dump(seal,f,indent=2)
    return verify(w)
