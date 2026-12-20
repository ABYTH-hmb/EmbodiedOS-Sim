"""Create a new private disk from the verified parallel-workload image."""
from pathlib import Path
import sys,subprocess,tempfile,os,hashlib,json,ast
from stage_fixed_locate_v92 import DEBUGFS,QIMG,read,sha,digest,info
def stage(w,tag,binary,parent_path):
    w=w.resolve()
    d=w/'ce-validation'/('parallel-'+tag)/'joint'
    a=read(parent_path)
    orig=read(w/'ce-validation/vision-poll-v1/joint/seal.json')
    assert a['top_sha256']==sha(a['image']) and a['original_solver_sha256']==orig['original_solver_sha256']
    assert a['kernel']==orig['kernel'] and a['verified'] and a['navigation'] and a['posture']
    assert a['measurement_revision']=='vision-poll-v1'
    root=read(w.parent/'D2-S3-ik-diagnostics-20261209/planned-input.json')['source'].split('/semantic_robot_sdk_r1pro/')[0]
    d.mkdir(parents=True,exist_ok=False)
    img=d/'seed.img'
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        raw=Path(tmp)/'base.raw'
        subprocess.run([QIMG,'convert','-f','qcow2','-O','raw',a['image'],raw],check=True)
        def debug(cmd,write=False):
            return subprocess.run([DEBUGFS]+(['-w'] if write else [])+['-R',cmd,raw],capture_output=True,check=True).stdout
        changes={}
        binary=Path(binary)
        assert binary.name=='semantic-server' and sha(binary)=='9062f3137589a2615a68a404e6769b4813e55190986ce68b5089b82eceffd230'
        target='/opt/embodied-platform/bin/semantic-server'
        before=digest(debug('cat '+target))
        assert before=='4c7155e5b9e8586c63a4ba465fd4b0ffb9ce423e5bfe4f93a93443bb1a243d60'
        debug('rm '+target,True)
        debug('write '+str(binary.resolve())+' '+target,True)
        debug('set_inode_field '+target+' mode 0100755',True)
        assert b'0755' in debug('stat '+target) and debug('cat '+target)==binary.read_bytes()
        changes['semantic-server']=dict(before=before,after=sha(binary))
        assert digest(debug('cat '+root+'/semantic_robot_sdk_r1pro/providers/local_kinematics.py'))==a['original_solver_sha256']
        # Reference the immutable parent directly. Compare the resulting disk byte for byte.
        subprocess.run([QIMG,'create','-q','-f','qcow2','-F','raw','-b',raw,img],check=True)
        subprocess.run([QIMG,'rebase','-q','-f','qcow2','-F','qcow2','-b',a['image'],img],check=True)
        subprocess.run([QIMG,'compare','-q','-f','qcow2','-F','raw',img,raw],check=True)
    chain=info(img)
    assert Path(chain[1]['filename']).resolve()==Path(a['image']).resolve() and sha(a['image'])==a['top_sha256']
    v=dict(a,image=str(img),image_inode=img.stat().st_ino,top_sha256=sha(img),chain=chain,
           bytes_allocated=img.stat().st_blocks*512,parallel_parent=a['top_sha256'],parallel_changes=changes,
           parallel_builder=sha(__file__),parallel_tag=tag)
    for key in ('modules','measurement_modules'):
        v[key]=dict(a[key],**{k:x for k,x in changes.items()if k in a[key] or k=='semantic-server'})
    with (d/'seal.json').open('x')as out:json.dump(v,out,indent=2)
    return v
