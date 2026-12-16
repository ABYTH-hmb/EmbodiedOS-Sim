"""Stage only the validated post-request LocateObject branch over the S2 placement-commit control."""
from pathlib import Path
import ast, datetime, fcntl, hashlib, json, os, shutil, sys
from stage_hold_first_seed import build,read,sha
from audit_carry_windows import persist
from run_native_s4_queue import pending

VARIANT="placement-locate-v1"
FAILED="D2-formal-s4-fixed-opt12-cycles-r3"
def put(path,value):
    tmp=path.with_suffix('.locate.tmp')
    with tmp.open('x') as f:json.dump(value,f,indent=2,ensure_ascii=False)
    os.replace(tmp,path)

def stage(w):
    dest=w/(VARIANT+'-repair')
    base=w/'placement-commit-repair'
    patch=Path("platform/guest/patches/ability/locate-request-depth.opt-in.patch")
    gate=base/'sources/managed_gate.py'
    manifest=read(base/'source-manifest.json')
    for f in (base/'sources').iterdir():
        assert sha(f)==manifest[f.stem]
    assert sha(gate)=='24bbda060a2e91d908f9dc4ed6a88f31574e44e08e142485d8baa6acc1e2f496'
    # This older gate has no publication argument. Reuse only the explicit new branch.
    branch=''.join(l[1:] for l in patch.read_text().splitlines(keepends=True) if l.startswith('+') and not l.startswith('+++'))
    assert branch.startswith('        elif observed_depth is None and task == "LocateObject" and where == "locate":')
    branch=branch.replace('This S3 image','This S2 image')
    key='        elif observed_depth is None:\n            frame, clock = backend.latest_timed_sensor_frame'
    original=gate.read_text()
    assert original.count(key)==1
    updated=original.replace(key,branch+key)
    ast.parse(updated)
    assert updated.replace(branch,'')==original and 'LIMIT_NS = 1_500_000_000' in updated
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(base/'sources',dest/'sources')
        for before in base.glob('*.before'):shutil.copy2(before,dest/before.name)
        new=dest/'sources/managed_gate.py'
        new.write_text(updated)
        manifest['managed_gate']=sha(new)
        persist(dest/'source-manifest.json',manifest)
        persist(dest/'lineage.json',dict(revision=VARIANT,control='placement-commit',patch_sha=sha(patch),
            original_sha=sha(gate),new_sha=sha(new),source=FAILED,limit_ns=1500000000))
    assert read(dest/'lineage.json')['patch_sha']==sha(patch)
    assert (dest/'sources/managed_gate.py').read_text()==updated
    for side in ('joint','independent'):
        if not (dest/side).exists():build(w,side,VARIANT)
        seal=read(dest/side/'seal.json')
        prev=read(base/side/'seal.json')
        assert seal['verified'] and seal['revision']==VARIANT
        assert all(seal[k]==prev[k] for k in ('kernel','original_solver_sha256','donor_sha256','donor_inode','donor_trial'))
        assert seal['modules'].keys()==prev['modules'].keys()
        assert [k for k in seal['modules'] if seal['modules'][k]!=prev['modules'][k]]==['managed_gate']
        assert seal['modules']['managed_gate']['after']==sha(dest/'sources/managed_gate.py')
    return dest

def register(w,dest):
    base=read(w/'s4-fixed-order.json')
    priority=read(w/'s4-priority-order.json')
    assert priority['profile']==read(w/'formal-matrix.json')['profile']=='matched-cohort-v1'
    root=w.parent/FAILED
    assert not read(root/'priority-verdict.json')['passed'] and read(root/'exp_a/scene-release.json')['guest_released']
    assert read(root/'gate-during-transport.json')[-1]['age_upper_ns']==1505894324
    assert pending(w)==FAILED
    now=datetime.datetime.now().astimezone().isoformat()
    rows=[]
    predecessor=FAILED
    for group,side,tag in [('Opt1+Opt2','joint','opt12-cycles'),('Opt2','independent','opt2-feedback')]:
        seed=read(dest/side/'seal.json')
        for load in ['idle','S4']:
            template=next(r for r in base['runs']if r['group']==group and not r['formal'] and r['load']==load and r.get('clearance_repair')=='placement-commit')
            prefix='hold-idle' if load=='idle' else 's4-fixed'
            name=f'D2-qual-{prefix}-{tag}-r1-a21'
            assert not (w.parent/name).exists()and not Path('/tmp','eos-'+name[3:]).exists()
            req=[[predecessor+'/exp_a/scene-release.json','guest_released',True],
                 [predecessor+'/exp_a/scene-release.json','scene_released',True],
                 [str((dest/side/'seal.json').relative_to(w.parent)),'verified',True]]
            if predecessor!=FAILED:req.append([predecessor+'/priority-verdict.json','passed',True])
            item=dict(template,attempt=21,directory=name,registered=now,prerequisites=req,
                      software_cohort=VARIANT,locate_seed=VARIANT,seed_image=seed['top_sha256'],
                      qualification_reason='Bound actual depth age for S2 LocateObject on the same host, no motion reissue',
                      audits=template['audits']+['audit_s2_locate_depth'])
            item.pop('retry_of',None)
            if load=='S4':item['baseline']=predecessor
            if group=='Opt1+Opt2' and load=='S4':item['retry_of']=FAILED
            rows.append(item)
            predecessor=name
    assert all(not x['formal']for x in rows)
    place=next(i+1 for i,r in enumerate(priority['runs'])if r['directory']==FAILED)
    assert not any((w.parent/r['directory']).exists() for r in priority['runs'][place:])
    plan=dest/'registered.json'
    if not plan.exists():
        persist(plan,dict(runs=rows))
    else:
        rows=read(plan)['runs']
    for filename,old in [('s4-fixed-order.json',base),('s4-priority-order.json',priority)]:
        save=dest/(filename+'.before')
        if not save.exists():shutil.copy2(w/filename,save)
        if all(x in old['runs'] for x in rows):continue
        assert not any(x['directory']==r['directory']for r in old['runs']for x in rows)
        if filename=='s4-fixed-order.json':old['runs'].extend(rows)
        else:old['runs'][place:place]=rows
        put(w/filename,old)
    assert pending(w)==rows[0]['directory']
    print('Registered', [x['directory']for x in rows],flush=True)

def main(w):
    sys.path.insert(0,str(w.parent/'D2-hwaccel-verification'))
    from run_live import qemu_pids
    from run_native_s4_queue import run
    with (w/'formal-live-series.lock').open('a')as series,(w/'formal-live.lock').open('a')as live:
        fcntl.flock(series,fcntl.LOCK_EX)
        fcntl.flock(live,fcntl.LOCK_EX)
        assert not list(qemu_pids())
        dest=stage(w)
        register(w,dest)
    run(w)
if __name__=='__main__':
    main(Path('build/bench/D2-opt2-integration').resolve())
