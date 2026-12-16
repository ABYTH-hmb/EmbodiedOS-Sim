"""Install the candidate-source check into a private copy of a proven independent Opt2 disk."""
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

work=Path(__file__).resolve().parent
guest=Path(sys.argv[1])
donor=Path(sys.argv[2])
trial=work.parent/("D2-"+guest.name[4:])
external=len(sys.argv)==4
image=Path(sys.argv[3]) if external else guest/"seed.img"
if external and not (guest.name.startswith("eos-diag-reobserve-fixed-") and image.name=="private.raw"
                     and image.parent.name.startswith(guest.name+"-") and image.parent.parent in
                     [Path("/dev/shm"),Path("/mnt/c/Users/aaaaa/AppData/Local/Temp")]):
    raise ValueError("Unexpected private raw staging path")
reobserve=guest.name.startswith(("eos-diag-reobserve-opt2-feedback-","eos-diag-reobserve-fixed-opt2-feedback-","eos-diag-reobserve-fixed-opt12-cycles-"))
dispatch=reobserve or guest.name.startswith("eos-diag-dispatch-opt2-feedback-")
if (not (dispatch or guest.name.startswith("eos-diag-candidate-opt2-feedback-")) or guest.parent!=Path("/tmp")
        or image.is_symlink() or not image.is_file() or image.samefile(donor/"seed.img")):
    raise ValueError("A distinct regular private raw disk is required")
root=json.loads((work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json").read_text())["source"].split("/semantic_robot_sdk_r1pro/")[0]
debugger=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
stage=guest/"candidate-changes"
stage.mkdir()
def debug(command,write=False):
    return subprocess.run([str(debugger)]+(["-w"] if write else [])+["-R",command,str(image)],
                          capture_output=True,check=True).stdout
paths=["r1pro_abilities/handlers/grasp_planning.py","r1pro_abilities/handlers/object_perception.py"]
if dispatch:
    paths.extend(["r1pro_abilities/service.py","semantic_robot_sdk_r1pro/backends/mujoco.py"])
for name in paths:
    dest=stage/name
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(debug("cat "+root+"/"+name))
    assert dest.stat().st_size
patch=Path("platform/guest/patches/ability/candidate-source.opt-in.patch").resolve()
subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(patch)],check=True,cwd=stage)
module="r1pro_abilities/managed_candidate_source.py"
shutil.copyfile("platform/guest/managed_candidate_source.py",stage/module)
paths.append(module)
if dispatch:
    extension=Path("platform/guest/patches/ability/grasp-dispatch.opt-in.patch").resolve()
    subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(extension)],check=True,cwd=stage)
    module="r1pro_abilities/managed_grasp_dispatch.py"
    shutil.copyfile("platform/guest/managed_grasp_dispatch.py",stage/module)
    paths.append(module)
if reobserve:
    reobserve_patch=Path("platform/guest/patches/ability/grasp-reobserve.opt-in.patch").resolve()
    subprocess.run(["patch","--batch","--fuzz=0","-p1","-i",str(reobserve_patch)],check=True,cwd=stage)
    reobserve_module="r1pro_abilities/managed_grasp_reobserve.py"
    shutil.copyfile("platform/guest/managed_grasp_reobserve.py",stage/reobserve_module)
    paths.append(reobserve_module)
def install(local,target):
    if debug("stat "+target):
        debug("rm "+target,True)
    debug("write "+str(local)+" "+target,True)
    if debug("cat "+target)!=local.read_bytes():
        raise ValueError("Private disk readback differs for "+target)
hashes={}
for name in paths:
    src=stage/name
    ast.parse(src.read_text())
    install(src,root+"/"+name)
    cache=root+"/"+str(Path(name).parent)+"/__pycache__/"+src.stem+".cpython-313.pyc"
    if debug("stat "+cache):
        debug("rm "+cache,True)
    if debug("stat "+cache):
        raise ValueError("Stale cached module")
    hashes[name]=hashlib.sha256(src.read_bytes()).hexdigest()
settings=[("candidate-source-mode","observe\n"),("vision-gate.json",'{"mode":"kernel"}\n')]
if dispatch: settings.append(("grasp-dispatch-mode","reobserve\n" if reobserve else "enforce\n"))
for file,value in settings:
    src=stage/file
    src.write_text(value)
    install(src,"/etc/embodied-platform/"+file)
with (trial/("raw-candidate-image.json" if external else "candidate-image.json")).open("x") as out:
    json.dump(dict(modules=hashes,seed_inode=image.stat().st_ino,donor_inode=(donor/"seed.img").stat().st_ino,
                   feature="candidate-source-check",reobserve_patch_sha256=hashlib.sha256(reobserve_patch.read_bytes()).hexdigest() if reobserve else None,dispatch_patch_sha256=hashlib.sha256(extension.read_bytes()).hexdigest() if dispatch else None,patch_sha256=hashlib.sha256(patch.read_bytes()).hexdigest()),out,indent=2)
