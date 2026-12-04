#!/usr/bin/env python3
"""Fingerprint external app inputs, run xtask, and reject a stale guest image."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys


RUNNER_INPUTS = ("CMakeLists.txt", "workloads/shared.h", "workloads/shared.c",
                 "workloads/ring.h", "workloads/ring.c", "workloads/sensor_stream.c",
                 "workloads/wl-runner.c", "workloads/wl-sensor.c", "workloads/wl-perception.c",
                 "workloads/cpu_work.h", "workloads/cpu_work.c", "workloads/transport.h", "workloads/transport.c",
                 "workloads/wl-background.c", "workloads/wl-controller.c", "workloads/native_sched.h", "workloads/native_sched.c",
                 "workloads/embodied.h", "workloads/embodied.c")


def runner_identity(app):
    identity = "".join(name + ":" + hashlib.sha256((app / name).read_bytes()).hexdigest() + "\n"
                       for name in RUNNER_INPUTS)
    return hashlib.sha256(identity.encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--log", type=Path)
    parser.add_argument("--embodied-feature", choices=("off", "on"))
    parser.add_argument("--single-cpu", action="store_true")
    args = parser.parse_args()
    app = Path(__file__).resolve().parents[1]
    workspace = app.parents[2]
    case = workspace / "test-suit/starryos/qemu/system/embodied-contract"
    inputs = [app / "CMakeLists.txt"] + sorted(
        p for directory in (app / "workloads", app / "tests", app / "telemetry")
        for p in directory.rglob("*") if p.suffix in (".c", ".h", ".py"))
    inputs += [p for p in (case / "CMakeLists.txt", case / "src/main.c") if p.is_file()]
    stamp_case = workspace / "test-suit/starryos/embodied-baseline/c" if args.single_cpu else case
    fingerprint = hashlib.sha256()
    fingerprint.update(("single-cpu=" + str(args.single_cpu)).encode())
    for path in inputs:
        fingerprint.update(str(path.relative_to(workspace)).encode() + b"\0")
        fingerprint.update(path.read_bytes())
    stamp = stamp_case / ".controller-inputs.sha256"
    feature = args.embodied_feature
    if feature:
        fingerprint.update(("embodied-feature=" + feature).encode())
    value = fingerprint.hexdigest() + "\n"
    if not stamp.exists() or stamp.read_text() != value:
        stamp.write_text(value)
    print("CONTROLLER_INPUTS_SHA256 " + value.strip(), flush=True)
    if args.prepare_only:
        return 0
    source_sha = runner_identity(app)
    log = args.log or workspace.parents[1] / "build/logs/controller-guest.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    command = ["cargo", "xtask", "starry", "test", "qemu", "--arch", "riscv64",
               "-c", "embodied-baseline" if args.single_cpu else "qemu/system/embodied-contract"]
    identities = []
    runner_identities = []
    expected_runner = runner_identity(app)
    env = dict(os.environ)
    env["WL_SINGLE_CPU_BASELINE"] = "1" if args.single_cpu else "0"
    if feature:
        env["FEATURES"] = "embodied" if feature == "on" else ""
        env["WL_EXPECT_EMBODIED"] = "1" if feature == "on" else "0"
    with log.open("w") as output:
        process = subprocess.Popen(command, cwd=str(workspace), stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, env=env)
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            output.write(line)
            if line.startswith("CONTROLLER_CONFIG "):
                fields = dict(item.split("=", 1) for item in line.split()[1:])
                identities.append(fields.get("source_sha256"))
            if line.startswith("RUNNER_CONFIG "):
                fields = dict(item.split("=", 1) for item in line.split()[1:])
                runner_identities.append(fields.get("source_sha256"))
        status = process.wait()
    if status:
        return status
    if not identities or any(identity != source_sha for identity in identities):
        print("controller guest source identity mismatch", file=sys.stderr)
        return 1
    if not runner_identities or any(identity != expected_runner for identity in runner_identities):
        print("runner guest source identity mismatch", file=sys.stderr)
        return 1
    print("RUNNER_GUEST_SOURCE_VERIFIED " + expected_runner)
    print("CONTROLLER_GUEST_SOURCE_VERIFIED " + source_sha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
