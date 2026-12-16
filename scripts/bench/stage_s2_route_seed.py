"""Extend the tested LocateObject image to bind navigation commands to on-demand depth frames."""
import datetime, fcntl, sys, ast, shutil
from pathlib import Path
from stage_s2_locate_seed import put,sha,read,build,persist,pending
from run_native_s4_queue import run

VARIANT='placement-route-v2'
FAILED='D2-qual-s4-fixed-opt12-cycles-r1-a21'

def stage(w):
    source=w/'placement-locate-v1-repair'
    dest=w/(VARIANT+'-repair')
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/'sources',dest/'sources')
        for prev in source.glob('*.before'):shutil.copy2(prev,dest/prev.name)
        manifest=read(source/'source-manifest.json')
        changes={
          'managed_gate':('        elif observed_depth is None and task == "LocateObject" and where == "locate":',
           '''        elif observed_depth is None and task == "FollowRoute" and where == "motion":
            frame, clock = backend.next_motion_depth(generation, reference)
            if not (clock.get("post_request_motion") and clock.get("single_staged")
                    and 0 < clock["host_request_ns"] <= clock["host_capture_ns"] <= clock["host_serve_ns"]):
                raise FrameRejected("Navigation requires a staged command and a new depth frame")
        elif observed_depth is None and task == "LocateObject" and where == "locate":'''),
          'managed_clearance_transport':('    if SCOPE.get()[0] != "MoveEndEffector":',
                                        '    if SCOPE.get()[0] not in ("MoveEndEffector", "FollowRoute"):')}
        for name,(old,new) in changes.items():
            f=dest/'sources'/(name+'.py')
            text=f.read_text()
            assert sha(f)==manifest[name] and text.count(old)==1
            changed=text.replace(old,new)
            ast.parse(changed)
            f.write_text(changed)
            manifest[name]=sha(f)
        persist(dest/'source-manifest.json',manifest)
        persist(dest/'lineage.json',dict(revision=VARIANT,control='placement-locate-v1',source=FAILED,
             new_sha=manifest['managed_gate'],transport=manifest['managed_clearance_transport'],limit_ns=1500000000))
    for side in ('joint','independent'):
        if not (dest/side).exists():build(w,side,VARIANT)
        seal=read(dest/side/'seal.json')
        prev=read(source/side/'seal.json')
        assert seal['verified'] and seal['revision']==VARIANT
        assert all(seal[k]==prev[k]for k in ('kernel','original_solver_sha256','donor_sha256','donor_inode','donor_trial'))
        assert seal['modules'].keys()==prev['modules'].keys()
        assert {k for k in prev['modules']if seal['modules'][k]!=prev['modules'][k]}=={'managed_gate','managed_clearance_transport'}
    return dest

def register(w,dest):
    plan=read(w/'s4-fixed-order.json')
    queue=read(w/'s4-priority-order.json')
    assert pending(w)==FAILED
    assert queue['profile']==read(w/'formal-matrix.json')['profile']=='matched-cohort-v1'
    assert not read(w.parent/FAILED/'priority-verdict.json')['passed']
    assert read(w.parent/FAILED/'exp_a/scene-release.json')['scene_released']
    assert read(w/'ce-validation/reviews'/(FAILED+'-route-dispatch-failure.json'))['failed']['host_age_ns']==1559079903
    older=read(w/'placement-locate-v1-repair/registered.json')['runs']
    assert len(older)==4 and older[1]['directory']==FAILED
    for row in older[2:]:
        assert row in queue['runs'] and not row['formal'] and not (w.parent/row['directory']).exists()
    pos=queue['runs'].index(older[1])+1
    assert queue['runs'][pos:pos+2]==older[2:]
    rows=[]
    last=FAILED
    stamp=datetime.datetime.now().astimezone().isoformat()
    for old in older:
        name=old['directory'].replace('-a21','-a22')
        assert name!=old['directory'] and not (w.parent/name).exists() and not (Path('/tmp')/('eos-'+name[3:])).exists()
        side='joint' if old['group']=='Opt1+Opt2' else 'independent'
        seed=read(dest/side/'seal.json')
        prereq=[[last+'/exp_a/scene-release.json',k,True]for k in ('guest_released','scene_released')]
        prereq.append([last+'/priority-verdict.json','passed',last!=FAILED])
        prereq.append([str((dest/side/'seal.json').relative_to(w.parent)),'verified',True])
        item=dict(old,directory=name,attempt=22,registered=stamp,prerequisites=prereq,software_cohort=VARIANT,
            seed_image=seed['top_sha256'],locate_seed=VARIANT,audits=old['audits']+['audit_route_commit'],
            qualification_reason='Bind base commands to post-upload depth and one-use acceptance with unchanged 1500 ms bound')
        item.pop('retry_of',None)
        if item['load']=='S4':item['baseline']=last
        if item['load']=='S4' and side=='joint':item['retry_of']=FAILED
        assert not item['formal']
        rows.append(item)
        last=name
    assert not any((w.parent/z['directory']).exists() for z in queue['runs'][pos:])
    for path in ['s4-fixed-order.json','s4-priority-order.json']:
        shutil.copy2(w/path,dest/(path+'.before'))
    persist(dest/'registered.json',dict(runs=rows,retired_unsubmitted=[x['directory'] for x in older[2:]]))
    queue['runs'][pos:pos+2]=rows
    plan['runs'].extend(rows)
    put(w/'s4-fixed-order.json',plan)
    put(w/'s4-priority-order.json',queue)
    assert pending(w)==rows[0]['directory']
    print('Registered',[r['directory']for r in rows],flush=True)

def main(w):
    sys.path.insert(0,str(w.parent/'D2-hwaccel-verification'))
    from run_live import qemu_pids
    with (w/'formal-live-series.lock').open('a')as series,(w/'formal-live.lock').open('a')as live:
        fcntl.flock(series,fcntl.LOCK_EX)
        fcntl.flock(live,fcntl.LOCK_EX)
        assert not list(qemu_pids())
        dest=stage(w)
        register(w,dest)
    run(w)
if __name__=='__main__':
    main(Path('build/bench/D2-opt2-integration').resolve())
