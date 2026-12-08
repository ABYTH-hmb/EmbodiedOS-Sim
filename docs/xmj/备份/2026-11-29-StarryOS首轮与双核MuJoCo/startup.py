import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()/"tools/bridge"))
from prepared_guest import load, qemu_command
from verify import WORKSPACE
from bench_vision_latency import Serial
from qemu_cpu_affinity import qmp, validate_pair
from serve_control import terminate_guest

out = Path(__file__).resolve().parent
data = load(Path("build/demo/manifest.json"))
data["artifacts"]["system_rootfs"]["path"] = str(out/"rootfs.img")
cmd = qemu_command(data)
cmd[cmd.index("-smp")+1] = "1"
cpu = validate_pair((10,14))[0]
results = []
for trial, (paused, timer) in enumerate(((False,"absolute"),(True,"absolute"),(True,"relative"),(False,"relative"),(True,"absolute"),(False,"absolute")),1):
    with tempfile.TemporaryDirectory(prefix="hmb-start-") as temp, (out/f"startup-{trial}.log").open("wb") as log:
        monitor = Path(temp)/"qmp.sock"
        guest = subprocess.Popen(cmd+["-qmp",f"unix:{monitor},server=on,wait=off"],cwd=WORKSPACE,
                                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            serial = Serial(guest,log)
            prompt = b"root@starry:"
            serial.until(prompt)
            guest.stdin.write(b"echo STARTUP_READY\n")
            guest.stdin.flush()
            serial.until(b"\r\nSTARTUP_READY\r\n")
            serial.until(prompt)
            with qmp(monitor) as op:
                rows=op("query-cpus-fast")
                os.sched_setaffinity(rows[0]["thread-id"],{cpu})
                assert os.sched_getaffinity(rows[0]["thread-id"])=={cpu}
                if paused:
                    op("stop")
                time.sleep(2)
                if paused:
                    op("cont")
            for sequence in (1,2):
                arg=" relative" if timer=="relative" else ""
                guest.stdin.write(f"/usr/bin/startup-probe single deadline{arg}\n".encode())
                guest.stdin.flush()
                raw=serial.until(prompt,timeout=35)
                times=list(map(int,re.search(rb"^STARTUP ((?:\d+ ?){7})\r?$",raw,re.M).group(1).split()))
                entry,pinned,configured,released,epoch,first_sleep,first_wake=times
                samples=[tuple(map(int,x)) for x in re.findall(rb"^HMB_DUAL_SAMPLE (\d+) (\d+) (\d+)\r?$",raw,re.M)]
                assert len(samples)==30
                row=dict(boot=trial,repeat=sequence,qmp_pause=paused,timer=timer,times_ns=times,
                         entry_from_release_ms=(entry-epoch)/1e6, configured_from_release_ms=(configured-epoch)/1e6,
                         first_sleep_from_release_ms=(first_sleep-epoch)/1e6,first_wake_from_release_ms=(first_wake-epoch)/1e6,
                         first_sleep_to_wake_ms=(first_wake-first_sleep)/1e6,samples=samples)
                results.append(row)
                print({k:v for k,v in row.items() if k not in ("times_ns","samples")},flush=True)
                (out/"startup-summary.json").write_text(json.dumps(results,indent=2)+"\n")
        finally:
            terminate_guest(guest)
