"""Reserve the existing control profile from load verification entry, preserving the exact deadline."""
from pathlib import Path
import ast, json, subprocess, tempfile
from stage_stop_trace import DEBUGFS, QIMG
from stage_fixed_locate_v92 import read, sha, digest, once, info
from stage_release_reader_v97 import verify as parent
REV = 'verify-entry-v112'
NAMES = ('tool_load',)

def target(w):
    return w.resolve() / 'ce-validation' / REV / 'joint'

def prepare(w,a):
    base=w/'ce-validation/fixed-v77-port-v78/joint/tool_load.py'
    assert sha(base)==a['modules']['tool_load']['after']
    original=base.read_text()
    patch='''from .managed_cycles import CONTROL as _control_profile, reservation as _reserve_feedback
from .managed_gate import SCOPE as _invocation_scope
from contextlib import nullcontext as _no_extra_reservation
'''
    src=once(original,'from contextlib import contextmanager\n','from contextlib import contextmanager\n'+patch)
    old='    deadline = monotonic() + policy.acquisition_timeout_s\n'
    # Start the same 1.50 s clock before all setup and admission. ScheduledFeedbackTrace
    # will reuse this reservation on the same thread. Never change a load or contact rule.
    wrapped='''    deadline = monotonic() + policy.acquisition_timeout_s
    task, invocation = _invocation_scope.get()
    verify = task in ("VerifyToolLoad", "VerifyGrasp")
    scope = _reserve_feedback(_control_profile, task, invocation) if verify else _no_extra_reservation()
    with scope:
        return _observe_tool_load(sdk, tool_refs, accepted, policy, deadline, verify)


def _observe_tool_load(sdk, tool_refs, accepted, policy, deadline, verify):
'''
    src=once(src,old,wrapped)
    sample='            trace.info["load_deadline_ns"] = round(deadline * 1e9)\n'
    src=once(src,sample,sample+'            trace.info["verification_entry_scope"] = verify\n')
    assert src[src.index('        while True:',src.index('def _observe_tool_load')):]==original[original.index('        while True:',original.index('def _wait_for_tool_load')):]
    assert src.replace(patch,'').replace(wrapped,old).replace('            trace.info["verification_entry_scope"] = verify\n','')==original
    ast.parse(src)
    return {'tool_load':src}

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
