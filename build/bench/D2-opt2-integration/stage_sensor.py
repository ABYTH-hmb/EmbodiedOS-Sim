from pathlib import Path
import sys,json,subprocess,os,hashlib,shutil
w=Path('build/bench/D2-hwaccel-verification');sys.path.insert(0,str(w));from run_live import host_idle,qemu_pids
host_idle();assert not list(qemu_pids())
base=Path('/tmp/eos-kw-opt1-3-r1'); run_number = int(sys.argv[1]); assert run_number > 0
guest=Path(f'/tmp/eos-opt2-buffer-r{run_number}');guest.mkdir(mode=0o700)
im=guest/'seed.img'; subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(base/'seed.img'),str(im)],check=True)
assert im.stat().st_ino!=(base/'seed.img').stat().st_ino
b=w.parent; root=json.loads((b/'D2-S3-ik-diagnostics-20261209/planned-input.json').read_text())['source'].split('/semantic_robot_sdk_r1pro/')[0]
local=guest/'files';loc=local/'r1pro_abilities/handlers';loc.mkdir(parents=True)
path='r1pro_abilities/handlers/sensor_capture.py'
def dbg(cmd,write=False):return subprocess.run([str(Path.home()/'.local/opt/e2fsprogs-1.47.2/sbin/debugfs')]+(['-w'] if write else [])+['-R',cmd,str(im)],capture_output=True,check=True).stdout
src=dbg('cat '+root+'/'+path)
assert src;(local/path).write_bytes(src)
patch=Path('platform/guest/patches/ability/managed-sensor.opt-in.patch').resolve()
subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(patch)],cwd=local,check=True)
helper='r1pro_abilities/managed_sensor.py'
shutil.copyfile('platform/guest/managed_sensor.py',local/helper)
for f in [path,helper]:
 target=root+'/'+f
 if dbg('stat '+target):dbg('rm '+target,True)
 dbg('write '+str(local/f)+' '+target,True);assert dbg('cat '+target)==(local/f).read_bytes()
 cached=root+'/'+str(Path(f).parent)+'/__pycache__/'+Path(f).stem+'.cpython-313.pyc'
 if dbg('stat '+cached):dbg('rm '+cached,True)
 assert not dbg('stat '+cached)
for f in ['admin-password','starryos.elf']:
 (guest/f).symlink_to((base/f).resolve(strict=True))
shutil.copyfile(base/'smp',guest/'smp')
cfg=json.loads((base/'continue-run.json').read_text());cfg.update(stage=f'D2-opt2-buffer-r{run_number}',port=13240,seed_inode=im.stat().st_ino,mechanisms=['sensor-buffer-import'],modified={f:hashlib.sha256((local/f).read_bytes()).hexdigest() for f in [path,helper]})
(guest/'continue-run.json').write_text(json.dumps(cfg,indent=2))
with (guest/'boot.log').open('x') as log:
 proc=subprocess.Popen([sys.executable,'-Bu',str(w/'run_live.py'),str(guest),'--preheat-only','--review-seconds','0'],env=dict(os.environ,EMBODIED_QEMU_ACCEL='kvm'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print('boot pid',proc.pid)
