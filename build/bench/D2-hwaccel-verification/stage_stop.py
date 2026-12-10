"""Install the corrected stop dispatch in a separate disk, then select it in never-booted cases."""
import hashlib,json,os,subprocess
from pathlib import Path
os.umask(0o077)
work=Path("build/bench/D2-hwaccel-verification")
image=Path("/tmp/eos-waypoint-stop3/seed.img");base=Path("/tmp/eos-waypoint-3/seed.img")
dbg=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
solver=json.loads(Path("build/bench/D2-S3-ik-diagnostics-20261209/planned-input.json").read_text())["source"]
target=solver.rsplit("semantic_robot_sdk_r1pro/",1)[0]+"r1pro_abilities/handlers/navigation.py"
candidate=(work/"navigation-confirm-hold.py").resolve()
def img(command,w=False):
    return subprocess.run([str(dbg)]+(["-w"] if w else [])+["-R",command,str(image)],check=True,capture_output=True).stdout
if not image.exists():
    image.parent.mkdir(mode=0o700)
    subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(base),str(image)],check=True)
    assert image.stat().st_ino!=base.stat().st_ino
    assert hashlib.sha256(img("cat "+target)).hexdigest()=="e60bcd068cdfa51f8d5f52bad0da83fb25233b1dcbe787a516ba760c5eda7074"
    pyc=target.rsplit("/",1)[0]+"/__pycache__/navigation.cpython-313.pyc"
    if img("cat "+pyc):img("rm "+pyc,True)
    img("rm "+target,True);img("write "+str(candidate)+" "+target,True)
    assert not img("cat "+pyc)
assert img("cat "+target)==candidate.read_bytes()
for guest in map(Path, __import__("sys").argv[1:]):
    assert not (guest/"run").exists()
    cfg=json.loads((guest/"continue-run.json").read_text())
    assert hashlib.sha256(img("cat "+solver)).hexdigest()==cfg["diagnostic_sha256"]
    assert (guest/"seed.img").resolve()==base
    new=guest/"seed-stop.img";new.symlink_to(image);os.replace(new,guest/"seed.img")
    cfg.update(seed_inode=image.stat().st_ino,navigation_stop_sha256=hashlib.sha256(candidate.read_bytes()).hexdigest())
    (guest/"continue-run.json").write_text(json.dumps(cfg,indent=2))
    print(guest,cfg["navigation_stop_sha256"],flush=True)
