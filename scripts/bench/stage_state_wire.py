"""Lossless, explicitly negotiated encoding for fresh tool-state reads only."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from stage_load_probe import QIMG, DEBUGFS, once, read, sha

REVISION = "state-wire-v1"
PARENT = "be-admission-v1"
HOST = "exp_d_state_wire.py"


def guest_source(src):
    # Observation, assessment and cutoff remain on the guest. No early request or cache.
    result = once(src, '        response, raw = channel.request("GET", path, None)', '''        response, wire = channel.request("GET", path, None, {
            "Accept-Encoding": "gzip", "X-Embodied-Load-State": "1"})
        received = monotonic()
        import hashlib, zlib
        if response.getheader("Content-Encoding") != "gzip":
            raise BackendUnavailable("Missing load-state encoding")
        raw = zlib.decompress(wire, 31)
        digest = hashlib.sha256(raw).hexdigest()
        if (len(raw) != int(response.getheader("X-Load-Bytes"))
                or digest != response.getheader("X-Load-SHA256")):
            raise BackendUnavailable("Lossless state check failed")''')
    result = once(result,'                             same_connection=current is not None and current is last_socket,',
                  '''                             raw_bytes=len(raw), wire_bytes=len(wire), sha256=digest,
                             wire_end_ns=round(received*1e9),
                             same_connection=current is not None and current is last_socket,''')
    ast.parse(result)
    return result


def host(overlay):
    target = overlay/"plugin_mujoco/api/app.py"
    origin = sha(target)
    src = once(target.read_text(), "    return app\n",
               "    from .exp_d_state_wire import LoadEncoding\n    app.add_middleware(LoadEncoding)\n    return app\n")
    ast.parse(src)
    module = Path(__file__).with_name(HOST)
    with target.with_name(HOST).open("xb") as out:
        out.write(module.read_bytes())
    target.write_text(src)
    return dict(before=origin, after=sha(target), module=sha(module))


def expected(parent, dest, chain, tool):
    image = dest/"seed.img"
    content = guest_source(tool)
    change = dict(before=hashlib.sha256(tool.encode()).hexdigest(),
                  after=hashlib.sha256(content.encode()).hexdigest())
    assert change["before"] == parent["modules"]["tool_load"]["after"]
    return dict(parent, measurement_revision=REVISION, image=str(image), image_inode=image.stat().st_ino,
                top_sha256=sha(image), chain=chain, bytes_allocated=image.stat().st_blocks*512,
                modules={**parent["modules"], "tool_load":change},
                measurement_modules={**parent["measurement_modules"], "tool_load":change},
                wire_parent=parent["top_sha256"], wire_host=sha(Path(__file__).with_name(HOST)),
                wire_change=change)


def verify(work, group, seal):
    dest = work/"ce-validation"/REVISION/group
    parent = read(work/"ce-validation"/PARENT/group/"seal.json")
    assert Path(seal["chain"][0]["full-backing-filename"]).samefile(parent["image"])
    assert sha(Path(parent["image"])) == parent["top_sha256"]
    assert seal == expected(parent, dest, seal["chain"], (dest/"tool_load.original.py").read_text())
    return parent


def stage(work, group):
    root = read(work.parent/"D2-S3-ik-diagnostics-20261209/planned-input.json")["source"].split("/semantic_robot_sdk_r1pro/")[0]
    parent = read(work/"ce-validation"/PARENT/group/"seal.json")
    base = Path(parent["image"])
    assert sha(base)==parent["top_sha256"] and base.stat().st_ino==parent["image_inode"]
    dest = work/"ce-validation"/REVISION/group
    dest.mkdir(parents=True,exist_ok=False)
    image = dest/"seed.img"
    with tempfile.TemporaryDirectory(dir=dest) as name:
        raw = Path(name)/"image.raw"
        subprocess.run([QIMG,"convert","-f","qcow2","-O","raw",base,raw], check=True)
        def debug(cmd, write=False):
            return subprocess.run([DEBUGFS]+(["-w"] if write else [])+["-R",cmd,raw],check=True,capture_output=True).stdout
        path = root+"/r1pro_abilities/tool_load.py"
        original = debug("cat "+path)
        assert hashlib.sha256(original).hexdigest()==parent["modules"]["tool_load"]["after"]
        (dest/"tool_load.original.py").write_bytes(original)
        content = guest_source(original.decode()).encode()
        local = Path(name)/"tool_load.py"
        local.write_bytes(content)
        debug("rm "+path,True)
        debug("write "+str(local)+" "+path,True)
        assert debug("cat "+path)==content
        cache = root+"/r1pro_abilities/__pycache__/tool_load.cpython-313.pyc"
        if debug("stat "+cache):
            debug("rm "+cache,True)
        assert not debug("stat "+cache)
        solver = debug("cat "+root+"/semantic_robot_sdk_r1pro/providers/local_kinematics.py")
        assert hashlib.sha256(solver).hexdigest()==parent["original_solver_sha256"]
        subprocess.run([QIMG,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([QIMG,"rebase","-q","-f","qcow2","-F","qcow2","-b",base,image],check=True)
        subprocess.run([QIMG,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
        chain=json.loads(subprocess.check_output([QIMG,"info","--backing-chain","--output=json",image]))
    seal=expected(parent,dest,chain,original.decode())
    verify(work,group,seal)
    with (dest/"seal.json").open("x") as out:
        json.dump(seal,out,indent=2)
    print(group,seal["top_sha256"][:14],seal["wire_change"]["after"][:14],flush=True)
