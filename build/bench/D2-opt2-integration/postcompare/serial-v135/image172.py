from pathlib import Path
import os,sys,runpy,json,tempfile,subprocess,hashlib
R=Path(__file__).resolve().parent.relative_to(Path.cwd());W=R.parent.parent;D=R/'nl172';Q=W/'ce-validation'
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from stage_fixed_locate_v92 import DEBUGFS,QIMG,read,sha,digest,info
REV='nl-v172'
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def verify(w):
 parent=read(w/'ce-validation/stream-pair-v120/joint/seal.json')
 old=read(w/'postcompare/serial-v135/nl172/build.json')
 base=target(w);v=read(base/'seal.json');img=base/'seed.img';name='semantic-server'
 assert old['original']==old['control']==parent['modules'][name]['after']
 assert old['candidate']==sha(w/'postcompare/serial-v135/nl172/candidate/semantic-server')
 assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV
 assert v['image']==str(img) and v['top_sha256']==sha(img) and v['image_inode']==img.stat().st_ino
 assert v['fixed_parent']==parent['top_sha256']==sha(parent['image'])
 assert v['fixed_changes']=={name:dict(before=old['original'],after=old['candidate'])}
 changes={'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','stop_modules','pair_revision','pair_builder','fixed_parent','fixed_changes'}
 assert set(v)==set(parent) and all(v[k]==parent[k] for k in parent.keys()-changes)
 assert Path(info(img)[-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
 for k in ('modules','stop_modules','measurement_modules'):assert v[k]==dict(parent[k],**v['fixed_changes'])
 return v
def stage(w):
    w=w.resolve();dest=target(w)
    parent=read(w/'ce-validation/stream-pair-v120/joint/seal.json')
    assert parent['top_sha256']==sha(parent['image'])==read(R/'plan.json')['image']
    assert not any('qemu-system' in p.read_text()for p in Path('/proc').glob('[0-9]*/comm')if p.exists())
    assert not read(R.parent/'state.json')['current_trial']
    base=Path(parent['image']);work=w
    dest.mkdir(parents=True,exist_ok=False)
    image=dest/'seed.img'
    root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    name='semantic-server'
    new=(D/'candidate'/name).resolve()
    assert sha(new)==read(D/'build.json')['candidate']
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

if __name__=='__main__':
 os.umask(0o077)
 print('candidate image',stage(W)['top_sha256'][:16])
