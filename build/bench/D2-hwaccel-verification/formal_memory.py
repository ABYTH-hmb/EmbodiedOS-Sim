"""Sample the memory of identified experiment processes without issuing simulation commands."""
from datetime import datetime
from pathlib import Path
import json
import time

WORK=Path(__file__).resolve().parent
NATIVE=Path("/tmp/eos-linux014-qualified")
OWNER=333579
root=Path("/proc")
marker=root/str(OWNER)/"stat"
clock_id=marker.read_text().rsplit(")",1)[1].split()[19]
output=WORK/"formal-runtime-memory.jsonl"


def role(proc):
    name=(proc/"comm").read_text().strip()
    if name=="plugin-mujoco":
        cmd=(proc/"cmdline").read_bytes().split(b"\0")
        for part in cmd:
            if not part.endswith(b"/bin/plugin-mujoco"):
                continue
            path=Path(part.decode())
            if NATIVE in path.parents:
                return "native_private_physics"
            if Path.home()/".local/share/semantic/runtime-envs" in path.parents:
                return "starry_host_physics"
    if name.startswith("qemu-system"):
        args=(proc/"cmdline").read_bytes()
        if b"/tmp/eos-" in args:
            return "experiment_guest"


def memory(proc):
    fields={l.split(":")[0]:int(l.split()[1]) for l in (proc/"status").read_text().splitlines()
            if l.startswith(("VmRSS:","VmSwap:"))}
    return dict(pid=int(proc.name),**fields)


with output.open("x",buffering=1) as stream:
    while marker.exists() and marker.read_text().rsplit(")",1)[1].split()[19]==clock_id:
        host={l.split(":")[0]:int(l.split()[1]) for l in (root/"meminfo").read_text().splitlines()
              if l.startswith(("MemAvailable:","SwapFree:"))}
        processes=[]
        for proc in root.glob("[0-9]*"):
            try:
                label=role(proc)
                if label:
                    processes.append(dict(role=label,**memory(proc)))
            except (FileNotFoundError,PermissionError,ProcessLookupError):
                continue
        phases=(WORK/"matrix-events.jsonl").read_text().splitlines()
        current=json.loads(phases[-1])["phase"] if phases else None
        stream.write(json.dumps(dict(time=datetime.now().astimezone().isoformat(),phase=current,
                                     unit="KiB",host=host,processes=processes))+"\n")
        time.sleep(30)
