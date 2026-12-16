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
revision='vision-poll-v1'
root=q/revision
idx=34
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-poll-v1-qual.audit.json')
assert prev['paired'] and all(r['verified'] and r['pressure'] for r in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r33')
assert not list(qemu_pids())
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


assert any(r['source_age_ms']>400 and r['runtime_frame_ms']>150 and r['rejects']==1 for r in prev['results'])
code='assert spec[\'pending_observation\'] and not spec[\'formal\']\nhub=overlay/\'plugin_mujoco/streaming/latest_frame.py\'\ncamera=overlay/\'plugin_mujoco/native/backend.py\'\ndef verified_patch(p, pairs):\n    initial=p.read_text()\n    text=initial\n    for oldpiece,newpiece in pairs:\n        assert text.count(oldpiece)==1,oldpiece\n        text=text.replace(oldpiece,newpiece)\n    compile(text,str(p),\'exec\')\n    p.write_text(text)\n    return dict(before=hashlib.sha256(initial.encode()).hexdigest(),after=sha(p))\n# A thread-local reference is never transferred between streams. A completed\n# sample remains identified by the sequence assigned by LatestFrameHub.\nhub_patch=verified_patch(hub,[\n("class LatestFrameHub:", """_active_native_sample = threading.local()\n\ndef mark_render_copy(stamp):\n    owner = getattr(_active_native_sample, \'pending\', None)\n    if owner is not None:\n        producer, seq = owner\n        with producer.condition:\n            producer.pending_native = (seq, stamp)\n\nclass LatestFrameHub:"""),\n("                frame = producer.source(next_sequence)", """                _active_native_sample.pending = producer, next_sequence\n                try:\n                    frame = producer.source(next_sequence)\n                finally:\n                    del _active_native_sample.pending"""),\n("    def latest(self, key:", """    def pending_time(self, key, previous):\n        with self._lock:\n            active = self._producers[key]\n        with active.condition:\n            if active.error is not None:\n                raise active.error\n            if active.frame is not previous:\n                return active.frame.captured_mono_ns if active.frame is not None else 0\n            seq, stamp = getattr(active, "pending_native", (0,0))\n            return stamp if seq > previous.metadata.sequence else 0\n\n    def latest(self, key:""")])\ncam_patch=verified_patch(camera,[("                capture_clock.append(monotonic_ns())","""                capture_clock.append(monotonic_ns())\n                from plugin_mujoco.streaming.latest_frame import mark_render_copy\n                mark_render_copy(capture_clock[-1])""")])\nupdate=verified_patch(mod,[("            budget = min(400_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 else 0","""            pending = self._frames.pending_time(key, previous)\n            # Only wait on a real, newer physical sample already being encoded.\n            # Avoid waiting for a future camera tick. The unchanged request\n            # clock includes all encoding, transport and scheduling delays.\n            budget = min(100_000_000, stored-100_000_000, _request_start+10_000_000_000-selected_at) if stored>250_000_000 and pending>previous.captured_mono_ns else 0"""),\n("returned_ns=done, budget_ns=max(0,budget))","returned_ns=done, budget_ns=max(0,budget), pending_ns=pending)")])\nsave(out/\'render-observation.json\',dict(camera=cam_patch,hub=hub_patch,instance=update))\n'
mark="env=dict(os.environ,PYTHONPATH=str(overlay)"
clock=create(w/'vision-pending-v1-clock.py',swap((w/'vision-poll-v1-clock.py').read_text(),mark,code+mark))
launch=create(dest/'vision-pending-v1-qual.py',swap((dest/'vision-poll-v1-qual.py').read_text(),'vision-poll-v1-clock.py','vision-pending-v1-clock.py'))
files=[clock,launch,Path(__file__)]
jobs=read(dest/'vision-poll-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r34'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['top_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=34,pair=29,directory=name,revision=revision,seed_image=seal['top_sha256'],pending_observation=True,registered=fm.stamp())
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
