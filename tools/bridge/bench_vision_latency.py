#!/usr/bin/env python3
"""Interleave control/vision latency trials in a single disposable StarryOS guest."""

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import random
import selectors
import statistics
import subprocess
import tempfile
import time

from prepared_guest import load, qemu_command
from qemu_cpu_affinity import QemuCpus, core_key, select_pair, validate_pair
from serve_control import terminate_guest
from verify import WORKSPACE


class Serial:
    def __init__(self, guest, output):
        self.guest, self.output = guest, output
        self.pending = b""

    def until(self, marker, timeout=75):
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(self.guest.stdout, selectors.EVENT_READ)
            while marker not in self.pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise TimeoutError(f"missing guest marker {marker!r}")
                chunk = os.read(self.guest.stdout.fileno(), 8192)
                if not chunk:
                    raise RuntimeError("QEMU disconnected from the serial console")
                self.output.write(chunk)
                self.output.flush()
                self.pending += chunk
        end = self.pending.index(marker) + len(marker)
        result, self.pending = self.pending[:end], self.pending[end:]
        return result

    def trial(self, args):
        command = f"/usr/bin/vision-control-probe {args} || echo VISION_CONTROL_FAILED\n"
        self.guest.stdin.write(command.encode())
        self.guest.stdin.flush()
        result = self.until(b"root@starry:", timeout=20)
        rows = [line for line in result.decode(errors="replace").splitlines()
                if line.startswith("VISION_CONTROL ")]
        if b"VISION_CONTROL_PASSED" not in result or len(rows) != 1:
            raise RuntimeError(f"guest benchmark failed: {result.decode(errors='replace')}")
        return dict((name, int(value)) for name, value in
                    (item.split("=", 1) for item in rows[0].split()[1:]))


def run(args, pair):
    cases = {
        "shared": ("shared", None),
        "split": ("split", None),
        "split-absolute": ("split absolute", None),
        "pinned": ("split", pair),
        "pinned-absolute": ("split absolute", pair),
        "pinned-guard": ("split guard", pair),
        "pinned-rt": ("split absolute", pair),
        "host-collision": ("split", (pair[0], pair[0])),
    }
    selected = args.cases or ("shared", "split", "pinned-absolute")
    cases = {name: cases[name] for name in selected}
    data = load(args.manifest)
    random_order = random.Random(args.seed)
    evidence = {"seed": args.seed, "host_cpus": pair, "host_cores": [core_key(cpu) for cpu in pair],
                "trials": [], "image_source": data["source_identity"]}
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="vision-qmp-") as tmp, (args.out / "qemu.log").open("wb") as log:
        path = Path(tmp) / "monitor.sock"
        guest = subprocess.Popen(qemu_command(data, cpus=2) + ["-qmp", f"unix:{path},server=on,wait=off"],
                                 cwd=WORKSPACE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        try:
            cpus = QemuCpus(guest.pid, path)
            serial = Serial(guest, log)
            serial.until(b"root@starry:")
            # Complete console setup before applying the first trial's affinity.
            serial.guest.stdin.write(b"echo VISION_CONSOLE_READY\n")
            serial.guest.stdin.flush()
            serial.until(b"\r\nVISION_CONSOLE_READY\r\n")
            serial.until(b"root@starry:")
            for block in range(args.blocks):
                order = list(cases)
                random_order.shuffle(order)
                for name in order:
                    command, host = cases[name]
                    masks = cpus.set_affinity(host)
                    before = cpus.counters()
                    with cpus.prioritize_control() if name == "pinned-rt" else nullcontext():
                        row = serial.trial(command)
                    after = cpus.counters()
                    delta = [{key: end[key] - start[key] for key in end}
                             for start, end in zip(before, after, strict=True)]
                    evidence["trials"].append({"block": block, "case": name, "affinity": masks,
                                               "guest": row, "host": delta})
                    print(name, "block", block, "p99", row["p99_us"], "wake", row["wake_p99_us"],
                          "misses", row["misses"], "frames", row["frames"], flush=True)
        finally:
            terminate_guest(guest)
            (args.out / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    for name in cases:
        rows = [trial["guest"] for trial in evidence["trials"] if trial["case"] == name]
        print(name, "median p99", statistics.median(row["p99_us"] for row in rows),
              "worst max", max(row["max_us"] for row in rows),
              "total misses", sum(row["misses"] for row in rows),
              "median frames", statistics.median(row["frames"] for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("build/demo/manifest.json"))
    parser.add_argument("--host-cpus", type=int, nargs=2)
    parser.add_argument("--cases", nargs="+", choices=("shared", "split", "split-absolute", "pinned",
                                                       "pinned-absolute", "pinned-guard", "pinned-rt",
                                                       "host-collision"))
    parser.add_argument("--blocks", type=int, default=8)
    parser.add_argument("--seed", type=int, default=2911)
    args = parser.parse_args()
    if args.blocks < 1:
        parser.error("--blocks must be positive")
    run(args, validate_pair(args.host_cpus) if args.host_cpus else select_pair())


if __name__ == "__main__":
    main()
