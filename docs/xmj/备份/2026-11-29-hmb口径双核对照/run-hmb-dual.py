import json
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tools/bridge"))
from bench_vision_latency import Serial
from prepared_guest import load, qemu_command
from qemu_cpu_affinity import QemuCpus, validate_pair
from serve_control import terminate_guest
from verify import WORKSPACE

out = Path(__file__).resolve().parent
meta = json.loads((out / "workload.json").read_text())
base = load(Path("build/demo/manifest.json"))
assert base == json.loads((out / "base-image.json").read_text())
base["artifacts"]["system_rootfs"]["path"] = str(out / "rootfs.img")
pair = validate_pair((10, 14))
cases = {
    "ordinary-dual": ("relative", None),
    "hmb-timer-dual": ("absolute", None),
    "optimized-dual": ("absolute", pair),
}
labels = list(cases)
trials = []
sample_re = re.compile(rb"^HMB_DUAL_SAMPLE (\d+) (\d+) (\d+)\r?$", re.M)
pass_re = re.compile(rb"^HMB_DUAL_PASSED samples=(\d+) misses=(\d+)\r?$", re.M)

with tempfile.TemporaryDirectory(prefix="hmb-dual-") as tmp, (out / "qemu.log").open("wb") as log:
    path = Path(tmp) / "monitor.sock"
    guest = subprocess.Popen(qemu_command(base) + ["-qmp", f"unix:{path},server=on,wait=off"],
                             cwd=WORKSPACE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, start_new_session=True)
    try:
        serial = Serial(guest, log)
        cpus = QemuCpus(guest.pid, path)
        serial.until(b"root@starry:")
        guest.stdin.write(b"echo HMB_DUAL_READY\n")
        guest.stdin.flush()
        serial.until(b"\r\nHMB_DUAL_READY\r\n")
        serial.until(b"root@starry:")
        for round_idx, order in enumerate((labels, labels[::-1], labels[1:] + labels[:1],
                                           labels[:1] + labels[1:][::-1])):
            for label in order:
                timer, affinity = cases[label]
                masks = cpus.set_affinity(affinity)
                guest.stdin.write(f"/usr/bin/hmb-dual {timer} || echo HMB_DUAL_FAILED\n".encode())
                guest.stdin.flush()
                result = serial.until(b"root@starry:", timeout=30)
                rows = [tuple(map(int, row)) for row in sample_re.findall(result)]
                passed = pass_re.search(result)
                if not passed or b"\nHMB_DUAL_FAILED" in result:
                    raise RuntimeError(result.decode(errors="replace"))
                misses = sum(response > 10_000_000 for _, response, _ in rows)
                assert [row[0] for row in rows] == list(range(1, 31))
                assert (len(rows), misses) == tuple(map(int, passed.groups()))
                trials.append(dict(case=label, round=round_idx + 1, timer=timer,
                                   host_affinity=masks, misses=misses, samples_ns=rows))
                print(label, round_idx+1, "misses", misses, "/30", flush=True)
    finally:
        terminate_guest(guest)
        (out / "evidence.json").write_text(json.dumps(dict(workload=meta, trials=trials), indent=2)+"\n")

def percentile(values, percent):
    return values[(len(values) * percent + 99)//100 - 1] / 1e6

summary = {}
for label in labels:
    group = [r for r in trials if r["case"]==label]
    responses = sorted(r for trial in group for _,r,_ in trial["samples_ns"])
    wake = sorted(w for trial in group for _,_,w in trial["samples_ns"])
    assert len(group)==4 and len(responses)==120
    summary[label] = dict(samples=120, misses=sum(t["misses"] for t in group),
                          avg_ms=statistics.fmean(responses)/1e6, p50_ms=percentile(responses,50),
                          p95_ms=percentile(responses,95), p99_ms=percentile(responses,99),
                          max_ms=responses[-1]/1e6, release_to_start_p99_ms=percentile(wake,99))
(out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2),flush=True)
