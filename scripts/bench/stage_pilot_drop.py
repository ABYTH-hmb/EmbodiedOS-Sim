"""F2 qualification: redirect only the guest's Pilot WS peer through an owned loopback relay."""
import json
import hashlib
import tempfile
import subprocess
from pathlib import Path
from stage_load_probe import QIMG, DEBUGFS, read, sha

REVISION="pilot-drop-v1"
BASE="lift-stage-v1"
PORT=19289
INIT="/opt/embodied-platform/init.sh"
ORIGINAL="3d22113a568750955a4966fca823d0ca0c6cdad1cc2a8836d9e24053ca1033a9"
def digest(b):
    return hashlib.sha256(b).hexdigest()

def descriptor(dest,parent,init_sha):
    image=dest/"seed.img"
    base=Path(parent["image"])
    chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    assert Path(chain[0]["full-backing-filename"]).samefile(base)
    assert sha(base)==parent["top_sha256"]
    return dict(parent,measurement_revision=REVISION, image=str(image), image_inode=image.stat().st_ino,
                top_sha256=sha(image),chain=chain,bytes_allocated=image.stat().st_blocks*512,
                pilot_drop=dict(before=ORIGINAL,after=init_sha,relay=PORT,builder=sha(Path(__file__)),
                                base=BASE,parent_sha256=parent["top_sha256"]))

def verify(work, group, seal):
    q=work.resolve()/"ce-validation"
    parent=read(q/BASE/group/"seal.json")
    dest=q/REVISION/group
    assert seal==descriptor(dest,parent,seal["pilot_drop"]["after"])
    assert seal["pilot_drop"]["after"]!=ORIGINAL and seal["group"]==group
    return parent

def stage(work,group):
    from measurement_kernel import inode_reader_kernel
    work=work.resolve()
    assert group in ("independent","joint")
    q=work/"ce-validation"
    parent=read(q/BASE/group/"seal.json")
    inode_reader_kernel(work,group,parent,parent["control_kernel"])
    base=Path(parent["image"])
    assert sha(base)==parent["top_sha256"]
    dest=q/REVISION/group
    dest.mkdir(parents=True,exist_ok=False)
    image=dest/"seed.img"
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"snapshot.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def cmd(line,write=False):
            return subprocess.run([DEBUGFS]+(["-w"] if write else [])+["-R",line,raw],capture_output=True,check=True).stdout
        init=cmd("cat "+INIT)
        anchor=b'pilot_ws_peer=$(connect_addr "$SEMANTIC_WEB_ADDR")'
        assert digest(init)==ORIGINAL and init.count(anchor)==1
        result=init.replace(anchor,f"pilot_ws_peer=10.0.2.2:{PORT}".encode())
        local=Path(tmp)/"start.sh"
        local.write_bytes(result)
        cmd("rm "+INIT,True)
        cmd("write "+str(local)+" "+INIT,True)
        cmd("set_inode_field "+INIT+" mode 0100755",True)
        assert cmd("cat "+INIT)==result and b"0755" in cmd("stat "+INIT)
        root=read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
        assert digest(cmd("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py"))==parent["original_solver_sha256"]
        assert digest(cmd("cat /opt/embodied-platform/bin/semantic-server"))==parent["modules"]["semantic-server"]["after"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
    seal=descriptor(dest,parent,digest(result))
    assert verify(work,group,seal)==parent
    with (dest/"seal.json").open("x")as stream:
        json.dump(seal,stream,indent=2)
    print(group,seal['top_sha256'][:16],digest(result)[:16],flush=True)
