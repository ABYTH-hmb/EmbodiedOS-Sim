"""Flatten only the private launch disk layers. No guest byte or resource change."""
import json,subprocess,os,time
from pathlib import Path
import stage_stop_progress_pair_v60 as previous
from stage_stop_trace import QIMG, read, sha, ATOMIC_REV
REV='stop-flat-v61'
def backing(image):
    return json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',image]))
def verify(work,group,atomic):
    assert group=='joint'
    parent=previous.verify(work,group,atomic)
    dest=work.resolve()/'ce-validation'/REV/group
    v=read(dest/'seal.json');img=dest/'seed.img'
    assert sha(img)==v['top_sha256'] and img.stat().st_ino==v['image_inode'] and str(img)==v['image']
    assert v['pair_builder']==sha(Path(__file__)) and v['pair_revision']==REV and v['pair_parent']==atomic['top_sha256']
    assert v['flat_parent']==parent['top_sha256'] and v['flat_compared'] and v['flat_depth']==len(parent['chain'])
    assert len(v['chain'])==2 and v['chain']==backing(img)
    assert Path(v['chain'][-1]['filename']).resolve()==Path(parent['chain'][-1]['filename']).resolve()
    assert v['chain'][0]['virtual-size']==parent['chain'][0]['virtual-size'] and v['chain'][1]['format']=='raw'
    for k in parent.keys()-{'pair_revision','pair_builder','image','image_inode','bytes_allocated','chain','top_sha256'}:
        assert v[k]==parent[k],k
    return v
def stage(work,group='joint'):
    assert __debug__ and group=='joint'
    q=work.resolve()/'ce-validation'
    atomic=read(q/ATOMIC_REV/group/'seal.json')
    parent=previous.verify(work,group,atomic)
    base=Path(parent['image'])
    ch=backing(base)
    assert sha(base)==parent['top_sha256'] and ch==parent['chain'] and len(ch)>2
    source=Path(ch[-1]['filename']).resolve()
    assert source.is_file() and ch[-1]['format']=='raw' and ch[0]['format']=='qcow2'
    dest=q/REV/group
    dest.mkdir(parents=True,exist_ok=False)
    img=dest/'seed.img'
    assert not img.exists() and img not in (base,source)
    start=time.monotonic()
    subprocess.run([QIMG,'create','-q','-f','qcow2','-F','qcow2','-b',base,img],check=True)
    # Safe rebase copies differing sectors. Never use unsafe metadata-only rebase.
    subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','raw','-b',source,img],check=True)
    subprocess.run([QIMG,'check','-q','-f','qcow2',img],check=True)
    subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','qcow2',img,base],check=True)
    assert sha(base)==parent['top_sha256']
    seal=dict(parent,image=str(img),image_inode=img.stat().st_ino,bytes_allocated=img.stat().st_blocks*512,
              top_sha256=sha(img),chain=backing(img),pair_revision=REV,flat_parent=parent['top_sha256'],pair_builder=sha(Path(__file__)),
              flat_depth=len(ch),flat_compared=True,flat_s=time.monotonic()-start)
    print('identical guest blocks',ch[0]['virtual-size'],'chain',len(ch),len(seal['chain']),'new bytes',img.stat().st_size,'seconds',seal['flat_s'],flush=True)
    with (dest/'seal.json').open('x')as f:json.dump(seal,f,indent=2)
    assert verify(work,group,atomic)==seal
