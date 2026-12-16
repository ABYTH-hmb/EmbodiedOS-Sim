"""Qualify per-invocation load channels against the registered route-v2 counterpart."""
import datetime, fcntl, sys, ast, shutil
from pathlib import Path
from stage_s2_locate_seed import put,sha,read,build,persist,pending
from run_native_s4_queue import run

VARIANT='placement-state-v3'
FAILED='D2-qual-s4-fixed-opt12-cycles-r1-a22'

def stage(w):
    source=w/'placement-route-v2-repair'
    dest=w/(VARIANT+'-repair')
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/'sources',dest/'sources')
        for prev in source.glob('*.py.before'):shutil.copy2(prev,dest/prev.name)
        manifest=read(source/'source-manifest.json')
        for f in (dest/'sources').iterdir():assert sha(f)==manifest[f.stem]
        evidence=dest/'sources/managed_tool_evidence.py'
        shutil.copy2('platform/guest/managed_tool_evidence.py',evidence)
        manifest[evidence.stem]=sha(evidence)
        persist(dest/'source-manifest.json',manifest)
        persist(dest/'lineage.json',dict(revision=VARIANT,control='placement-route-v2',source=FAILED,
             new_sha=manifest['managed_gate'],transport=manifest['managed_clearance_transport'],
             evidence=manifest[evidence.stem],limit_ns=1500000000))
    for side in ('joint','independent'):
        if not (dest/side).exists():build(w,side,VARIANT)
        seal=read(dest/side/'seal.json')
        prev=read(source/side/'seal.json')
        assert seal['verified'] and seal['revision']==VARIANT
        assert all(seal[k]==prev[k]for k in ('kernel','original_solver_sha256','donor_sha256','donor_inode','donor_trial'))
        mod=seal['modules']
        assert set(mod)==set(prev['modules'])|{'managed_tool_evidence','tool_load'}
        handler='handlers/manipulator_motion.py'
        assert {k for k in prev['modules']if mod[k]!=prev['modules'][k]}=={handler}
        assert mod[handler]['before']==prev['modules'][handler]['after']
        for name in ('tool_load','managed_tool_evidence',handler):
            assert sha(dest/side/(Path(name).stem+'.py'))==mod[name]['after']
    return dest

def register_after(w,dest,variant,control,failed,attempt,reason):
    plan=read(w/'s4-fixed-order.json')
    queue=read(w/'s4-priority-order.json')
    assert pending(w)==failed
    assert queue['profile']==read(w/'formal-matrix.json')['profile']=='matched-cohort-v1'
    assert not read(w.parent/failed/'priority-verdict.json')['passed']
    assert read(w.parent/failed/'exp_a/scene-release.json')['scene_released']
    older=read(w/(control+'-repair')/'registered.json')['runs']
    assert len(older)==4
    failed_index=next(i for i,r in enumerate(older) if r['directory']==failed)
    assert failed_index in (1,3) and older[failed_index]['load']=='S4'
    for r in older[:failed_index+1]:
        assert r in queue['runs'] and not r['formal']
        assert read(w.parent/r['directory']/'exp_a/scene-release.json')['guest_released']
    remaining=older[failed_index+1:]
    for row in remaining:
        assert row in queue['runs'] and not row['formal'] and not (w.parent/row['directory']).exists()
    pos=queue['runs'].index(older[failed_index])+1
    assert queue['runs'][pos:pos+len(remaining)]==remaining
    # Start with the failed group's idle control, then its loaded regression.
    ordered=older[failed_index-1:]+older[:failed_index-1]
    assert [r['load'] for r in ordered]==['idle','S4','idle','S4']
    rows=[]
    last=failed
    stamp=datetime.datetime.now().astimezone().isoformat()
    for old in ordered:
        name=old['directory'].replace(f'-a{attempt-1}',f'-a{attempt}')
        assert name!=old['directory'] and not (w.parent/name).exists() and not (Path('/tmp')/('eos-'+name[3:])).exists()
        side='joint' if old['group']=='Opt1+Opt2' else 'independent'
        seed=read(dest/side/'seal.json')
        prereq=[[last+'/exp_a/scene-release.json',k,True]for k in ('guest_released','scene_released')]
        prereq.append([last+'/priority-verdict.json','passed',last!=failed])
        prereq.append([str((dest/side/'seal.json').relative_to(w.parent)),'verified',True])
        item=dict(old,directory=name,attempt=attempt,registered=stamp,prerequisites=prereq,software_cohort=variant,
            seed_image=seed['top_sha256'],locate_seed=variant,audits=old['audits'],
            qualification_reason=reason)
        item.pop('retry_of',None)
        if item['load']=='S4':item['baseline']=last
        if item['load']=='S4' and old['directory']==failed:item['retry_of']=failed
        assert not item['formal']
        rows.append(item)
        last=name
    assert not any((w.parent/z['directory']).exists() for z in queue['runs'][pos:])
    for path in ['s4-fixed-order.json','s4-priority-order.json']:
        shutil.copy2(w/path,dest/(path+'.before'))
    persist(dest/'registered.json',dict(runs=rows,retired_unsubmitted=[x['directory'] for x in remaining]))
    queue['runs'][pos:pos+len(remaining)]=rows
    plan['runs'].extend(rows)
    put(w/'s4-fixed-order.json',plan)
    put(w/'s4-priority-order.json',queue)
    assert pending(w)==rows[0]['directory']
    print('Registered',[r['directory']for r in rows],flush=True)

def register(w,dest):
    assert read(w/'ce-validation/reviews'/(FAILED+'-mode-event.json'))['background_batches'][-1]==0
    register_after(w,dest,VARIANT,'placement-route-v2',FAILED,23,'Reuse the HTTP connection only inside one load check, with new states, force telemetry and original stable windows')

def launch(w,stage,register):
    sys.path.insert(0,str(w.parent/'D2-hwaccel-verification'))
    from run_live import qemu_pids
    with (w/'formal-live-series.lock').open('a')as series,(w/'formal-live.lock').open('a')as live:
        fcntl.flock(series,fcntl.LOCK_EX)
        fcntl.flock(live,fcntl.LOCK_EX)
        assert not list(qemu_pids())
        dest=stage(w)
        register(w,dest)
    run(w)
def main(w):
    launch(w,stage,register)

if __name__=='__main__':
    main(Path('build/bench/D2-opt2-integration').resolve())
