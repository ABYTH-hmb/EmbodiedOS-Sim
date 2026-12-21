"""Reuse the scoped close-depth reader while acquiring a release frame."""
from stage_fixed_locate_v92 import DEBUGFS,QIMG,read,sha,digest,info
from stage_placement_entry_v96 import verify as parent
from pathlib import Path
import tempfile,subprocess,json
REV="release-reader-v97"
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w):
    src=w/'ce-validation/fixed-pair-deflate-v91/joint/managed_clearance_transport.py'
    patch=Path('platform/guest/patches/ability/release-reader.opt-in.patch')
    assert sha(src)=='1b15c20410dab7c2a397ae81f294c5a020ae9152c7cf8e7e3a659f8ea917852f'
    result=subprocess.run(['patch','--batch','--quiet','--fuzz=0','--output=-',str(src),str(patch.resolve())],capture_output=True,check=True).stdout
    compile(result,str(src),'exec')
    return result
def verify(w):
    a=parent(w);d=target(w);img=d/'seed.img';v=read(d/'seal.json')
    assert a['top_sha256']=='af665168dd2d69137a915cec87909437e9ab626e19b4941026a0f1f4fc7ff36c'
    assert v['pair_builder']==sha(__file__) and v['pair_revision']==REV
    assert v['image']==str(img) and v['top_sha256']==sha(img) and v['image_inode']==img.stat().st_ino
    assert v['fixed_parent']==a['top_sha256']==sha(a['image'])
    assert (d/'managed_clearance_transport.py').read_bytes()==prepare(w)
    assert v['fixed_changes']=={'managed_clearance_transport':dict(before=a['modules']['managed_clearance_transport']['after'],after=sha(d/'managed_clearance_transport.py'))}
    changes={'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','pair_revision','pair_builder','fixed_parent','fixed_changes'}
    assert set(v)==set(a) and all(v[k]==a[k] for k in a.keys()-changes)
    assert Path(info(img)[-1]['filename']).resolve()==Path(a['chain'][-1]['filename']).resolve()
    for k in ('modules','measurement_modules'):
        assert v[k]==dict(a[k],**v['fixed_changes'])
    return v
def stage(w):
    w=w.resolve();a=parent(w);dest=target(w)
    dest.mkdir(parents=True,exist_ok=False)
    image=dest/'seed.img';new=dest/'managed_clearance_transport.py'
    new.write_bytes(prepare(w))
    root=read(w.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name='managed_clearance_transport';path=root+'/r1pro_abilities/managed_clearance_transport.py'
    with tempfile.TemporaryDirectory(dir=dest)as tmp:
        raw=Path(tmp)/'base.raw'
        subprocess.run([QIMG,'convert','-f','qcow2','-O','raw',a['image'],raw],check=True)
        def debug(cmd,write=False):
            return subprocess.run([DEBUGFS]+(['-w'] if write else [])+['-R',cmd,raw],capture_output=True,check=True).stdout
        before=digest(debug('cat '+path))
        assert before==a['modules'][name]['after']
        debug('rm '+path,True);debug('write '+str(new)+' '+path,True)
        cache=str(Path(path).parent)+'/__pycache__/managed_clearance_transport.cpython-313.pyc'
        if debug('stat '+cache):debug('rm '+cache,True)
        assert not debug('stat '+cache) and debug('cat '+path)==new.read_bytes()
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/providers/local_kinematics.py'))==a['original_solver_sha256']
        assert digest(debug('cat /opt/embodied-platform/bin/semantic-server'))==a['modules']['semantic-server']['after']
        assert digest(debug('cat '+root+'/r1pro_abilities/managed_placement.py'))==a['modules']['managed_placement']['after']
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","raw","-b",Path(a["chain"][-1]["filename"]).resolve(),image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
    seal=dict(a,top_sha256=sha(image),image=str(image),image_inode=image.stat().st_ino,chain=info(image),
              bytes_allocated=image.stat().st_blocks*512,pair_revision=REV,pair_builder=sha(__file__),
              fixed_parent=a["top_sha256"],fixed_changes={name:dict(before=before,after=sha(new))})
    for key in ('modules','measurement_modules'):
        seal[key]=dict(a[key],**seal['fixed_changes'])
    with (dest/'seal.json').open('x') as f:json.dump(seal,f,indent=2)
    return verify(w)
