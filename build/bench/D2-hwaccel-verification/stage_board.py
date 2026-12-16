"""Prepare a Linux disk with the exact official 0.1.4 release; never copy the installed server's database or credentials."""
import hashlib,json,os,secrets,shutil,subprocess
from pathlib import Path
import yaml

base=Path("/tmp/eos-linux014-qualified");inst=base/"install";rel=(inst/"current").resolve()
out=Path("/tmp/eos-stock014-board");out.mkdir(mode=0o700,exist_ok=True)
root=out/"root";root.mkdir(exist_ok=False)
os.umask(0o022)
def into(path):return root/str(path).lstrip("/")
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True);subprocess.run(["cp","-a","--reflink=auto",str(src),str(dst)],check=True)
for name in ["bin","etc/ssl/certs","lib64","usr/lib","dev","dev/pts","proc","sys","sys/fs/cgroup","tmp","run","var/tmp","root","home","mnt"]:
    into(name).mkdir(parents=True,exist_ok=True)
into("tmp").chmod(0o1777);into("var/tmp").chmod(0o1777)
copy(Path("/bin/busybox"),into("bin/busybox"))
for app in subprocess.check_output(["/bin/busybox","--list"],text=True).split():
    if app!="busybox":(into("bin")/app).symlink_to("busybox")
copy(Path("/bin/bash"),into("bin/bash"))
into("sbin").symlink_to("bin");into("usr/bin").symlink_to("/bin")
# The distro C runtime and the official CPython used to install the vendor wheels.
libraries=Path("/usr/lib/x86_64-linux-gnu")
lib=into("usr/lib/x86_64-linux-gnu");lib.mkdir()
for f in libraries.iterdir():
    if (f.is_file() or f.is_symlink()) and (".so" in f.name):
        copy(f,lib/f.name)
into("lib").symlink_to("/usr/lib")
into("lib64/ld-linux-x86-64.so.2").symlink_to("/usr/lib/x86_64-linux-gnu/ld-2.31.so")
py=Path.home()/".local/share/uv/python/cpython-3.13.15-linux-x86_64-gnu"
copy(py,into(py))
for alias in [base/"managed-python/cpython-3.13-linux-x86_64-gnu",base/"managed-python/cpython-3.13.15-linux-x86_64-gnu",py.parent/"cpython-3.13-linux-x86_64-gnu"]:
    dst=into(alias);dst.parent.mkdir(parents=True,exist_ok=True);dst.symlink_to(str(py))
for f in ["passwd","group","nsswitch.conf","services","protocols","ssl/certs/ca-certificates.crt"]:
    if f in {"passwd","group"}:continue
    src=Path("/etc")/f
    if src.is_file():copy(src,into("etc/"+f))
into("etc/os-release").write_bytes(Path("/etc/os-release").read_bytes())
into("etc/passwd").write_text("root:x:0:0:root:/root:/bin/sh\n")
into("etc/group").write_text("root:x:0:\n")
into("etc/hosts").write_text("127.0.0.1 localhost stock-board\n")
into("etc/resolv.conf").write_text("nameserver 10.0.2.3\n")
copy(rel,into(rel));into(inst/"current").symlink_to(str(rel))
for d in ["configs/agents","configs/skills","content/scene-catalogs"]:copy(inst/d,into(inst/d))
for d in ["data","run","tmp","logs","robots","runtimes.d"]:into(inst/d).mkdir(parents=True,exist_ok=True)
settings=yaml.safe_load((inst/"configs/semantic-server.yaml").read_text())
into(inst/"configs/semantic-server.yaml").write_text(json.dumps(settings,indent=2))
reg=yaml.safe_load(next((inst/"runtimes.d").glob("*.yaml")).read_text())
remote=dict(schema_version=1,installation_id="linux-native-mujoco",profile=reg["profile"],launch_mode="remote",endpoint="http://10.0.2.2:8036",enabled=True,installed_version=reg["installed_version"])
into(inst/"runtimes.d/linux-native-mujoco.yaml").write_text(json.dumps(remote))
os.umask(0o077)
password=secrets.token_urlsafe(32)
(out/"admin-password").write_text(password+"\n");into("etc/board-password").write_text(password+"\n")
init="""#!/bin/sh
export PATH=/bin:/usr/bin:/tmp/eos-linux014-qualified/install/current/bin:/tmp/eos-linux014-qualified/managed-python/cpython-3.13-linux-x86_64-gnu/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev 2>/dev/null || true
mkdir -p /dev/pts /dev/shm
mount -t devpts devpts /dev/pts
mount -t tmpfs shm /dev/shm
ip link set lo up
ip link set eth0 up
ip addr add 10.0.2.15/24 dev eth0
ip route add default via 10.0.2.2
hostname stock-board
cd /tmp/eos-linux014-qualified/install
export HOME=/root TMPDIR=/tmp UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
export SEMANTIC_ADMIN_PASSWORD=$(cat /etc/board-password)
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
export SEMANTIC_STARRY_CONTROL=0
echo BOARD_CPUS=$(grep -c '^processor' /proc/cpuinfo)
echo BOARD_LINUX=$(uname -r)
current/bin/semantic-server -c configs/semantic-server.yaml >logs/server.log 2>&1 &
current/bin/semantic-web-gateway --root current/web --listen 0.0.0.0:19300 --api http://127.0.0.1:19334 --ws http://127.0.0.1:19335 >logs/web.log 2>&1 &
unset SEMANTIC_ADMIN_PASSWORD
exec setsid /bin/sh -i </dev/ttyS0 >/dev/ttyS0 2>&1
"""
into("init").write_text(init);into("init").chmod(0o755)
image=out/"stock.img"
with image.open("xb") as f:f.truncate(8*2**30)
mk=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/mke2fs"
subprocess.run([str(mk),"-q","-t","ext4","-d",str(root),"-m","0","-F",str(image)],check=True)
print("Stock 0.1.4 application disk",image,flush=True)
