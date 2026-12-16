"""Qualify one dedicated state channel per VerifyGrasp on both fixed-workflow kernels."""
from pathlib import Path
import datetime
import shutil
from stage_s2_locate_seed import read, sha, persist, build, pending, put
from stage_s2_state_seed import launch
from audit_grasp_stream import instrument

VARIANT = 'grasp-stream-v9'
CONTROL = 'placement-alignment-v8'
FAILED = 'D2-formal-s4-fixed-opt2-feedback-r6'


def stage(w):
    source, dest = [w/(name+'-repair') for name in (CONTROL,VARIANT)]
    manifest=read(source/'source-manifest.json')
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/'sources',dest/'sources')
        for f in source.glob('*.py.before'):
            shutil.copy2(f,dest/f.name)
        persist(dest/'source-manifest.json',manifest)
        lineage=read(source/'lineage.json')
        persist(dest/'lineage.json',dict(lineage,revision=VARIANT,control=CONTROL,source=FAILED))
    assert all(sha(f)==manifest[f.stem] for f in (dest/'sources').iterdir())
    for side in ('independent','joint'):
        base=source/side
        if not (dest/side).exists():
            build(w,side,VARIANT)
        seal=read(dest/side/'seal.json')
        previous=read(base/'seal.json')
        assert seal['verified'] and seal['revision']==VARIANT
        assert all(seal[k]==previous[k] for k in ('kernel','original_solver_sha256','donor_sha256','donor_inode','donor_trial'))
        assert seal['modules'].keys()==previous['modules'].keys()
        assert {k for k,v in seal['modules'].items() if previous['modules'][k]!=v}=={'tool_load'}
        assert sha(base/'tool_load.py')==previous['modules']['tool_load']['after']
        assert (dest/side/'tool_load.py').read_text()==instrument((base/'tool_load.py').read_text())
        assert sha(dest/side/'tool_load.py')==seal['modules']['tool_load']['after']
    return dest


def register(w,dest):
    fixed=read(w/'s4-fixed-order.json')
    order=read(w/'s4-priority-order.json')
    m=read(w/'formal-matrix.json')
    assert order['profile']==m['profile']=='matched-cohort-v1' and pending(w)==FAILED
    proof=read(w/'ce-validation/reviews/lift-stage-r6-r3-deadline'/(FAILED+'-deadline.json'))
    assert proof['terminal_hold'] and not proof['release'] and proof['late'][-1]['task']=='VerifyGrasp'
    assert proof['late'][-1]['late_ms']>0 and not read(w.parent/FAILED/'priority-verdict.json')['passed']
    original,=[v for v in order['runs'] if v['directory']==FAILED]
    assert original['formal'] and original['locate_seed']==CONTROL
    cells=[v for v in m['formal_cells'] if v['case']=='固定四步' and v['load']=='S4']
    assert len(cells)==2 and all(c['attempted']==6 and c['target']==10 for c in cells)
    assert sum(t['directory']==FAILED and not t['passed'] for c in cells for t in c['trials'])==1
    templates=read(w/(CONTROL+'-repair')/'registered.json')['runs']
    rows=[]
    previous=FAILED
    for base in templates:
        side='joint' if base['group']=='Opt1+Opt2' else 'independent'
        name=base['directory'].replace('-a28','-a29')
        seal=dest/side/'seal.json'
        assert name!=base['directory'] and not base['formal']
        assert not any(p.exists() for p in [w.parent/name,Path('/tmp')/('eos-'+name[3:]),w/(name+'.priority.log')])
        req=[[previous+'/exp_a/scene-release.json',k,True] for k in ('guest_released','scene_released')]
        req.extend([[previous+'/priority-verdict.json','passed',previous!=FAILED],
                    [str(seal.relative_to(w.parent)),'verified',True]])
        item=dict(base,attempt=29,directory=name,registered=datetime.datetime.now().astimezone().isoformat(),
                  prerequisites=req,software_cohort=VARIANT,locate_seed=VARIANT,seed_image=read(seal)['top_sha256'],
                  audits=base['audits']+['audit_grasp_stream'],
                  qualification_reason='Reuse only the connection for fresh state reads during each VerifyGrasp. Preserve dual time and all force checks.')
        item.pop('retry_of',None)
        if item['load']=='S4':
            item['baseline']=previous
            if side=='independent':
                item['retry_of']=FAILED
        rows.append(item)
        previous=name
    position=order['runs'].index(original)+1
    assert not any((w.parent/r['directory']).exists() for r in order['runs'][position:])
    following=order['runs'][position]
    assert following['directory']=='D2-formal-s4-fixed-opt2-feedback-r7'
    assert [FAILED+'/priority-verdict.json','passed',True] in following['prerequisites']
    for name in ('s4-fixed-order.json','s4-priority-order.json'):
        persist(dest/(name+'.before'),read(w/name))
    persist(dest/'registered.json',dict(runs=rows,retained_failure=FAILED))
    fixed['runs'].extend(rows)
    order['runs'][position:position]=rows
    try:
        for name,value in [('s4-fixed-order.json',fixed),('s4-priority-order.json',order)]:
            put(w/name,value)
            assert read(w/name)==value
        assert pending(w)==rows[0]['directory']
    except BaseException:
        for name in ('s4-fixed-order.json','s4-priority-order.json'):
            put(w/name,read(dest/(name+'.before')))
        raise


if __name__=='__main__':
    launch(Path('build/bench/D2-opt2-integration').resolve(),stage,register)
