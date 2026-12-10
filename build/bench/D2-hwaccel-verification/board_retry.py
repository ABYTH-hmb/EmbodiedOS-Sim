"""Hold only our idle dispatcher between trials so the two OS performance subjects never overlap."""
import json,os,signal,subprocess,sys,time
from pathlib import Path
from urllib.request import urlopen
w=Path("build/bench/D2-hwaccel-verification")
def matches(args):
    hits=[]
    for p in Path("/proc").glob("[0-9]*"):
        try:
            words=(p/"cmdline").read_bytes().split(b"\0")
            if words[2:2+len(args)]==[os.fsencode(v) for v in args]:hits.append(int(p.name))
        except OSError:pass
    return hits
matrix,=matches([w/"matrix.py","linux"]);board,=matches([w/"board_stock.py","1"])
stat=Path(f"/proc/{matrix}/stat").read_text().split()[21];assert Path(f"/proc/{board}/status").read_text().split("PPid:")[1].split()[0]==str(matrix)
os.kill(matrix,signal.SIGSTOP)
try:
    deadline=time.monotonic()+500;f=Path("build/bench/D2-Board-Linux-stock014-r1/result.json")
    while not f.is_file() and time.monotonic()<deadline:time.sleep(2)
    result=json.loads(f.read_text());assert result["outcome"]=="error" and result.get("scene_released")
    assert not json.load(urlopen("http://127.0.0.1:8036/api/v1/runtime",timeout=5)).get("active_instance_id")
    g=Path("/tmp/eos-stock014-board");img=g/"stock.img";tool=Path.home()/".local/opt/e2fsprogs-1.47.2/sbin/debugfs"
    for d in Path("/proc").glob("[0-9]*"):
        try:
            if (d/"comm").read_text().startswith("qemu-system"):raise RuntimeError("QEMU is still active")
        except FileNotFoundError:pass
    assert subprocess.check_output([str(tool),"-R","cat /etc/os-release",str(img)],stderr=subprocess.DEVNULL)==b""
    subprocess.run([str(tool),"-w","-R",f"write {g}/root/etc/os-release /etc/os-release",str(img)],check=True,capture_output=True)
    assert subprocess.check_output([str(tool),"-R","cat /etc/os-release",str(img)],stderr=subprocess.DEVNULL)==Path("/etc/os-release").read_bytes()
    print("Running second stock Linux matched-guest trial",flush=True)
    subprocess.run([sys.executable,"-Bu",str(w/"board_stock.py"),"2"],check=True)
finally:
    if Path(f"/proc/{matrix}/stat").exists() and Path(f"/proc/{matrix}/stat").read_text().split()[21]==stat:os.kill(matrix,signal.SIGCONT)
