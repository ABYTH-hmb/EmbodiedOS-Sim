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
idx=35
st=read(w/'matched-vision-state.json')
prev=read(dest/'vision-pending-v1-qual.audit.json')
assert prev['paired'] and all(r['verified'] and r['pressure'] for r in prev['results'])
assert st['phase']!='running' and st['directory'].endswith('cycles-r34')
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


assert all(v['capture_cadence_used'] and v['snapshot_encoding']=='gzip' and v['snapshot_wire_bytes']<v['snapshot_bytes'] and v['age_ms']<=1500 and v['max_base_mm']<0.1 for v in prev['results'])
assert prev['both_passed'] and all(r['passed'] and r['accepts']==1 and r['rejects']==0 for r in prev['results'])
clock=w/'vision-pending-v1-clock.py'
launch=create(dest/'vision-repeat-v1-qual.py',(dest/'vision-pending-v1-qual.py').read_text())
files=[clock,launch,Path(__file__)]
jobs=read(dest/'vision-pending-v1-qual.json')['runs']
for row in jobs:
 name=row['directory'].rsplit('-r',1)[0]+'-r35'
 seal=read(root/row['side']/'seal.json')
 assert seal['verified'] and seal['top_sha256']==row['seed_image'] and seal['kernel']==row['kernel']
 row.update(index=35,pair=30,directory=name,revision=revision,seed_image=seal['top_sha256'],pending_confirmation=True,registered=fm.stamp())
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
