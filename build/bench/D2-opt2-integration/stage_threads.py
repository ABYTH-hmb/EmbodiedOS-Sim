"""Build a fresh control/perception scheduling trial on the verified real-frame seed."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = Path.cwd()
WORK = ROOT / 'build/bench/D2-hwaccel-verification'
sys.path.insert(0,str(WORK))
sys.path.insert(0,str(ROOT / 'platform/guest'))
from prepare import build_scheduler_library
from run_live import host_idle, qemu_pids

def main(run_number, kernel=None, *, worker=False, scheduler=True):
    if run_number < 1: raise ValueError("Run number must be positive")
    host_idle()
    if list(qemu_pids()): raise RuntimeError("An existing guest owns the simulator")
    base = Path('/tmp/eos-opt2-buffer-r2')
    validated = WORK.parent / 'D2-opt2-buffer-r2'
    assert json.loads((validated/'exp_a/scene-release.json').read_text())['guest_released']
    assert (validated/'verified-camera-artifacts.json').is_file()
    variant = ('opt12-worker' if scheduler else 'opt2-worker') if worker else 'opt12-threads'
    guest = Path(f'/tmp/eos-{variant}-r{run_number}')
    guest.mkdir(mode=0o700)
    image = guest / 'seed.img'
    subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(base/'seed.img'),str(image)],check=True)
    assert image.stat().st_ino != (base/'seed.img').stat().st_ino
    tool = Path.home()/'.local/opt/e2fsprogs-1.47.2/sbin/debugfs'
    def debug(command, write=False):
        return subprocess.run([str(tool)]+(['-w'] if write else [])+['-R',command,str(image)],capture_output=True,check=True).stdout
    root = json.loads((WORK.parent/'D2-S3-ik-diagnostics-20261209/planned-input.json').read_text())['source'].split('/semantic_robot_sdk_r1pro/')[0]
    files = guest/'files'
    package = files/'r1pro_abilities'
    (package/'handlers').mkdir(parents=True)
    modules = ['sensor_capture','object_perception','manipulator_motion','navigation']
    if worker:modules.append('grasp_planning')
    for name in modules:
        path = package/'handlers'/f'{name}.py'
        data = debug('cat '+root+'/'+str(path.relative_to(files)))
        assert data
        path.write_bytes(data)
    options = []
    if scheduler:options.append(('managed-threads','managed_threads.py'))
    if worker:options.append(('managed-accel','managed_accel.py'))
    for option,module in options:
        patch = ROOT / f'platform/guest/patches/ability/{option}.opt-in.patch'
        subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(patch)],cwd=files,check=True)
        shutil.copyfile(ROOT/'platform/guest'/module,package/module)
    build_scheduler_library(package/'libembodied_sched.so')
    versions = {}
    for path in package.rglob('*'):
        if not path.is_file(): continue
        rel = str(path.relative_to(files));target = root+'/'+rel
        if debug('stat '+target): debug('rm '+target,True)
        debug('write '+str(path)+' '+target,True)
        assert debug('cat '+target)==path.read_bytes()
        versions[rel]=hashlib.sha256(path.read_bytes()).hexdigest()
        if path.suffix=='.py':
            cache=root+'/'+str(path.parent.relative_to(files))+'/__pycache__/'+path.stem+'.cpython-313.pyc'
            if debug('stat '+cache):debug('rm '+cache,True)
            assert not debug('stat '+cache)
    for name in ('admin-password','starryos.elf'):
        source = kernel if name=='starryos.elf' and kernel is not None else base/name
        (guest/name).symlink_to(source.resolve(strict=True))
    shutil.copyfile(base/'smp',guest/'smp')
    cfg=json.loads((base/'continue-run.json').read_text())
    cfg.update(stage=f'D2-{variant}-r{run_number}',port=13242,seed_inode=image.stat().st_ino,
               mechanisms=['sensor-buffer-import']+(['ability-scheduler'] if scheduler else [])+(['worker-accel'] if worker else []),modified={**cfg['modified'],**versions})
    if kernel is not None:
        cfg.update(kernel_path=str(kernel.resolve()), budget_diagnostics=True,
                   kernel_sha256=hashlib.sha256(kernel.read_bytes()).hexdigest())
    (guest/'continue-run.json').write_text(json.dumps(cfg,indent=2))
    with (guest/'boot.log').open('x') as log:
        subprocess.run([sys.executable,'-Bu',str(WORK/'run_live.py'),str(guest),'--preheat-only','--review-seconds','0'],
                       env=dict(os.environ,EMBODIED_QEMU_ACCEL='kvm'),stdout=log,stderr=subprocess.STDOUT,check=True)
    return guest

if __name__=='__main__':
    main(int(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
