"""Stage a private Linux control disk and recover the original-budget solver receipts."""
import base64
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import subprocess
import tempfile
import time


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    with path.open("x") as stream:
        json.dump(data,stream,indent=2,ensure_ascii=False)


def stage(out, work):
    comparison=read(work/"board-solver-image-comparison.json")
    base=Path(comparison["linux_image"]).resolve(strict=True)
    native=Path(comparison["native_base_image"]).resolve(strict=True)
    qimg=Path.home()/".local/opt/qemu-8.2.2/bin/qemu-img"
    debugfs=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    def inspect(image, command, write=False):
        return subprocess.run([debugfs,*(["-w"] if write else []),"-R",command,image],capture_output=True,check=True).stdout
    original=inspect(base,"cat "+comparison["linux_member"])
    solver=inspect(native,"cat "+comparison["native_member"])
    digest=lambda data:hashlib.sha256(data).hexdigest()
    assert digest(original)==comparison["linux_solver_sha256"] and digest(solver)==comparison["native_solver_sha256"]
    out=out.resolve()
    image=out/"linux-solver.qcow2"
    assert not image.exists()
    target=comparison["linux_member"]
    with tempfile.TemporaryDirectory(prefix="private-stage-",dir=out) as temp:
        temp=Path(temp)
        raw=temp/"candidate.raw"
        subprocess.run(["cp","--reflink=auto","--sparse=always","--",base,raw],check=True)
        assert not raw.samefile(base)
        assert inspect(raw,"cat "+target)==original
        local=temp/"local_kinematics.py"
        local.write_bytes(solver)
        inspect(raw,"rm "+target,True)
        inspect(raw,"write "+str(local)+" "+target,True)
        inspect(raw,"set_inode_field "+target+" mode 0100600",True)
        assert inspect(raw,"cat "+target)==solver
        cache=str(Path(target).parent/"__pycache__")
        listing=inspect(raw,"ls -p "+cache).decode().splitlines()
        for line in listing:
            fields=line.split("/")
            if len(fields)>5 and fields[5].startswith("local_kinematics.") and fields[5].endswith(".pyc"):
                inspect(raw,"rm "+cache+"/"+fields[5],True)
                assert not inspect(raw,"stat "+cache+"/"+fields[5])
        marker="/etc/embodied-platform/trace-ik-stop"
        if not inspect(raw,"stat /etc/embodied-platform"):
            inspect(raw,"mkdir /etc/embodied-platform",True)
        assert not inspect(raw,"stat "+marker)
        flag=temp/"trace-ik-stop"
        flag.write_text("enabled\n")
        inspect(raw,"write "+str(flag)+" "+marker,True)
        assert inspect(raw,"cat "+marker)==flag.read_bytes()
        subprocess.run([qimg,"create","-q","-f","qcow2","-F","raw","-b",raw,image],check=True)
        subprocess.run([qimg,"rebase","-q","-f","qcow2","-F","raw","-b",base,image],check=True)
        subprocess.run([qimg,"compare","-q","-f","qcow2","-F","raw",image,raw],check=True)
    chain=json.loads(subprocess.check_output([qimg,"info","--backing-chain","--output=json",image]))
    assert len(chain)==2 and Path(chain[0]["full-backing-filename"]).samefile(base) and inspect(base,"cat "+target)==original
    save(out/"matched-solver-image.json",dict(original=str(base),original_inode=base.stat().st_ino,
         original_solver_sha256=digest(original),installed_solver_sha256=digest(solver),solver_member=target,
         kernel_trace_marker=marker,raw_equivalent=True,format="qcow2",private_top_bytes=image.stat().st_blocks*512,
         top_sha256=digest(image.read_bytes()),image=str(image)))
    return image


def reuse_qualified(out, work, plan):
    import shutil
    qualified = work.parent / plan["qualification"]
    assert read(qualified/"qualification.json")["passed"]
    receipt = read(qualified/"matched-solver-image.json")
    source = Path(receipt["image"]).resolve(strict=True)
    base = Path(receipt["original"]).resolve(strict=True)
    assert receipt["raw_equivalent"] and base.stat().st_ino==plan["source_inode"]
    assert receipt["installed_solver_sha256"]==plan["solver_sha256"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==plan["qualified_top_sha256"]==receipt["top_sha256"]
    target = (out/"linux-solver.qcow2").resolve()
    assert not target.exists()
    shutil.copyfile(source,target)
    qimg = Path.home()/".local/opt/qemu-8.2.2/bin/qemu-img"
    info = json.loads(subprocess.check_output([qimg,"info","--output=json",target]))
    assert Path(info["backing-filename"]).is_absolute() and Path(info["full-backing-filename"]).samefile(base)
    assert hashlib.sha256(target.read_bytes()).hexdigest()==receipt["top_sha256"]
    subprocess.run([qimg,"compare","-q","-f","qcow2","-F","qcow2",source,target],check=True)
    save(out/"matched-solver-image.json",dict(receipt,image=str(target),copied_from_qualification=qualified.name))
    return target


def collect(out, serial, tty):
    # Split the end marker so the shell's input echo cannot be mistaken for completed output.
    prefix="D2IK"+secrets.token_hex(5)
    python="/tmp/eos-linux014-qualified/install/current/robot-bundles/r1pro-mujoco-0.5.0-dev/python/venv/bin/python"
    solver=read(out/"matched-solver-image.json")
    script=("import base64,gzip,hashlib,json,pathlib; p=pathlib.Path('/tmp/embodied-ik-stop-cause.jsonl'); "
            "raw=p.read_bytes() if p.is_file() else b''; "
            "print("+repr(prefix)+"+'DATA'+json.dumps(dict(source=hashlib.sha256(pathlib.Path("+
            repr(solver["solver_member"])+").read_bytes()).hexdigest(),data=base64.b64encode(gzip.compress(raw)).decode())),flush=True)")
    # The serial port shares stdout with ordinary guest services; decode only this exact record.
    command=(shlex.quote(python)+" -I -c "+shlex.quote(script)+"; printf '%s%s\n' "+prefix+" DONE")
    offset=serial.stat().st_size
    tty(command)
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        with serial.open("rb") as stream:
            stream.seek(offset)
            lines=stream.read().decode(errors="replace").splitlines()
        if prefix+"DONE" in lines:
            break
        time.sleep(.5)
    records=[l[len(prefix+"DATA"):] for l in lines if l.startswith(prefix+"DATA")]
    if len(records)!=1 or prefix+"DONE" not in lines:
        raise ValueError("Incomplete guest solver console receipt")
    envelope=json.loads(records[0])
    assert envelope["source"]==solver["installed_solver_sha256"]
    raw=gzip.decompress(base64.b64decode(envelope["data"],validate=True))
    rows=[json.loads(l) for l in raw.splitlines()]
    assert all(r.get("version")==1 and r.get("pid",0)>0 and r["begin_ns"]>0 for r in rows)
    with (out/"ik-stop-cause.jsonl").open("xb") as stream:
        stream.write(raw)
    save(out/"guest-solver-measurement.json",dict(loaded_source_sha256=envelope["source"],calls=len(rows),
         observed_budgets_s=sorted({r["budget_s"] for r in rows}),all_original_budget=bool(rows and all(r["budget_s"]==3 for r in rows)),
         stop_causes=dict(Counter(r["stop_cause"] for r in rows))))
