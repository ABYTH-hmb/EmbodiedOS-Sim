"""Run a kernel measurement build only after its complete x86_64 build receipt exists."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

work=Path(__file__).resolve().parent
directory=work/sys.argv[1]
run_number=int(sys.argv[2])
pid=int((directory/'pid').read_text())
proc=Path('/proc')/str(pid)/'stat'
while proc.exists():
    fields=proc.read_text().split(') ',1)[1].split()
    if fields[0]=='Z':break
    time.sleep(5)
log=(directory/'build.log').read_text()
if not any('starry build package=starryos' in l and 'done (' in l for l in log.splitlines()):
    raise RuntimeError('Kernel compilation did not finish; inspect preserved build.log')
if not any(l.startswith('cargo build ') and 'starry-kernel/embodied' in l for l in log.splitlines()):
    raise RuntimeError('Feature selection mismatch')
product=Path('source/tgoskits/target/x86_64-unknown-none/release/starryos')
if product.stat().st_mtime < (directory/'settings.json').stat().st_mtime:
    raise RuntimeError('Artifact predates the build')
kernel=directory/'starryos.elf'
with product.open('rb') as src,kernel.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)
hdr=subprocess.check_output(['readelf','-h',str(kernel)],text=True)
assert 'Advanced Micro Devices X86-64' in hdr and 'ELF64' in hdr
(directory/'kernel.json').write_text(json.dumps(dict(sha256=hashlib.sha256(kernel.read_bytes()).hexdigest(),
                                    size=kernel.stat().st_size,cpu=1,guest_mib=4096,feature='starry-kernel/embodied'),indent=2))
subprocess.run([sys.executable,'-Bu',str(work/'stage_threads.py'),str(run_number),str(kernel)],check=True)
guest=Path(f'/tmp/eos-opt12-threads-r{run_number}')
subprocess.run([sys.executable,'-Bu',str(work/'verify_threads_workflow.py'),str(guest)],check=True)
