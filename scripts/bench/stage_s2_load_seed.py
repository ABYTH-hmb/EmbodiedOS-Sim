"""Measure fresh tool-state reads and copy static descriptors once per check."""
import ast
from pathlib import Path
import shutil
from stage_s2_state_seed import register_after, launch
from stage_s2_locate_seed import sha, read, build, persist

VARIANT = 'placement-load-v6'
CONTROL = 'placement-jaw-v5'
FAILED = 'D2-qual-s4-fixed-opt2-feedback-r1-a25'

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
        replacements={'managed_clearance_transport': [
            ('def request(self, method, path, data, extra_headers=None):',
             'def request(self, method, path, data, extra_headers=None, *, timings=None):'),
            ('            response = self.connection.getresponse()',
             '            if timings is not None: timings["sent_ns"] = monotonic_ns()\n'
             '            response = self.connection.getresponse()\n'
             '            if timings is not None: timings["headers_ns"] = monotonic_ns()'),
            ('            raw = response.read()',
             '            raw = response.read()\n'
             '            if timings is not None: timings["body_ns"] = monotonic_ns()')]}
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
        assert {k for k in mod if mod[k]!=prev['modules'][k]}=={'tool_load','managed_clearance_transport'}
    return dest

def register(w,dest):
    e=read(w/'ce-validation/reviews'/(FAILED+'-prelift-replay.json'))
    assert e['stop']=='LOAD_NOT_STABLE' and e['safe_hold'] and e['commands_for_lift']==0
    assert e['replay'][-1]['best_joint_ms'] < 120
    assert read(w/'ce-validation/reviews'/(FAILED+'-qualification-method.json'))['qualification_verified'] is False
    register_after(w,dest,VARIANT,CONTROL,FAILED,26,'Measure request phases and reuse static tool descriptors per preflight. Preserve live reads, wait, load and freshness limits.')

if __name__=='__main__':
    launch(Path('build/bench/D2-opt2-integration').resolve(),stage,register)
