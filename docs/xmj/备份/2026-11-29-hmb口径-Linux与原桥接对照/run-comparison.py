import json
import random
import re
import statistics
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tools/bridge"))
from bench_vision_latency import Serial
from prepared_guest import load, qemu_command
from qemu_cpu_affinity import QemuCpus, qmp, validate_pair
from serve_control import terminate_guest
from verify import WORKSPACE

out = Path(__file__).resolve().parent
meta = json.loads((out / "workload.json").read_text())
original = json.loads((out / "original-image.json").read_text())
original["artifacts"]["system_rootfs"]["path"] = str(out / "rootfs.img")
dual = load(Path("build/demo/manifest.json"))
dual["artifacts"]["system_rootfs"]["path"] = str(Path(meta["prior_dual_run"], "rootfs.img").resolve())
pair = validate_pair((10, 14))
labels = ("linux-native", "original-bridge", "ordinary-dual", "hmb-timer-dual", "optimized-dual")
cases = {
    "linux-native": (None, "absolute", None),
    "original-bridge": ("original", "absolute", None),
    "ordinary-dual": ("dual", "relative", None),
    "hmb-timer-dual": ("dual", "absolute", None),
    "optimized-dual": ("dual", "absolute", pair),
}
sample_re = re.compile(rb"^HMB_DUAL_SAMPLE (\d+) (\d+) (\d+)\r?$", re.M)
pass_re = re.compile(rb"^HMB_DUAL_PASSED samples=(\d+) misses=(\d+)\r?$", re.M)

def switch(path, operation):
    with qmp(path) as command:
        command(operation)

def boot(data, count, log_name, root, stack):
    path = root / f"{log_name}.sock"
    command = qemu_command(data)
    command[command.index("-smp") + 1] = str(count)
    command += ["-qmp", f"unix:{path},server=on,wait=off"]
    log = stack.enter_context((out / f"{log_name}.log").open("wb"))
    process = subprocess.Popen(command, cwd=WORKSPACE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=True)
    stack.callback(terminate_guest, process)
    serial = Serial(process, log)
    serial.until(b"root@starry:")
    process.stdin.write(b"echo HMB_COMPARISON_READY\n")
    process.stdin.flush()
    serial.until(b"\r\nHMB_COMPARISON_READY\r\n")
    serial.until(b"root@starry:")
    switch(path, "stop")
    return process, serial, path

def record_result(result):
    parsed = [tuple(map(int, entry)) for entry in sample_re.findall(result)]
    done = pass_re.search(result)
    if not done or b"\nHMB_DUAL_FAILED" in result:
        raise RuntimeError(result.decode(errors="replace"))
    misses = sum(response > 10_000_000 for _, response, _ in parsed)
    assert [job for job, _, _ in parsed] == list(range(1,31))
    assert (len(parsed), misses) == tuple(map(int, done.groups()))
    return parsed, misses

trials=[]
seed=291919
sequence=random.Random(seed)
try:
    with ExitStack() as stack:
        root=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="hmb-compare-")))
        guests={
            "original":boot(original,1,"original-qemu",root,stack),
            "dual":boot(dual,2,"dual-qemu",root,stack),
        }
        qemu_cpus=QemuCpus(guests["dual"][0].pid,guests["dual"][2])
        linux_log=stack.enter_context((out/"linux-native.log").open("wb"))
        active=None
        for round_idx in range(1,5):
            order=list(labels)
            sequence.shuffle(order)
            for label in order:
                target,timer,affinity=cases[label]
                if active != target:
                    if active is not None:
                        switch(guests[active][2],"stop")
                    if target is not None:
                        switch(guests[target][2],"cont")
                    active=target
                masks=qemu_cpus.set_affinity(affinity) if target=="dual" else None
                if target is None:
                    run=subprocess.run([str(out/"hmb-baselines-linux"),"absolute","linux"],
                                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)
                    result=run.stdout
                    linux_log.write(f"round {round_idx}\n".encode()+result)
                    linux_log.flush()
                    run.check_returncode()
                else:
                    process,serial,_=guests[target]
                    command=("/usr/bin/hmb-baselines absolute single" if target=="original" else
                             f"/usr/bin/hmb-dual {timer}")
                    process.stdin.write((command+" || echo HMB_DUAL_FAILED\n").encode())
                    process.stdin.flush()
                    result=serial.until(b"root@starry:",timeout=30)
                rows,misses=record_result(result)
                trials.append(dict(case=label,round=round_idx,timer=timer,host_affinity=masks,
                                   misses=misses,samples_ns=rows))
                print(label,round_idx,"misses",misses,"/30",flush=True)
finally:
    (out/"evidence.json").write_text(json.dumps(dict(workload=meta,seed=seed,trials=trials),indent=2)+"\n")

def pct(values, p):
    return values[(len(values)*p+99)//100-1]/1e6

result={}
for label in labels:
    group=[t for t in trials if t["case"]==label]
    response=sorted(response for t in group for _,response,_ in t["samples_ns"])
    assert len(group)==4 and len(response)==120
    result[label]={"samples":120,"misses":sum(t["misses"] for t in group),
                   "avg_ms":statistics.fmean(response)/1e6,"p50_ms":pct(response,50),
                   "p95_ms":pct(response,95),"p99_ms":pct(response,99),"max_ms":response[-1]/1e6}
text=json.dumps(result,indent=2)+"\n"
(out/"summary.json").write_text(text)
print(text,end="")
