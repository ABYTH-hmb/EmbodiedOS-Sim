"""Expose the runtime-advertised asset path in a private copy of the matched Linux guest."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

ROOT=Path("/tmp/eos-stock014-board")
DEBUG=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
PARENT=Path("/home/oslab/.local/share/semantic/releases/0.1.0-musl.3/assets")
LINK=PARENT/"mujoco"
TARGET=Path("/tmp/eos-linux014-qualified/install/current/assets/mujoco")
REL=Path("robot/r1_pro_tote_gripper/meshes/r1_pro_tote_gripper.urdf")


def stage(out):
    src=ROOT/"stock.img"
    dest=ROOT/"stock-asset-path-r6.img"
    if dest.exists():
        raise RuntimeError("A previous staged disk already exists")
    if shutil.disk_usage(ROOT).free < src.stat().st_blocks*512+1024**3:
        raise RuntimeError("Insufficient allocated space for a private disk")
    subprocess.run(["cp","--reflink=auto","--sparse=always","--",str(src),str(dest)],check=True)
    assert src.stat().st_ino!=dest.stat().st_ino
    def run(image, command, write=False):
        args=[str(DEBUG)]+(["-w"] if write else [])+["-R",command,str(image)]
        return subprocess.run(args,check=True,capture_output=True).stdout
    local_data=run(dest,"cat "+str(TARGET.resolve()/REL))
    assert local_data==((LINK/REL).read_bytes())==(TARGET/REL).read_bytes() and len(local_data)>0
    assert not run(src,"stat "+str(LINK))
    for d in [*reversed(PARENT.parents),PARENT]:
        if d==Path("/") or run(dest,"stat "+str(d)): continue
        run(dest,"mkdir "+str(d),True)
        assert b"Type: directory" in run(dest,"stat "+str(d))
    run(dest,f"symlink {LINK} {TARGET}",True)
    link_stat=run(dest,"stat "+str(LINK)).decode()
    assert "Type: symlink" in link_stat and str(TARGET) in link_stat
    receipt=dict(source_image=str(src),source_inode=src.stat().st_ino,staged_image=str(dest),staged_inode=dest.stat().st_ino,
                 missing_guest_path=str(LINK/REL),link_target=str(TARGET),urdf_bytes=len(local_data),
                 same_urdf_sha256=hashlib.sha256(local_data).hexdigest(),guest_link=link_stat.splitlines()[-1])
    (out/"asset-path-verification.json").write_text(json.dumps(receipt,indent=2))
    return dest
