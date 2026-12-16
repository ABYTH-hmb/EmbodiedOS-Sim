"""Rebuild the measured x86 kernel with the same single-job release build and temporary swap."""
import hashlib
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

repo=Path.cwd()
work=repo/"build/bench/D2-opt2-integration"
build=work/"inode-reader-kernel-r1"

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda:stream.read(1<<20),b""):
            h.update(data)
    return h.hexdigest()

def write(name,body):
    with (build/name).open("x") as out:
        json.dump(body,out,indent=2)

def compiler():
    if os.geteuid()!=pwd.getpwnam("oslab").pw_uid:
        raise RuntimeError("Build must run as the repository owner")
    change=json.loads((build/"source-change.json").read_text())
    if not all(digest(repo/path)==value for path,value in change["after"].items()):
        raise RuntimeError("Kernel source changed since the measured patch was archived")
    if digest(work/"accounting-reclaim-kernel-r1/starryos.elf")!=change["baseline_kernel"]:
        raise RuntimeError("Preserved control kernel differs")
    setting=json.loads((work/"accounting-reclaim-kernel-r1/settings.json").read_text())
    if setting["build_jobs"]!=1 or setting["smp"]!=1 or setting["features"]!="starry-kernel/embodied":
        raise RuntimeError("Mismatched original toolchain configuration")
    write("settings.json",setting)
    user=pwd.getpwnam("oslab")
    env=dict(os.environ,HOME=user.pw_dir,USER=user.pw_name,LOGNAME=user.pw_name,
             PATH=user.pw_dir+"/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
             FEATURES=setting["features"],CARGO_BUILD_JOBS="1",MALLOC_ARENA_MAX="2")
    with (build/"build.log").open("x") as log:
        child=subprocess.Popen(["cargo","xtask","starry","build","--preset","qemu-x86_64","--smp","1"],
                               cwd=repo/"source/tgoskits",env=env,stdout=log,stderr=subprocess.STDOUT)
        (build/"pid").write_text(str(child.pid));rc=child.wait()
    if rc:
        raise SystemExit(rc)
    product=repo/"source/tgoskits/target/x86_64-unknown-none/release/starryos"
    if product.stat().st_mtime<(build/"settings.json").stat().st_mtime:
        raise RuntimeError("Kernel product predates this build")
    header=subprocess.check_output(["readelf","-h",str(product)],text=True)
    if "Advanced Micro Devices X86-64" not in header or "ELF64" not in header:
        raise RuntimeError("Unexpected kernel artifact")
    artifact=build/"starryos.elf"
    with product.open("rb") as source,artifact.open("xb") as target:
        shutil.copyfileobj(source,target,1<<20)
    actual=digest(artifact)
    if actual==change["baseline_kernel"]:
        raise RuntimeError("Patched kernel digest equals the saved control")
    write("kernel.json",dict(sha256=actual,size=artifact.stat().st_size,smp=1,feature=setting["features"],
                             control_sha256=change["baseline_kernel"],completed=datetime.now().astimezone().isoformat()))

def with_swap():
    if os.geteuid()!=0 or (build/"settings.json").exists():
        raise RuntimeError("Expected a fresh controlled build")
    for p in Path("/proc").glob("[0-9]*/comm"):
        try:
            if p.read_text().startswith("qemu-system"):
                raise RuntimeError("Timed guest still active")
        except FileNotFoundError:
            continue
    before=Path("/proc/swaps").read_text().splitlines()[1:]
    original={line.split()[0] for line in before}
    size=3072*1024*1024
    fd,name=tempfile.mkstemp(prefix="embodied-inode-reader-",suffix=".swap",dir="/var/tmp")
    swap=Path(name)
    try:
        with os.fdopen(fd,"wb") as out:
            os.posix_fallocate(out.fileno(),0,size)
        subprocess.run(["/usr/sbin/mkswap",name],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(["/usr/sbin/swapon",name],check=True)
        write("build-host-swap.json",dict(swap=name,mib=3072,baseline_devices=sorted(original)))
        subprocess.run(["/usr/sbin/runuser","-u","oslab","--","python3",str(Path(__file__).resolve()),"--compile"],check=True)
    finally:
        devices=lambda:{l.split()[0] for l in Path("/proc/swaps").read_text().splitlines()[1:]}
        if name in devices():
            subprocess.run(["/usr/sbin/swapoff",name],check=True)
        if name in devices():
            raise RuntimeError("Temporary swap still active")
        swap.unlink()
        write("host-restored.json",dict(swap_removed=True,original_devices=sorted(original),current_devices=sorted(devices())))

if sys.argv[1:]==["--compile"]:
    compiler()
elif not sys.argv[1:]:
    with_swap()
else:
    raise SystemExit("Unexpected build arguments")
