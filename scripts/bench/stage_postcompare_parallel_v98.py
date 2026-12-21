"""Create a new private disk from the verified parallel-workload image."""
from pathlib import Path
import sys,subprocess,tempfile,os,hashlib,json,ast
from stage_fixed_locate_v92 import DEBUGFS,QIMG,read,sha,digest,info
def stage(w,tag,sources,parent_path):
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
        for key,(subpath,expected,content) in sources.items():
            assert not subpath.startswith('/') and '..' not in subpath and subpath.endswith('.py')
            path=root+'/'+subpath
            before=digest(debug('cat '+path))
            assert before==expected,(key,before)
            if key in a['measurement_modules']:
                assert before==a['measurement_modules'][key]['after']
            f=d/Path(subpath).name
            compile(content,subpath,'exec')
            with f.open('x') as out:out.write(content)
            debug('rm '+path,True)
            debug('write '+str(f)+' '+path,True)
            cache=str(Path(path).parent)+'/__pycache__/'+f.stem+'.cpython-313.pyc'
            if debug('stat '+cache):debug('rm '+cache,True)
            assert not debug('stat '+cache)and debug('cat '+path)==f.read_bytes()
            changes[key]=dict(before=before,after=sha(f))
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
        v[key]=dict(a[key],**{k:x for k,x in changes.items()if k in a[key]})
    with (d/'seal.json').open('x')as out:json.dump(v,out,indent=2)
    return v
