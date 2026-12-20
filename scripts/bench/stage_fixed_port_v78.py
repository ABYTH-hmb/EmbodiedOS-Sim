"""Bind the original fixed four-step S2 camera + feedback contract to the v77 joint image."""
from pathlib import Path
import subprocess,json,hashlib,ast,tempfile,sys
import stage_stop_budget_read_v77 as parent
from stage_stop_trace import DEBUGFS,QIMG
from stage_hold_first_seed import profile_load
from audit_grasp_stream import instrument
from measurement_kernel import inode_reader_kernel
from audit_s2_inode import verify_pair

REV="fixed-v77-port-v78"
NAMES=("managed_gate","managed_clearance_transport","managed_placement","tool_load")
def read(p): return json.loads(Path(p).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(Path(p).read_bytes())
def once(text,old,new):
    assert text.count(old)==1,old[:65]
    return text.replace(old,new)
def segment(text,a,b):return text[text.index(a):text.index(b,text.index(a))]
def transform(k,text,ref):
    if k=="managed_gate":
        # Only the motion and posture cases change. Other gate branches must already match.
        assert text.replace("This S3 image","This S2 image").split('        elif observed_depth is None and task == "LocateObject"')[1]==ref.split('        elif observed_depth is None and task == "LocateObject"')[1]
        assert text.split('        elif observed_depth is None and task in ("CloseUntilContact"')[0]==ref.split('        elif observed_depth is None and task == "MoveEndEffector"')[0]
        out=ref
    elif k=="managed_clearance_transport":
        before='    def request('
        after='        if not 200 <= response.status < 300:'
        out=once(text,segment(text,before,after),segment(ref,before,after))
        sig='    if SCOPE.get()[0] not in ('
        out=once(out,next(l for l in text.splitlines() if sig in l),next(l for l in ref.splitlines() if sig in l))
        assert 'expired_before_submit' in out and '"FollowRoute"' in out
    elif k=="tool_load":
        out=instrument(profile_load(text))
        assert segment(out,'def _lift_reader','def _wait_for_tool_load')==segment(ref,'def _lift_reader','def _wait_for_tool_load')
        assert out.split('def _wait_for_tool_load')[1]==text.split('def _wait_for_tool_load')[1]
    elif k=="managed_placement":
        # Preserve v77 expiry hold and re-observation. Initial scene is read by the SDK.
        # As in v9 the dedicated connection begins with depth, then the matched snapshot.
        out=once(text,'            kind = "geometry" if reads else "scene"','            if not reads: return None\n            kind = "geometry"')
        out=once(out,'        response, body = channel.request("GET", url, None)','        phase = {}\n        response, body = channel.request("GET", url, None, timings=phase)')
        out=once(out,'reads.append(dict(kind=kind, request_ns=sent,','reads.append(dict(kind=kind, bytes=len(body), **phase, request_ns=sent,')
        out=once(out,'        gate["alignment_reads"] = reads','''        gate["alignment_reads"] = reads
        gate["alignment_http"] = [dict(kind="snapshot" if r["kind"]=="geometry" else r["kind"],
            start_ns=r["request_ns"],sent_ns=r["sent_ns"],headers_ns=r["headers_ns"],body_ns=r["body_ns"],
            reused=r["same_connection"],bytes=r["bytes"]) for r in reads]''')
        assert 'alignment_expired_before_submit' in out
    else:raise ValueError(k)
    ast.parse(out)
    return out
def seeds(w):
    a=parent.verify(w,"joint",read(w/'ce-validation/stop-atomic-v1/joint/seal.json'))
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    assert a['verified'] and b['verified'] and a['donor_trial']==b['donor_trial'] and a['donor_inode']==b['donor_inode']
    assert a["original_solver_sha256"]==b["original_solver_sha256"] and a["control_kernel"]==b["kernel"]
    assert a['top_sha256']=='90309fe91a59f602708c7789a26c00449f89cead0f8275cfc0e41bedacdf3ed7'
    assert all(a['modules'][k]['after']==b['modules'][k]['after'] for k in b['modules'] if k not in (*NAMES,'mujoco'))
    return a,b
def target(w):return w.resolve()/'ce-validation'/REV/'joint'
def prepare(w,a,b):
    folder=w/'postcompare/s4-v77a'
    modules={}
    for k in NAMES:
        x,y=[folder/sub/(k+'.py') for sub in ('v77','v9')]
        assert sha(x)==a["modules"][k]["after"] and sha(y)==b["modules"][k]["after"]
        modules[k]=transform(k,x.read_text(),y.read_text())
    return modules
def info(p):return json.loads(subprocess.check_output([QIMG,'info','--backing-chain','--output=json',p]))
def stage(w):
    a,b=seeds(w)
    modules=prepare(w,a,b)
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
            cache=root+'/r1pro_abilities/__pycache__/'+k+'.cpython-313.pyc'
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
              fixed_parent=a["top_sha256"],fixed_reference=b["top_sha256"],fixed_changes=hashes)
    for key in ('modules','measurement_modules','stop_modules'):
        seal[key]=dict(a[key],**{k:v for k,v in hashes.items() if k in a[key]})
    with (dest/'seal.json').open('x') as f:json.dump(seal,f,indent=2)
    return verify(w)
def verify(w):
    a,b=seeds(w)
    d=target(w);v=read(d/'seal.json')
    p=d/'seed.img'
    assert v['pair_revision']==REV and v['pair_builder']==sha(__file__)
    assert v['fixed_parent']==a['top_sha256'] and v['fixed_reference']==b['top_sha256']
    assert str(p)==v['image'] and p.stat().st_ino==v['image_inode'] and sha(p)==v['top_sha256']
    assert info(p)==v['chain'] and len(v['chain'])==len(a['chain'])==2 and v['chain'][-1]['format']=='raw'
    assert Path(v['chain'][-1]['filename']).resolve()==Path(a['chain'][-1]['filename']).resolve()
    assert all(v[k]==a[k] for k in a.keys()-{'image','image_inode','bytes_allocated','top_sha256','chain','modules','measurement_modules','stop_modules','pair_revision','pair_builder'})
    expected={k:dict(before=a['modules'][k]['after'],after=digest(t.encode())) for k,t in prepare(w,a,b).items()}
    assert v['fixed_changes']==expected
    for key in ('modules','measurement_modules','stop_modules'):
        assert v[key]==dict(a[key],**{k:x for k,x in expected.items() if k in a[key]})
    return v
def validate(w,spec):
    v=verify(w)
    assert spec['group']=='Opt1+Opt2' and v['top_sha256']==spec['seed_image'] and spec['kernel']==v['kernel']
    assert v['pair_revision']==spec['fixed_implementation'] and v['fixed_reference']==spec['reference_v9']
    b=read(w/'grasp-stream-v9-repair/joint/seal.json')
    kernel=verify_pair(w,dict(spec,seed_image=spec['reference_v9'],locate_seed=b['revision'],software_cohort=b['revision']),b)
    assert kernel==inode_reader_kernel(w.resolve(),"joint",v,v["control_kernel"]) and sha(kernel)==spec['kernel']
    return v,kernel
