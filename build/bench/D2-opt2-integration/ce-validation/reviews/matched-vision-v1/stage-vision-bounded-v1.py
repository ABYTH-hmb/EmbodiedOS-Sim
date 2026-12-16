from pathlib import Path
import sys, os, json, subprocess, time, hashlib, tempfile
from contextlib import ExitStack
sys.path.insert(0,str(Path('scripts/bench').resolve()))
from run_formal_motion import full_lock, qemu_pids
from audit_carry_windows import persist
from stage_pilot_reports import QIMG, DEBUGFS
os.umask(0o077)
w=Path('build/bench/D2-opt2-integration')
b=w.parent
q=w/'ce-validation'
d=Path('scripts/bench')
dest=q/'reviews/matched-vision-v1'
read=lambda f:json.loads(f.read_text())
sha=lambda data:hashlib.sha256(data).hexdigest()
digest=lambda f:sha(f.read_bytes())
src=dest/'v6-source'
base_site=read(b/'D2-S3-ik-diagnostics-20261209/planned-input.json')['source'].split('/semantic_robot_sdk_r1pro/')[0]
def sub(text,a,b):
    assert text.count(a)==1,(a[:70],text.count(a))
    return text.replace(a,b,1)
def create(f,s):
    if f.suffix=='.py':
        compile(s,str(f),'exec')
    if not f.exists():
        with f.open('x') as out:out.write(s)
    assert f.read_text()==s
revision='vision-cas-v1'
root=q/revision
idx=29
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-cas-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r28')
assert all(r['source_age_ms']>450 and r['rejects']==1 and r['capture_cas_used'] for r in prev['results'])
sys.path.insert(0,str(w))
import run_formal_motion as fm
def create(p,code):
 compile(code,str(p),'exec')
 if p.exists():assert p.read_text()==code,p
 else:
  with p.open("x")as f:f.write(code)
 return p
def swap(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)


hook='# Choose a native publication only at source, before the first depth response.\nassert spec.get("bounded_publication") and not spec["formal"]\nbefore_pick=mod.read_text()\nmark=\'        frame = self._frames.latest(key, after_sequence=after_sequence, timeout=10.0)\'\nassert before_pick.count(mark)==1\nextra="""\n        if sensor_id == "camera.depth" and after_sequence == 0:\n            import time, json\n            previous = frame\n            selected_at = time.monotonic_ns()\n            stored = selected_at - previous.captured_mono_ns\n            if stored < 0:\n                raise ValueError("invalid depth source time")\n            # At most one normal publication. Keep the same overall 10s deadline.\n            # The original request clock includes this entire wait.\n            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0\n            if budget > 0:\n                frame = self._frames.latest(key, after_sequence=previous.metadata.sequence,\n                                            timeout=budget/1e9)\n                if (frame.metadata.generation != previous.metadata.generation or\n                    frame.metadata.sequence < previous.metadata.sequence or\n                    frame.captured_mono_ns < previous.captured_mono_ns or\n                    ((frame.metadata.sequence == previous.metadata.sequence) !=\n                     (frame.captured_mono_ns == previous.captured_mono_ns))):\n                    raise ValueError("depth stream changed during bounded wait")\n            done = time.monotonic_ns()\n            event = dict(scene=self.record.instance_id, robot=robot_id, sensor=sensor_id,\n                         generation=frame.metadata.generation, previous=previous.metadata.sequence,\n                         selected=frame.metadata.sequence, previous_ns=previous.captured_mono_ns,\n                         selected_ns=frame.captured_mono_ns, read_ns=selected_at,\n                         returned_ns=done, budget_ns=max(0,budget))\n            with open("""+repr(str((out/\'depth-publication.jsonl\').resolve()))+""","a",encoding="utf-8") as f:\n                f.write(json.dumps(event)+chr(10))\n"""\nmodified=before_pick.replace(mark,"        import time\\n        _request_start = time.monotonic_ns()\\n"+mark+extra)\ncompile(modified,str(mod),\'exec\')\nmod.write_text(modified)\nsave(out/\'depth-publication-patch.json\',dict(before=hashlib.sha256(before_pick.encode()).hexdigest(),after=sha(mod)))\n'
wire_code=(w/'vision-cas-v1-clock.py').read_text()
clock=create(w/'vision-bounded-v1-clock.py',swap(wire_code,'env=dict(os.environ,PYTHONPATH=str(overlay)',hook+'env=dict(os.environ,PYTHONPATH=str(overlay)'))
launch=create(dest/'vision-bounded-v1-qual.py',swap((dest/'vision-cas-v1-qual.py').read_text(),'vision-cas-v1-clock.py','vision-bounded-v1-clock.py'))
files=[clock,launch,Path(__file__)]
jobs=read(dest/'vision-cas-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r29'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['top_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=29,pair=24,directory=name,revision=revision,seed_image=seal['top_sha256'],bounded_publication=True,registered=fm.stamp())
 row['source_sha256'].update({str(f):digest(f)for f in files})
 assert not any(p.exists() for p in [b/name, q/'jobs'/(name+'.json'),q/'runs'/(name+'.json'),Path('/tmp')/('eos-'+name[3:])])
 assert all(digest(Path(p))==h for p,h in row['source_sha256'].items())
assert not list(fm.qemu_pids())
persist(launch.with_suffix('.json'),dict(runs=jobs,formal=False))
with launch.with_suffix('.log').open('x')as out:
 p=subprocess.Popen([sys.executable,'-Bu',str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print(p.pid)

end=time.monotonic()+25
while not (q/'jobs'/(jobs[0]['directory']+'.json')).is_file():
 if p.poll()!=None or time.monotonic()>end:raise RuntimeError('No new registered first guest')
 time.sleep(.4)
with launch.with_suffix('.audit.log').open('x')as out:
 watcher=subprocess.Popen([sys.executable,'-Bu',str(d/'watch_vision_qualification_pair.py'),str(launch)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
 print('watcher',watcher.pid)
