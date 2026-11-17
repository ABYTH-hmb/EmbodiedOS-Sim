#!/usr/bin/env python3
import argparse
import os
import tempfile
import json
from pathlib import Path
import signal
import select
import subprocess
import sys
import time
import unittest

BUILD = None


def meta(text, name):
    return [dict(item.split("=", 1) for item in line.split()[1:])
            for line in text.splitlines() if line.startswith(name + " ")]


class LoadTest(unittest.TestCase):
    def runner(self, extra):
        command = [str(BUILD / "wl-runner"), "--sensor", str(BUILD / "wl-sensor"),
                   "--perception", str(BUILD / "wl-perception"), "--timeout-ms", "3000", *extra]
        result = subprocess.run(command, capture_output=True, text=True, timeout=6)
        summary = meta(result.stdout, "RUNNER_SUMMARY")
        self.assertEqual(len(summary), 1, result.stdout + result.stderr)
        self.assertEqual(summary[0]["spawned"], summary[0]["reaped"])
        for child in meta(result.stdout, "RUNNER_CHILD"):
            self.assertEqual(child["reaped"], "1")
            with self.assertRaises(ProcessLookupError):
                os.kill(int(child["pid"]), 0)
        return result, summary[0]

    def test_partial_io_eof_and_timeout(self):
        binary = BUILD / "loads-contract-test"
        self.assertTrue(binary.is_file(), "pipe boundary contract missing")
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=3)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("LOADS_IO_CONTRACT_PASSED", result.stdout)

    def test_cpu_clock_watchdog_and_calibration_gate(self):
        app = Path(__file__).resolve().parents[1]
        script = app / "telemetry/cpu_calibration.py"
        self.assertTrue(script.is_file(), "CPU calibration report tool missing")
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            source = d / "stalled.c"; library = d / "stalled.so"
            source.write_text("""#define _GNU_SOURCE
#include <time.h>
int clock_gettime(clockid_t id, struct timespec *ts) {
    static long wall;
    ts->tv_nsec = 0;
    ts->tv_sec = id == CLOCK_THREAD_CPUTIME_ID ? 0 : (wall += 2);
    return 0;
}
""")
            subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(library)], check=True)
            stalled = subprocess.run([str(BUILD / "wl-controller"), "--jobs", "1"],
                env=dict(os.environ, LD_PRELOAD=str(library)), capture_output=True, text=True, timeout=2)
            self.assertNotEqual(stalled.returncode, 0)
            self.assertNotIn("CONTROLLER_SUMMARY", stalled.stdout)
            # A controlled, structurally valid sample isolates the tolerance decision.
            fixture = """CONTROLLER_CONFIG planned=1 period_ns=10000000 deadline_ns=10000000 work_ns=1000000 policy=0 mono_resolution_ns=1 cpu_resolution_ns=1 source_sha256=SHA
release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag
100000000,100000000,102000000,1200000,0,unmanaged,NA,NA
CONTROLLER_SUMMARY planned=1 executed=1 skipped=0 late=0 cpu_total_ns=1200000 checksum=1
""".replace("SHA", "a" * 64)
            log = d / "probe.log"; log.write_text(fixture)
            command = ["python3", str(script), "--log", str(log), "--out", str(d / "calibration.json"),
                       "--expected-source-sha", "a" * 64]
            result = subprocess.run(command + ["--require-all"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
            report = json.loads((d / "calibration.json").read_text())
            self.assertFalse(report["all_within_tolerance"])
            self.assertEqual(report["runs"][0]["outside_tolerance"], 1)
            phantom = fixture.replace("planned=1 ", "planned=100 ").replace("executed=1 skipped=0", "executed=1 skipped=99")
            log.write_text(phantom)
            bad = subprocess.run(["python3", str(script), "--log", str(log), "--out", str(d / "phantom.json"),
                                  "--expected-source-sha", "a" * 64], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
            self.assertFalse((d / "phantom.json").exists())

    def test_pipe_payload_and_accounting(self):
        result, summary = self.runner(["--transport", "pipe"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(summary["transport"], "pipe")
        count = int(summary["published"])
        self.assertEqual(int(summary["pipe_write_bytes"]), count * 272)
        self.assertEqual(summary["pipe_write_bytes"], summary["pipe_read_bytes"])
        self.assertEqual(int(summary["copied_payload_bytes"]), count * 512)
        # Export the real pipe run, then reject a forged byte counter.
        import importlib.util
        spec = importlib.util.spec_from_file_location("csv_contract", Path(__file__).resolve().parents[1] / "telemetry/csv_v1.py")
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        source_sha = meta(result.stdout, "RUNNER_CONFIG")[0]["source_sha256"]
        module.validate(result.stdout, source_sha)
        with self.assertRaises(ValueError):
            module.validate(result.stdout.replace("pipe_write_bytes=" + summary["pipe_write_bytes"], "pipe_write_bytes=0"), source_sha)

    def test_background_limits_and_signal_stop(self):
        background = BUILD / "wl-background"
        self.assertTrue(background.is_file(), "Background executable missing")
        for args in (["--memory-bytes", "33554433"], ["--cycles", "1001"],
                     ["--period-ns", "1000000", "--work-ns", "2000000"]):
            bad = subprocess.run([str(background), *args], capture_output=True, text=True, timeout=2)
            self.assertEqual(bad.returncode, 2)
            self.assertNotIn("BACKGROUND_READY", bad.stdout)
        finite = subprocess.run([str(background), "--cycles", "8", "--work-ns", "100000",
                                 "--period-ns", "1000000", "--memory-bytes", "1048576"],
                                capture_output=True, text=True, timeout=3)
        self.assertEqual(finite.returncode, 0, finite.stderr)
        summary = meta(finite.stdout, "BACKGROUND_SUMMARY")[0]
        self.assertEqual(summary["cycles"], "8")
        self.assertEqual(summary["memory_bytes"], "1048576")
        process = subprocess.Popen([str(background), "--cycles", "1000"], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
        try:
            ready = b""
            deadline = time.monotonic() + 2
            while b"BACKGROUND_READY\n" not in ready:
                remaining = deadline - time.monotonic()
                self.assertGreater(remaining, 0, "Background did not reach READY")
                readable, _, _ = select.select([process.stdout.fileno()], [], [], remaining)
                self.assertTrue(readable, "Background READY timeout")
                chunk = os.read(process.stdout.fileno(), 4096)
                self.assertTrue(chunk, "Background exited before READY")
                ready += chunk
            process.send_signal(signal.SIGTERM)
            tail, errors = process.communicate(timeout=2)
            self.assertEqual(process.returncode, 0, errors)
            self.assertEqual(meta(ready.decode() + tail, "BACKGROUND_SUMMARY")[0]["stop_requested"], "1")
        finally:
            if process.poll() is None:
                process.kill(); process.wait()

    def test_four_loads_and_failure_cleanup(self):
        for transport in ("shm", "pipe"):
            result, summary = self.runner(["--transport", transport, "--controller", str(BUILD / "wl-controller"),
                "--background", str(BUILD / "wl-background"), "--background-memory-bytes", "1048576"])
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(summary["spawned"], "4")
            self.assertTrue(meta(result.stdout, "CONTROLLER_SUMMARY"))
            bg = meta(result.stdout, "BACKGROUND_SUMMARY")[0]
            self.assertEqual(bg["stop_requested"], "1")
            self.assertLess(int(bg["cycles"]), 1000)
            import importlib.util
            spec = importlib.util.spec_from_file_location("csv_contract", Path(__file__).resolve().parents[1] / "telemetry/csv_v1.py")
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            module.validate(result.stdout, meta(result.stdout, "RUNNER_CONFIG")[0]["source_sha256"])
        env = dict(os.environ, WL_TEST_PEER_MODE="go-stall")
        result = subprocess.run([str(BUILD / "wl-runner"), "--sensor", str(BUILD / "runner-peer-fixture"),
            "--perception", str(BUILD / "wl-perception"), "--background", str(BUILD / "wl-background"),
            "--timeout-ms", "300"], env=env, capture_output=True, text=True, timeout=3)
        self.assertNotEqual(result.returncode, 0)
        summary = meta(result.stdout, "RUNNER_SUMMARY")[0]
        self.assertEqual(summary["spawned"], "3")
        self.assertEqual(summary["reaped"], "3")
        self.assertNotIn("RUNNER_OK", result.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--build", type=Path, required=True)
    args, rest = parser.parse_known_args(); BUILD = args.build.resolve()
    unittest.main(argv=[sys.argv[0], *rest])
