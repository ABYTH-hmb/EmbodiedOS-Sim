import argparse
import datetime as dt
import json
import os
from pathlib import Path
import signal

p = argparse.ArgumentParser(description="Keep one owned QEMU terminal open beyond the completed benchmark runner's review timer")
p.add_argument("action", choices=("hold","resume"))
p.add_argument("guest", type=Path)
p.add_argument("run_dir", type=Path)
args = p.parse_args()
guest = args.guest.resolve()
out = args.run_dir.resolve()
receipt = out/"outer-pty-hold.json"
boot = json.loads((out/"boot-evidence.json").read_text())
qemu = boot["guest_pid"]
raw = json.loads((out/"result.json").read_text())["s3_live_ai"]
assert raw.get("workflow_id") and raw["status"] == "running"
assert "PHASE=REVIEW_READY" in (out/"runner.log").read_text()

def runner(proc_id):
    cmd = (Path("/proc")/str(proc_id)/"cmdline").read_bytes().split(b"\0")
    return any(x.endswith(b"/run_starry_live.py") for x in cmd) and os.fsencode(guest) in cmd

if args.action == "hold":
    assert qemu == int((guest/"run/pid").read_text())
    cmd = (Path("/proc")/str(qemu)/"cmdline").read_bytes()
    assert os.fsencode(guest/"run/qmp.sock") in cmd
    leader = os.getsid(qemu)
    assert leader != qemu and runner(leader)
    record = {"time":dt.datetime.now().astimezone().isoformat(), "launcher_pid":leader,
              "qemu_pid":qemu, "process_group":os.getpgid(qemu), "workflow":raw["workflow_id"]}
    with receipt.open("x") as f:
        f.write(json.dumps(record,indent=2)+"\n")
    os.kill(leader,signal.SIGSTOP)
    print("Paused the finished outer launcher only; QEMU remained running.",record)
else:
    record = json.loads(receipt.read_text())
    leader = record["launcher_pid"]
    assert record["qemu_pid"] == qemu and not (Path("/proc")/str(qemu)).exists()
    assert runner(leader)
    os.kill(leader,signal.SIGCONT)
    print("Resumed the launcher after owned QEMU exited.",leader)
