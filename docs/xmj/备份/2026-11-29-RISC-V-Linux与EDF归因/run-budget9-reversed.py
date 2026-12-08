import json
import os
import random
import re
import statistics
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path.cwd()/"tools/bridge"))
from bench_vision_latency import Serial
from prepared_guest import load, qemu_command
from qemu_cpu_affinity import QemuCpus, qmp, validate_pair
from serve_control import terminate_guest
from verify import WORKSPACE

out = Path(__file__).resolve().parent
stage = sys.argv[1]
assert stage in ("fair2","edf9-reversed")
count = 2 if stage=="fair2" else 1
layout = "split" if count==2 else "single"
pair = validate_pair((10,14))
starry = load(Path("build/demo/manifest.json"))
assert starry == json.loads((out/"starry-image.json").read_text())
starry["artifacts"]["system_rootfs"]["path"] = str(out/"starry-rootfs.img")
guest_cmd = qemu_command(starry)
guest_cmd[guest_cmd.index("-smp")+1] = str(count)
linux_cmd = guest_cmd.copy()
linux_cmd[linux_cmd.index("-kernel")+1] = str(out/"debian-linux")
linux_cmd[linux_cmd.index("-initrd")+1] = str(out/"linux-initrd9.cpio")
linux_cmd += ["-append","console=ttyS0 rdinit=/init quiet"]

cases = (("linux-riscv-fair2","linux","fair"),("starry-fair2","starry","fair"),
         ("linux-host-fair2",None,"fair")) if count==2 else (
         ("linux-riscv-fair1","linux","fair"),("linux-riscv-deadline1","linux","deadline"),
         ("starry-fair1","starry","fair"),("starry-native-deadline1","starry","deadline"),
         ("starry-embodied-deadline1","starry","managed"))

def qmp_call(path,operation):
    with qmp(path) as command:
        return command(operation)

def boot(osname,cmd,root,stack):
    path=root/f"{osname}.sock"
    log=stack.enter_context((out/f"{stage}-{osname}.log").open("wb"))
    process=subprocess.Popen(cmd+["-qmp",f"unix:{path},server=on,wait=off"],
                             cwd=WORKSPACE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT,start_new_session=True)
    stack.callback(terminate_guest,process)
    marker=f"root@{osname}:".encode()
    serial=Serial(process,log)
    serial.until(marker)
    process.stdin.write(b"echo HMB_MATCHED_READY\n")
    process.stdin.flush()
    serial.until(b"\r\nHMB_MATCHED_READY\r\n")
    serial.until(marker)
    if count==2:
        masks=QemuCpus(process.pid,path).set_affinity(pair)
    else:
        rows=qmp_call(path,"query-cpus-fast")
        assert len(rows)==1 and rows[0]["cpu-index"]==0
        tid=rows[0]["thread-id"]
        assert Path(f"/proc/{process.pid}/task/{tid}").is_dir()
        os.sched_setaffinity(tid,{pair[0]})
        assert os.sched_getaffinity(tid)=={pair[0]}
        masks=[[pair[0]]]
    qmp_call(path,"stop")
    return process,serial,path,marker,masks

def parse(raw):
    samples=[tuple(map(int,row)) for row in re.findall(rb"^HMB_DUAL_SAMPLE (\d+) (\d+) (\d+)\r?$",raw,re.M)]
    match=re.search(rb"^HMB_DUAL_PASSED samples=(\d+) misses=(\d+)\r?$",raw,re.M)
    if not match or b"\nHMB_MATCHED_FAILED" in raw:
        return None,raw.decode(errors="replace")
    misses=sum(r>10_000_000 for _,r,_ in samples)
    assert [job for job,_,_ in samples]==list(range(1,31))
    assert (len(samples),misses)==tuple(map(int,match.groups()))
    return samples,misses

trials=[]
rng=random.Random(291120)
try:
    with ExitStack() as stack:
        root=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="hmb-matched-")))
        guests={"linux":boot("linux",linux_cmd,root,stack),"starry":boot("starry",guest_cmd,root,stack)}
        hostlog=stack.enter_context((out/f"{stage}-host.log").open("wb")) if count==2 else None
        active=None
        for block in range(1,5):
            order=list(cases)
            rng.shuffle(order)
            if block==1:
                first_starry=next(i for i,case in enumerate(order) if case[1]=="starry")
                managed=next(i for i,case in enumerate(order) if case[0]=="starry-embodied-deadline1")
                order[first_starry],order[managed]=order[managed],order[first_starry]
            for name,target,policy in order:
                if target!=active:
                    if active:
                        qmp_call(guests[active][2],"stop")
                    if target:
                        qmp_call(guests[target][2],"cont")
                    active=target
                if target:
                    p,serial,_,marker,masks=guests[target]
                    p.stdin.write(f"/usr/bin/hmb-budget9 {layout} {policy} || echo HMB_MATCHED_FAILED\n".encode())
                    p.stdin.flush()
                    raw=serial.until(marker,timeout=60)
                else:
                    masks=[[pair[0]],[pair[1]]]
                    run=subprocess.run([str(out/"hmb-matched-host"),"host","fair"],
                                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)
                    raw=run.stdout
                    hostlog.write(f"round {block}\n".encode()+raw)
                    hostlog.flush()
                samples,result=parse(raw)
                if samples is None:
                    trials.append(dict(case=name,round=block,error=result))
                    print(name,block,"FAILED",result.strip()[-600:],flush=True)
                else:
                    trials.append(dict(case=name,round=block,host_masks=masks,samples_ns=samples,misses=result))
                    print(name,block,result,"/30",flush=True)
finally:
    (out/f"{stage}-evidence.json").write_text(json.dumps(dict(stage=stage,period_ms=20,deadline_ms=10,deadline_runtime_ms=9,
        thread_cpu_ms=8,background_threads=8,host_cpu_pair=pair, linux_args=linux_cmd,
        starry_args=guest_cmd,trials=trials),indent=2)+"\n")

def p(values,n):
    return sorted(values)[(len(values)*n+99)//100-1]/1e6

summary={}
for name,_,_ in cases:
    rows=[r for r in trials if r["case"]==name]
    good=[r for r in rows if "samples_ns" in r]
    if len(good)!=4:
        summary[name]=dict(rounds_ok=len(good),rounds_attempted=len(rows))
        continue
    samples=[(r,j) for row in good for _,r,j in row["samples_ns"]]
    assert len(samples)==120
    response=[r for r,_ in samples]
    wake=[j for _,j in samples]
    work=[r-j for r,j in samples]
    summary[name]=dict(samples=120,misses=sum(r["misses"] for r in good),
        mean_ms=statistics.fmean(response)/1e6,p50_ms=p(response,50),p95_ms=p(response,95),
        p99_ms=p(response,99),max_ms=max(response)/1e6,wake_p95_ms=p(wake,95),
        work_wall_p95_ms=p(work,95))
text=json.dumps(summary,indent=2)+"\n"
(out/f"{stage}-summary.json").write_text(text)
print(text,end="",flush=True)
