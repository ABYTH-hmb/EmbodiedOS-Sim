import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("group", choices=("opt1","fair"))
p.add_argument("budget",choices=("3","24"))
p.add_argument("run_number",type=int)
a=p.parse_args()
os.umask(0o077)
root=Path.cwd()
work=root/"build/bench/D2-hwaccel-verification"
source=Path("/tmp/eos-s3-budget24-seed/seed.img")
trial=Path("/tmp/eos-waypoint-"+a.budget)
image=trial/"seed.img"
debugfs=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
path=json.loads((root/"build/bench/D2-S3-ik-diagnostics-20261209/planned-input.json").read_text())["source"]
base=(root/"build/bench/D2-S3-ik-diagnostics-20261209/local_kinematics-budget24.py").read_bytes()
candidate=(work/"local_kinematics-waypoint.py").read_bytes()
if a.budget=="3":
    assert candidate.count(b"time_budget_s: float = 24.0")==1
    candidate=candidate.replace(b"time_budget_s: float = 24.0",b"time_budget_s: float = 3.0")
def command(cmd,write=False):
    return subprocess.run([str(debugfs)]+(["-w"] if write else [])+["-R",cmd,str(image)],capture_output=True,check=True).stdout
if not image.exists():
    trial.mkdir(mode=0o700)
    subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(source),str(image)],check=True)
    assert image.stat().st_ino != source.stat().st_ino
    assert command("cat "+path)==base
    newfile=trial/"local_kinematics.py"
    newfile.write_bytes(candidate)
    pyc=path.rsplit("/",1)[0]+"/__pycache__/local_kinematics.cpython-313.pyc"
    if command("cat "+pyc):
        command("rm "+pyc,True)
    command("rm "+path,True)
    command("write "+str(newfile)+" "+path,True)
    assert not command("cat "+pyc)
assert command("cat "+path)==candidate
assert hashlib.sha256(command("cat "+path)).digest()==hashlib.sha256(candidate).digest()
template=Path("/tmp/eos-s3-"+a.group+"-ik24-1209")
guest=Path("/tmp/eos-kw-"+a.group+"-"+a.budget+"-r"+str(a.run_number))
guest.mkdir(mode=0o700)
(guest/"seed.img").symlink_to(image)
for n in ["admin-password","starryos.elf"]:
    (guest/n).symlink_to((template/n).resolve(strict=True))
(guest/"smp").write_text("1\n")
cfg=json.loads((template/"continue-run.json").read_text())
cfg.update(stage=f"D2-{a.group}-KVM-waypoint{a.budget}-r{a.run_number}",port=13214 if a.group=="opt1" else 13212,
           seed_inode=image.stat().st_ino,solver_wall_budget_s=float(a.budget),diagnostic_sha256=hashlib.sha256(candidate).hexdigest(),
           qemu_accel="kvm", model_base_url="https://api.deepseek.com/v1")
(guest/"continue-run.json").write_text(json.dumps(cfg,indent=2))
print(cfg["stage"],guest)
