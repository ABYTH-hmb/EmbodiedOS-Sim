"""F2 v2. Layer an opt-in Pilot binary over the sealed single-relay image."""
from pathlib import Path
import tempfile
import subprocess
import os
import sys
import json
from stage_pilot_drop import digest, INIT, verify as verify_route, REVISION as PRIOR
from stage_load_probe import read, sha, QIMG, DEBUGFS

REVISION="pilot-drop-v2"
SRC=Path(__file__).resolve().parents[2]/"platform/guest"
PATCH=SRC/"patches/pilot/offline-actions.opt-in.patch"

def build(work):
    sys.path.insert(0,str(SRC))
    from prepare import patch_semantic_sources
    root=work.resolve()/"ce-validation"/REVISION
    root.mkdir(exist_ok=False)
    for mode in ("baseline","reports"):
        scratch=root/mode
        target=scratch/"semantic-pilot"
        files=("internal/pilot/abilityframework.go","internal/pilot/abilityframework_test.go","internal/pilot/remote.go")
        patches=("task-status-retry.patch","embodied-pilot.patch")+((PATCH.name,)if mode=="reports"else ())
        source,overlay=patch_semantic_sources(scratch,"pilot",files,patches)
        env=dict(os.environ,CGO_ENABLED="0",GOOS="linux",GOARCH="amd64",GOTOOLCHAIN="local",GOPROXY="off")
        go=Path.home()/".local/opt/go-1.25.4/bin/go"
        subprocess.run([go,"build","-overlay",overlay,"-trimpath","-buildvcs=false","-tags=netgo,osusergo",
                        "-o",target,"./cmd/semantic-pilot"],cwd=source,env=env,check=True)
        print(mode,sha(target)[:16],flush=True)
    assert sha(root/"baseline/semantic-pilot")==sha(root.parent/"stop-wal-v1/binaries/original/bin/semantic-pilot")
    assert sha(root/"reports/semantic-pilot")!=sha(root/"baseline/semantic-pilot")

def descriptor(dest,parent):
    image=dest/"seed.img"
    chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    base=Path(parent["image"])
    assert sha(base)==parent["top_sha256"] and Path(chain[0]["full-backing-filename"]).samefile(base)
    change={"semantic-pilot":dict(before=sha(dest.parent/"baseline/semantic-pilot"),after=sha(dest.parent/"reports/semantic-pilot"))}
    return dict(parent,measurement_revision=REVISION,image=str(image),image_inode=image.stat().st_ino,
                top_sha256=sha(image),bytes_allocated=image.stat().st_blocks*512,chain=chain,
                reports=dict(patch=sha(PATCH),builder=sha(Path(__file__)),parent_sha256=parent["top_sha256"]),
                modules={**parent["modules"],**change},measurement_modules={**parent["measurement_modules"],**change})

def verify(work,group,seal):
    q=work.resolve()/"ce-validation"
    parent=read(q/PRIOR/group/"seal.json")
    assert descriptor(q/REVISION/group,parent)==seal
    return verify_route(work,group,parent)

def stage(work,group):
    sys.path.insert(0,str(SRC))
    from prepare import BUNDLE
    from measurement_kernel import inode_reader_kernel
    q=work.resolve()/"ce-validation"
    parent=read(q/PRIOR/group/"seal.json")
    inode_reader_kernel(work.resolve(),group,parent,parent["control_kernel"])
    base=Path(parent["image"])
    assert sha(base)==parent["top_sha256"]
    dest=q/REVISION/group
    dest.mkdir(exist_ok=False)
    image=dest/"seed.img"
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        raw=Path(tmp)/"source.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw],check=True)
        def debug(line,write=False):
            return subprocess.run([DEBUGFS]+(["-w"]if write else [])+["-R",line,raw],capture_output=True,check=True).stdout
        binary=dest.parent/"reports/semantic-pilot"
        for path in ("/opt/embodied-platform/bin/semantic-pilot","/opt/embodied-platform/robot-bundles/"+BUNDLE+"/bin/semantic-pilot"):
            assert digest(debug("cat "+path))==sha(dest.parent/"baseline/semantic-pilot")
            debug("rm "+path,True)
            debug("write "+str(binary)+" "+path,True)
            debug("set_inode_field "+path+" mode 0100755",True)
            assert digest(debug("cat "+path))==sha(binary) and b"0755" in debug("stat "+path)
        assert digest(debug("cat "+INIT))==parent["pilot_drop"]["after"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
    seal=descriptor(dest,parent)
    verify(work,group,seal)
    with (dest/"seal.json").open("x")as stream:json.dump(seal,stream,indent=2)
    print(group,seal["top_sha256"][:14],flush=True)
