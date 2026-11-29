"""Opt-in affinity for the vCPU threads of a locally spawned QEMU guest."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import time


def core_key(cpu):
    path = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
    return ((path / "physical_package_id").read_text().strip(),
            (path / "core_id").read_text().strip())


def validate_pair(pair):
    allowed = os.sched_getaffinity(0)
    if len(pair) != 2 or not set(pair) <= allowed or core_key(pair[0]) == core_key(pair[1]):
        raise ValueError("select two allowed host CPUs from different cores as seen by Linux")
    return tuple(pair)


def select_pair():
    by_core = {}
    for cpu in reversed(sorted(os.sched_getaffinity(0))):
        by_core[core_key(cpu)] = cpu
    return validate_pair(list(by_core.values())[:2])


@contextmanager
def qmp(path):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        deadline = time.monotonic() + 10
        connection.settimeout(5)
        while True:
            try:
                connection.connect(str(path))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        with connection.makefile("rwb") as stream:
            if "QMP" not in json.loads(stream.readline()):
                raise RuntimeError("invalid QEMU monitor greeting")

            def command(name):
                stream.write(json.dumps({"execute": name}).encode() + b"\n")
                stream.flush()
                while line := stream.readline():
                    response = json.loads(line)
                    if "return" in response:
                        return response["return"]
                    if "error" in response:
                        raise RuntimeError(f"QMP {name}: {response['error']}")
                raise RuntimeError(f"QEMU disconnected during {name}")

            command("qmp_capabilities")
            yield command


class QemuCpus:
    def __init__(self, pid, path):
        with qmp(path) as command:
            rows = sorted(command("query-cpus-fast"), key=lambda row: row["cpu-index"])
        if [row["cpu-index"] for row in rows] != [0, 1]:
            raise RuntimeError("latency experiment requires exactly two QEMU vCPUs")
        self.tids = [row["thread-id"] for row in rows]
        if len(set(self.tids)) != 2:
            raise RuntimeError("QEMU vCPUs must have distinct host threads")
        self.tasks = [Path(f"/proc/{pid}/task/{tid}") for tid in self.tids]
        if not all(task.is_dir() for task in self.tasks):
            raise RuntimeError("QEMU reported a vCPU thread outside its own process")
        self.original = [os.sched_getaffinity(tid) for tid in self.tids]

    def set_affinity(self, cpus=None):
        masks = self.original if cpus is None else [{cpu} for cpu in cpus]
        for tid, mask in zip(self.tids, masks, strict=True):
            os.sched_setaffinity(tid, mask)
        actual = [os.sched_getaffinity(tid) for tid in self.tids]
        if actual != masks:
            raise RuntimeError(f"vCPU affinity readback mismatch: {actual}")
        return [sorted(mask) for mask in actual]

    @contextmanager
    def prioritize_control(self):
        tid = self.tids[0]
        if os.sched_getscheduler(tid) != os.SCHED_OTHER:
            raise RuntimeError("expected the QEMU control thread to start with the normal policy")
        subprocess.run(["sudo", "-n", "chrt", "-r", "-p", "5", str(tid)], check=True)
        try:
            if os.sched_getscheduler(tid) != os.SCHED_RR:
                raise RuntimeError("control thread scheduling readback mismatch")
            yield
        finally:
            if self.tasks[0].exists():
                subprocess.run(["sudo", "-n", "chrt", "-o", "-p", "0", str(tid)], check=True)

    def counters(self):
        rows = []
        for task in self.tasks:
            runtime, delay, slices = map(int, (task / "schedstat").read_text().split())
            status = dict(line.split(":", 1) for line in (task / "status").read_text().splitlines())
            rows.append({"runtime_ns": runtime, "runqueue_ns": delay, "slices": slices,
                         "nonvoluntary_switches": int(status["nonvoluntary_ctxt_switches"])})
        return rows
