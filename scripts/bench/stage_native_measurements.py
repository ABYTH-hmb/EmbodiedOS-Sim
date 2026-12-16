"""Seal a private measurement layer over a verified placement-worker image."""
import argparse
import sys
import os
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from stage_hold_first_seed import read, sha


def stage(work, group, revision, navigation=False, posture=False, p2a=False, fresh_depth=False, vision_pilot=False, reconcile=False, close_depth=False, reobserve=False, release_depth=False, fresh_model_connections=False, early_eof_retry=False, load_recovery=False, place_reobserve=False, locate_depth=False):
    src = Path("platform/guest").resolve()
    initial = read(work / "placement-worker-repair" / group / "seal.json")
    parent = Path(initial["image"])
    assert initial["verified"] and sha(parent) == initial["top_sha256"]
    out = work / "ce-validation" / revision / group
    out.mkdir(parents=True)
    qimg = Path.home()/".local/opt/qemu-8.2.2/bin/qemu-img"
    debugfs = Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    root = read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    image = out / "seed.img"
    modules = {}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        scratch = Path(tmp)
        raw = scratch / "private.raw"
        subprocess.run([qimg,"convert","-U","-f","qcow2","-O","raw",parent,raw],check=True)

        def debug(command, write=False):
            args = [debugfs] + (["-w"] if write else []) + ["-R", command, raw]
            return subprocess.run(args, capture_output=True, check=True).stdout

        package = scratch / "r1pro_abilities"
        (package / "handlers").mkdir(parents=True)
        paths = ["task_models","handlers/object_perception"]
        changes = ["published-depth"]
        additions = ["managed_vision","managed_gate","managed_published_depth"]
        if reconcile:
            assert not any((navigation,posture,p2a,fresh_depth,vision_pilot))
            paths=["managed_clearance_transport"]
            changes=["reconcile-expiry"]
            additions=[]
        if close_depth:
            assert reconcile
            paths.append("managed_gate")
            changes.append("reconcile-close-depth")
        if release_depth:
            assert close_depth and reobserve
            changes.append("reconcile-release-depth")
        if locate_depth:
            assert place_reobserve and not (p2a or navigation or fresh_depth or vision_pilot)
            changes.append("locate-request-depth")
        if place_reobserve:
            assert release_depth and reobserve and early_eof_retry and fresh_model_connections
            paths.append("managed_placement")
            changes.append("placement-expiry-proof")
        if load_recovery:
            assert group=="joint" and release_depth and early_eof_retry and fresh_model_connections
            paths.append("tool_load")
            changes.append("load-mode-recovery")
            additions.append("managed_load_recovery")
        if navigation:
            paths.extend(["service", "execution", "handlers/navigation"])
            changes.extend(["navigation-periods", "navigation-io", "navigation-persistence"])
            additions.append("managed_navigation")
            if posture:
                changes.append("posture-feedback")
        if p2a:
            assert navigation and not posture
            paths.append("managed_candidate_source")
            changes.append("candidate-gate")
        if fresh_depth:
            assert p2a
            paths.append("handlers/sensor_capture")
            changes.append("fresh-capture")
            additions.append("managed_fresh_capture")
        for name in paths:
            binary = debug("cat "+root+"/r1pro_abilities/"+name+".py")
            assert binary
            (package / (name+".py")).write_bytes(binary)
        for change in changes:
            patch = src / "patches/ability" / (change+".opt-in.patch")
            subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",patch],cwd=scratch,check=True)
        for name in additions:
            shutil.copyfile(src/(name+".py"),package/(name+".py"))
        for name in paths + additions:
            local = package / (name+".py")
            ast.parse(local.read_text())
            target = root + "/r1pro_abilities/" + name + ".py"
            previous = debug("cat "+target)
            if previous:
                debug("rm "+target,True)
            debug("write "+str(local)+" "+target,True)
            assert debug("cat "+target) == local.read_bytes()
            cache = str(Path(target).parent / "__pycache__" / (local.stem+".cpython-313.pyc"))
            if debug("stat "+cache):
                debug("rm "+cache,True)
            assert not debug("stat "+cache)
            modules[name] = dict(before=hashlib.sha256(previous).hexdigest() if previous else None,after=sha(local))
        def patch_skill(skill, version, expected, change):
            import io
            import zipfile
            assert close_depth and reconcile
            target=f"/opt/embodied-platform/robot-skills/{skill}-{version}.zip"
            archive=debug("cat "+target)
            digest=lambda data: hashlib.sha256(data).hexdigest()
            assert digest(archive)==expected
            assert not debug(f"stat /var/lib/embodied-platform/data/robot-skills/packages/{skill}/{version}/package.zip")
            entry="scripts/skill.py"
            folder=scratch/skill
            source=folder/entry
            source.parent.mkdir(parents=True)
            overlay=folder/"overlay.zip"
            patch=src/"patches/ability"/(change+".opt-in.patch")
            with zipfile.ZipFile(io.BytesIO(archive)) as old:
                source.write_bytes(old.read(entry))
                subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",patch],cwd=folder,check=True)
                ast.parse(source.read_text())
                with zipfile.ZipFile(overlay,"x") as added:
                    added.comment=old.comment
                    for info in old.infolist():
                        payload=source.read_bytes() if info.filename==entry else old.read(info.filename)
                        added.writestr(info,payload)
            with zipfile.ZipFile(io.BytesIO(archive)) as old, zipfile.ZipFile(overlay) as changed:
                assert old.namelist()==changed.namelist() and changed.testzip() is None
                assert [n for n in old.namelist() if old.read(n)!=changed.read(n)]==[entry]
                skill_record=dict(archive_before=digest(archive),archive_after=sha(overlay),
                                  script_before=digest(old.read(entry)),script_after=digest(changed.read(entry)),
                                  patch_sha=sha(patch),member=entry)
            debug("rm "+target,True)
            debug("write "+str(overlay)+" "+target,True)
            assert debug("cat "+target)==overlay.read_bytes()
            return skill_record
        if reobserve:
            skill_record=patch_skill("grasp-object","0.4.23",
                "bf49f3464eb5e2aa1f02b4805f7dbadc495f0fca74cd7a392a659ac06bf76384","reconcile-reobserve")
        if place_reobserve:
            placement_record=patch_skill("place-object","0.4.42",
                "7540b67a9fdd4978ea285a7823070942d8183e1a2691ee323c4c1ad5923ed82b","place-alignment-reobserve")
        if vision_pilot:
            assert fresh_depth and p2a
            sys.path.insert(0,str(src))
            from prepare import patch_semantic_sources, BUNDLE
            go=shutil.which("go")
            if not go:
                go=next((Path.home()/".local/opt/go-1.25.4").glob("**/bin/go"))
            env=dict(os.environ,CGO_ENABLED="0",GOOS="linux",GOARCH="amd64",GOTOOLCHAIN="local",GOPROXY="off")
            bins=[]
            for opt in (False,True):
                basedir=scratch/("status" if opt else "original")
                paths=("internal/pilot/abilityframework.go","internal/pilot/abilityframework_test.go","internal/pilot/abilitydebug.go")
                patches=("task-status-retry.patch","embodied-pilot.patch")+(("fresh-status.opt-in.patch",) if opt else ())
                source,overlay=patch_semantic_sources(basedir,"pilot",paths,patches)
                binary=(basedir/"semantic-pilot").resolve()
                subprocess.run([str(go),"build","-overlay",overlay,"-trimpath","-buildvcs=false","-tags=netgo,osusergo",
                                "-o",binary,"./cmd/semantic-pilot"],cwd=source,env=env,check=True)
                bins.append(binary)
            targets=["/opt/embodied-platform/bin/semantic-pilot",
                     "/opt/embodied-platform/robot-bundles/"+BUNDLE+"/bin/semantic-pilot"]
            for target in targets:
                fingerprint=hashlib.sha256(debug("cat "+target)).hexdigest()
                assert fingerprint==sha(bins[0]),(target,fingerprint,sha(bins[0]))
            for target in targets:
                debug("rm "+target,True)
                debug("write "+str(bins[1])+" "+target,True)
                debug("set_inode_field "+target+" mode 0100755",True)
                assert b"0755" in debug("stat "+target) and hashlib.sha256(debug("cat "+target)).hexdigest()==sha(bins[1])
            modules["semantic-pilot"]=dict(before=sha(bins[0]),after=sha(bins[1]))
        if fresh_model_connections:
            assert reconcile and close_depth and release_depth and reobserve
            sys.path.insert(0,str(src))
            from prepare import build_compatible_server
            target="/opt/embodied-platform/bin/semantic-server"
            original=hashlib.sha256(debug("cat "+target)).hexdigest()
            builds=[]
            os.environ.update(GOPROXY="off",GOTOOLCHAIN="local")
            for active in (False,True):
                folder=scratch/("isolated-model" if active else "baseline-model")
                (folder/"bin").mkdir(parents=True)
                build_compatible_server(folder,folder,wait_for_robot=False,fresh_model_connections=active,
                                        early_eof_retry=active and early_eof_retry)
                builds.append(folder/"bin/semantic-server")
            assert original==sha(builds[0]) and original!=sha(builds[1])
            debug("rm "+target,True)
            debug("write "+str(builds[1])+" "+target,True)
            debug("set_inode_field "+target+" mode 0100755",True)
            assert b"0755" in debug("stat "+target) and hashlib.sha256(debug("cat "+target)).hexdigest()==sha(builds[1])
            modules["semantic-server"]=dict(before=original,after=sha(builds[1]),
                patch_sha=sha(src/"patches/server/deepseek-transport.opt-in.patch"),fresh_connections=True)
            if early_eof_retry:
                modules["semantic-server"].update(retry_early_eof_once=True,
                    retry_patch_sha=sha(src/"patches/server/deepseek-early-eof.opt-in.patch"))
        solver = debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert solver and hashlib.sha256(solver).hexdigest() == initial["original_solver_sha256"]
        subprocess.run([qimg,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([qimg,"rebase","-q","-f","qcow2","-F","qcow2","-b",parent,image],check=True)
        subprocess.run([qimg,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain = json.loads(subprocess.check_output([qimg,"info","--backing-chain","--output=json",image]))
        assert Path(chain[0]["full-backing-filename"]).samefile(parent)
        assert sha(parent)==initial["top_sha256"]
    seal = dict(initial, measurement_revision=revision, measurement_modules=modules, navigation=navigation, posture=posture, p2a=p2a, fresh_depth=fresh_depth, vision_pilot=vision_pilot,
                image=str(image), image_inode=image.stat().st_ino, parent_sha256=initial["top_sha256"],
                top_sha256=sha(image), chain=chain, bytes_allocated=image.stat().st_blocks*512)
    if reconcile:
        assert modules["managed_clearance_transport"]["before"]==initial["modules"]["managed_clearance_transport"]["after"]
        seal["reconcile"]=True
        if load_recovery:
            seal["load_recovery"]=True
            seal["load_recovery_sha"]=sha(src/"patches/ability/load-mode-recovery.opt-in.patch")
        if reobserve:
            seal["reobserve"]=skill_record
        if locate_depth:
            seal["locate_depth"]=True
            seal["locate_depth_patch_sha"]=sha(src/"patches/ability/locate-request-depth.opt-in.patch")
        if place_reobserve:
            assert modules["managed_placement"]["before"]==initial["modules"]["managed_placement"]["after"]
            seal["place_reobserve"]=placement_record
            seal["placement_expiry_patch_sha"]=sha(src/"patches/ability/placement-expiry-proof.opt-in.patch")
        if release_depth:
            seal["release_depth"]=True
            seal["release_depth_patch_sha"]=sha(src/"patches/ability/reconcile-release-depth.opt-in.patch")
        if close_depth:
            assert modules["managed_gate"]["before"]==initial["modules"]["managed_gate"]["after"]
            seal["close_depth"]=True
            seal["close_depth_patch_sha"]=sha(src/"patches/ability/reconcile-close-depth.opt-in.patch")
        seal["runtime_patch_sha"]=sha(src/"patches/runtime/reconcile-expiry.opt-in.patch")
        seal["modules"]=dict(initial["modules"],**modules)
    with (out/"seal.json").open("x") as stream:
        json.dump(seal,stream,indent=2)
    print(group,seal["top_sha256"],flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("revision")
    parser.add_argument("group",choices=["independent","joint"])
    parser.add_argument("--navigation",action="store_true")
    parser.add_argument("--posture",action="store_true")
    parser.add_argument("--p2a",action="store_true")
    parser.add_argument("--fresh-depth",action="store_true")
    parser.add_argument("--vision-pilot",action="store_true")
    parser.add_argument("--reconcile",action="store_true")
    parser.add_argument("--close-depth",action="store_true")
    parser.add_argument("--reobserve",action="store_true")
    parser.add_argument("--release-depth",action="store_true")
    parser.add_argument("--fresh-model-connections",action="store_true")
    parser.add_argument("--early-eof-retry",action="store_true")
    parser.add_argument("--load-recovery",action="store_true")
    parser.add_argument("--place-reobserve",action="store_true")
    parser.add_argument("--locate-depth",action="store_true")
    args = parser.parse_args()
    if args.early_eof_retry and not args.fresh_model_connections:
        parser.error("Retry tracing requires --fresh-model-connections")
    if not args.revision.replace("-","").isalnum():
        parser.error("Invalid revision name")
    stage(Path("build/bench/D2-opt2-integration").resolve(),args.group,args.revision,args.navigation or args.posture or args.p2a,args.posture,args.p2a,args.fresh_depth,args.vision_pilot,args.reconcile,args.close_depth,args.reobserve,args.release_depth,args.fresh_model_connections,args.early_eof_retry,args.load_recovery,args.place_reobserve,args.locate_depth)
