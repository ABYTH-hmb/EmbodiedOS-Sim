"""Check the local Linux kernel and D2 disk can boot at the same KVM CPU/memory setting."""
from pathlib import Path
import datetime,os,json,subprocess,time
import select
out=Path("build/bench/D2-Board-linux-boot-probe");out.mkdir(exist_ok=False)
firmware=Path("/mnt/c/Program Files/WSL/tools/kernel")
disk=Path("/tmp/eos-waypoint-3/seed.img")
cmd=[str(Path.home()/".local/opt/qemu-8.2.2/bin/qemu-system-x86_64"),
"-machine","q35","-accel","kvm","-cpu","host","-smp","1","-m","4G","-display","none","-monitor","none","-no-reboot","-nic","none",
"-kernel",str(firmware),"-append","root=/dev/nvme0n1 rootfstype=ext4 ro rootwait console=ttyS0 init=/bin/sh",
"-drive","file="+str(disk)+",format=raw,if=none,id=disk0,snapshot=on","-device","nvme,drive=disk0,serial=embodied,max_ioqpairs=64,msix_qsize=65","-serial","stdio"]
proof=b"D2_MATCHED_LINUX_READY"
with (out/"serial.log").open("xb") as f, subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
    deadline=time.monotonic()+65;buf=b"";sent=False;verified=False
    try:
        while time.monotonic()<deadline:
            if select.select([proc.stdout],[],[],.4)[0]:
                block=os.read(proc.stdout.fileno(),32768)
                if not block:break
                f.write(block);f.flush();buf=(buf+block)[-100000:]
            if not sent and (b"Run /bin/sh as init process" in buf or b"/bin/sh: can't access tty" in buf or b"/ #" in buf):
                proc.stdin.write(b"mount -t proc proc /proc; uname -r; test -r /opt/embodied-platform/init.sh && echo D2_MATCHED_LINUX_READY; grep -c ^processor /proc/cpuinfo\n");proc.stdin.flush();sent=True
            if any(l.strip()==proof for l in buf.splitlines()):
                verified=True;break
            if proc.poll() is not None:break
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=15)
(out/"result.json").write_text(json.dumps(dict(kernel=str(firmware),disk=str(disk),vcpu=1,memory_mib=4096,accelerator="kvm",read_only_root=True,linux_guest_and_platform_files=verified),indent=2))
print("Matched Linux boot:",verified,flush=True)
