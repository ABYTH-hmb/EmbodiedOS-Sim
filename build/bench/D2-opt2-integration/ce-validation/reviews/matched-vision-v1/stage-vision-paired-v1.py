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
revision='vision-wire-v1'
root=q/revision
idx=25
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-wire-v1-qual.audit.json')
assert prev['paired'] and not prev['both_passed'] and all(v['capture_terminal_used'] for v in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r24')
assert any(r['timing_ms']['receive']>500 and r['standby_used'] for r in prev['results'])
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


hook='# Start the regular depth producer during RGB delivery of this same RGBD job.\nmod=overlay/\'plugin_mujoco/runtime/instance.py\'\nold=mod.read_text()\ni=old.index("    def encoded_sensor_frame(")\nj=old.index("        descriptor = next(",i)\nk=old.index("        self._frames.ensure(key, descriptor.fps, produce)",j)\nk=old.index(chr(10),k)+1\nret="        return self._frames.latest(key, after_sequence=after_sequence, timeout=10.0)"\nix=old.index(ret,k)\nassert \'camera.depth\' not in old[j:k] and \'after_sequence\' not in old[j:k]\nhelper="    def _start_native_camera(self, robot_id: str, sensor_id: str) -> str:\\n"+old[j:k]+"        return key\\n\\n"\nrecord=repr(str((out/\'producer-starts.jsonl\').resolve()))\nnew=old[:i]+helper+old[i:j]+"        key = self._start_native_camera(robot_id, sensor_id)\\n"+old[k:ix]+ret.replace("return ","frame = ")+"""\n        if sensor_id == "camera.rgb" and after_sequence == 0:\n            import time, json\n            begin = time.monotonic_ns()\n            self._start_native_camera(robot_id, "camera.depth")\n            done = time.monotonic_ns()\n            event=dict(begin_ns=begin, end_ns=done, sensor=sensor_id, generation=frame.metadata.generation,\n                       sequence=frame.metadata.sequence, robot=robot_id, scene=self.record.instance_id)\n            with open("""+record+""","a",encoding="utf-8") as file:\n                file.write(json.dumps(event)+chr(10))\n        return frame"""+old[ix+len(ret):]\ncompile(new,str(mod),\'exec\')\nmod.write_text(new)\nsave(out/\'producer-patch.json\',dict(before=hashlib.sha256(old.encode()).hexdigest(),after=sha(mod)))\n'
wire_code=(w/'vision-wire-v1-clock.py').read_text()
clock=create(w/'vision-paired-v1-clock.py',swap(wire_code,'env=dict(os.environ,PYTHONPATH=str(overlay)',hook+'env=dict(os.environ,PYTHONPATH=str(overlay)'))
launch=create(dest/'vision-paired-v1-qual.py',swap((dest/'vision-wire-v1-qual.py').read_text(),'vision-wire-v1-clock.py','vision-paired-v1-clock.py'))
files=[clock,launch,Path(__file__)]
jobs=read(dest/'vision-wire-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r25'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['top_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=25,pair=20,directory=name,revision=revision,seed_image=seal['top_sha256'],paired_producer=True,registered=fm.stamp())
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
