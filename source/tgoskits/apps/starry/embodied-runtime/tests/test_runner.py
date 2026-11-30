#!/usr/bin/env python3
"""Real process integration tests; guest evidence is collected separately."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import tempfile
import unittest

BUILD = None


def fields(line):
    return dict(item.split("=", 1) for item in line.split()[1:])


class RunnerTest(unittest.TestCase):
    def run_case(self, mode=None, missing=False, inherited_fd=None, extra_env=None):
        runner = BUILD / "wl-runner"
        self.assertTrue(runner.is_file(), "wl-runner is not built: feature missing")
        env = dict(os.environ, **(extra_env or {}))
        env["WL_TEST_REAL_SENSOR"] = str(BUILD / "wl-sensor")
        sensor = BUILD / ("runner-peer-fixture" if mode else "wl-sensor")
        if mode:
            env["WL_TEST_PEER_MODE"] = mode
        if inherited_fd is not None:
            env["WL_TEST_CLOSED_FD"] = str(inherited_fd)
        if missing:
            sensor = BUILD / "does-not-exist"
        command = [str(runner), "--sensor", str(sensor), "--perception",
                   str(BUILD / "wl-perception"), "--timeout-ms", "500"]
        start = time.monotonic()
        result = subprocess.run(command, env=env, capture_output=True, text=True,
                                timeout=4, pass_fds=() if inherited_fd is None else (inherited_fd,))
        self.assertLess(time.monotonic() - start, 3)
        summaries = [fields(x) for x in result.stdout.splitlines() if x.startswith("RUNNER_SUMMARY ")]
        self.assertEqual(len(summaries), 1, result.stdout + result.stderr)
        summary = summaries[0]
        self.assertEqual(summary["spawned"], summary["reaped"], result.stdout)
        children = [fields(x) for x in result.stdout.splitlines() if x.startswith("RUNNER_CHILD ")]
        self.assertEqual(len(children), int(summary["spawned"]))
        self.assertTrue(all(x["reaped"] == "1" for x in children))
        for child in children:
            with self.assertRaises(ProcessLookupError):
                os.kill(int(child["pid"]), 0)
        return result, summary, children

    def test_shared_payload_and_barrier_after_delayed_ready(self):
        for mode in (None, "delayed-ready"):
            with self.subTest(mode=mode):
                with open("/dev/null") as sentinel:
                    result, summary, children = self.run_case(mode, inherited_fd=sentinel.fileno())
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(summary["result"], "ok")
                self.assertEqual(summary["published"], summary["ack"])
                self.assertGreater(int(summary["published"]), 0)
                self.assertEqual(int(summary["published"]) + int(summary["dropped_full"]), 32)
                self.assertEqual(len({x["pid"] for x in children}), 2)
                epoch = int(summary["epoch_ns"])
                self.assertGreaterEqual(epoch - max(int(x["ready_ns"]) for x in children), 50_000_000)
                for child in children:
                    self.assertGreater(int(child["ready_ns"]), 0)
                    self.assertLess(int(child["ready_ns"]), epoch)
                    self.assertGreaterEqual(int(child["start_ns"]), epoch)
                    self.assertEqual(child["exit"], "0")
                    self.assertEqual(child["signal"], "0")
                self.assertIn("RUNNER_OK", result.stdout)

    def test_failures_propagate_and_reap_children(self):
        for mode in ("missing-exec", "early-exit", "go-closed", "no-ready", "go-stall", "bad-payload"):
            with self.subTest(mode=mode):
                result, summary, children = self.run_case(None if mode == "missing-exec" else mode,
                                                  missing=mode == "missing-exec")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertEqual(summary["result"], "failed")
                self.assertNotIn("RUNNER_OK", result.stdout)
                self.assertIn("runner:", result.stderr)
                if mode == "go-closed":
                    self.assertIn("runner: GO:", result.stderr)
                if mode == "bad-payload":
                    self.assertGreaterEqual(int(summary["published"]), 1)
                    self.assertEqual(summary["ack"], "0")
                    peer = next(x for x in children if x["role"] == "perception")
                    self.assertEqual(peer["exit"], "1")
                    self.assertEqual(peer["signal"], "0")
                if mode in ("no-ready", "go-stall"):
                    peer = next(x for x in children if x["role"] == "sensor")
                    self.assertEqual(peer["signal"], "9")

    def test_partial_fork_failure_reaps_first_child(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "fork_failure.c"
            library = Path(directory) / "fork_failure.so"
            source.write_text("""#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <unistd.h>
pid_t fork(void) {
    static int count;
    if (++count == 2) { errno = EAGAIN; return -1; }
    pid_t (*real_fork)(void) = dlsym(RTLD_NEXT, "fork");
    return real_fork();
}
""")
            subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            str(source), "-ldl", "-o", str(library)], check=True)
            result, summary, _ = self.run_case(extra_env={"LD_PRELOAD": str(library)})
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(summary["spawned"], "1")
            self.assertEqual(summary["reaped"], "1")
            self.assertNotIn("RUNNER_OK", result.stdout)

    def test_deadline_also_rejects_already_satisfied_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            with self.subTest(boundary="data already available"):
                source = d / "expired_data.c"
                binary = d / "expired-data"
                source.write_text("""#include "shared.h"
#include <errno.h>
int main(void) {
    _Atomic uint64_t value;
    atomic_init(&value, 1);
    uint64_t now = wl_now();
    return !now || wl_wait_value(&value, 1, now - 1) != -1 || errno != ETIMEDOUT;
}
""")
                app = Path(__file__).resolve().parents[1]
                subprocess.run(["cc", "-std=c11", "-I" + str(app / "workloads"), str(source),
                                str(BUILD / "libwl-shared.a"), "-o", str(binary)], check=True)
                self.assertEqual(subprocess.run([str(binary)]).returncode, 0)
            with self.subTest(boundary="parent resumes after both children reaped"):
                source = d / "late_observation.c"
                library = d / "late_observation.so"
                source.write_text("""#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/wait.h>
#include <time.h>
static unsigned reaped;
pid_t waitpid(pid_t pid, int *status, int options) {
    pid_t (*real_wait)(pid_t, int *, int) = dlsym(RTLD_NEXT, "waitpid");
    pid_t result = real_wait(pid, status, options);
    if (result > 0) ++reaped;
    return result;
}
int clock_gettime(clockid_t id, struct timespec *ts) {
    int (*real_clock)(clockid_t, struct timespec *) = dlsym(RTLD_NEXT, "clock_gettime");
    int result = real_clock(id, ts);
    if (!result && id == CLOCK_MONOTONIC && reaped >= 2) ts->tv_sec += 60;
    return result;
}
""")
                subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                                str(source), "-ldl", "-o", str(library)], check=True)
                result, summary, _ = self.run_case(extra_env={"LD_PRELOAD": str(library)})
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(summary["result"], "failed")
                self.assertEqual(summary["reaped"], "2")
                self.assertNotIn("RUNNER_OK", result.stdout)

    def test_invalid_arguments_rejected_before_spawn(self):
        self.assertTrue((BUILD / "wl-runner").is_file(), "wl-runner is not built: feature missing")
        for args in (["--timeout-ms", "0"], ["--unknown"], ["--sensor"]):
            result = subprocess.run([str(BUILD / "wl-runner"), *args], capture_output=True, text=True, timeout=2)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("RUNNER_CHILD", result.stdout)
            self.assertNotIn("RUNNER_OK", result.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    args, rest = parser.parse_known_args()
    BUILD = args.build.resolve()
    unittest.main(argv=[sys.argv[0], *rest])
