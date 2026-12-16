"""Bind each S2 lift to its own depth observation after upload and stable load."""
import ast
from pathlib import Path
import shutil
from stage_s2_state_seed import register_after, launch
from stage_s2_locate_seed import sha, read, build, persist

VARIANT = 'placement-lift-v4'
CONTROL = 'placement-state-v3'
FAILED = 'D2-qual-s4-fixed-opt12-cycles-r1-a23'

def stage(w):
    source=w/(CONTROL+'-repair')
    dest=w/(VARIANT+'-repair')
    if not dest.exists():
        dest.mkdir()
        shutil.copytree(source/'sources', dest/'sources')
        for prev in source.glob('*.py.before'):
            shutil.copy2(prev,dest/prev.name)
        manifest=read(source/'source-manifest.json')
        for f in (dest/'sources').iterdir():
            assert sha(f)==manifest[f.stem]
        replacements={
          'managed_gate': [('task == "FollowRoute" and where == "motion"', 'task in ("FollowRoute", "LiftHeldObject") and where == "motion"'),
                            ('Navigation requires a staged command and a new depth frame','Motion requires a staged command and a new depth frame')],
          'managed_clearance_transport': [('not in ("MoveEndEffector", "FollowRoute")','not in ("MoveEndEffector", "FollowRoute", "LiftHeldObject")')]}
        for key,changes in replacements.items():
            file=dest/'sources'/(key+'.py')
            content=file.read_text()
            for marker,sub in changes:
                assert content.count(marker)==1
                content=content.replace(marker,sub)
            ast.parse(content)
            file.write_text(content)
            manifest[key]=sha(file)
        persist(dest/'source-manifest.json',manifest)
        persist(dest/'lineage.json',dict(revision=VARIANT,control=CONTROL,source=FAILED,
                new_sha=manifest['managed_gate'],transport=manifest['managed_clearance_transport'],
                evidence=manifest['managed_tool_evidence'],limit_ns=1500000000))
    for side in ('joint','independent'):
        if not (dest/side).exists():
            build(w,side,VARIANT)
        seal=read(dest/side/'seal.json')
        prev=read(source/side/'seal.json')
        assert seal['verified'] and seal['revision']==VARIANT
        assert all(seal[k]==prev[k] for k in ('kernel','original_solver_sha256','donor_sha256','donor_inode','donor_trial'))
        mod=seal['modules']
        assert set(mod)==set(prev['modules'])
        assert {k for k in mod if mod[k]!=prev['modules'][k]}=={'managed_gate','managed_clearance_transport'}
    return dest

def register(w,dest):
    e=read(w/'ce-validation/reviews'/(FAILED+'-lift-age.json'))
    assert e['gate']['age_upper_ns']==1819064009 and e['confirmed_hold']
    assert e['commits_for_lift']==e['host_commands_for_lift']==0
    assert read(w/'ce-validation/reviews'/(FAILED+'-qualification-method.json'))['qualification_verified'] is False
    register_after(w,dest,VARIANT,CONTROL,FAILED,24,'Stage the lift after bilateral preflight, request a new depth frame before its unique commit, keep 1500 ms limit')

if __name__=='__main__':
    launch(Path('build/bench/D2-opt2-integration').resolve(),stage,register)
