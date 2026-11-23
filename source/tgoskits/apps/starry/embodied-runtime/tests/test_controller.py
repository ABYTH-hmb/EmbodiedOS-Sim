#!/usr/bin/env python3
"""CLI contract tests; real clocks on Linux, not guest scheduling evidence."""
import argparse
import csv
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

parser = argparse.ArgumentParser()
parser.add_argument("--binary", required=True)
options, remaining = parser.parse_known_args()
BINARY = str(Path(options.binary).resolve())


def fields(line):
    return dict(item.split("=", 1) for item in line.split()[1:])


class ControllerContract(unittest.TestCase):
    def run_controller(self, *args, env=None):
        try:
            return subprocess.run([BINARY, *args], capture_output=True, text=True,
                                  timeout=10, env=env)
        except FileNotFoundError:
            self.fail("wl-controller implementation is missing: " + BINARY)

    def validate_run(self, result, planned, period, work):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        self.assertTrue(lines[0].startswith("CONTROLLER_CONFIG "))
        self.assertTrue(lines[-1].startswith("CONTROLLER_SUMMARY "))
        config, summary = fields(lines[0]), fields(lines[-1])
        self.assertEqual(int(config["planned"]), planned)
        self.assertEqual(int(config["period_ns"]), period)
        self.assertEqual(int(config["deadline_ns"]), period)
        self.assertEqual(int(config["work_ns"]), work)
        rows = list(csv.DictReader(io.StringIO("\n".join(lines[1:-1]))))
        self.assertTrue(rows)
        self.assertEqual(list(rows[0]), ["release_ns", "start_ns", "finish_ns",
                         "exec_ns", "job_seq", "task_class", "mode", "drop_flag"])
        epoch = int(rows[0]["release_ns"])
        previous_seq, previous_finish, cpu_sum, late = -1, 0, 0, 0
        for row in rows:
            seq = int(row["job_seq"])
            release, start, finish, cpu = (int(row[key]) for key in
                                          ("release_ns", "start_ns", "finish_ns", "exec_ns"))
            self.assertGreater(seq, previous_seq)
            self.assertLess(seq, planned)
            self.assertEqual(release, epoch + seq * period)
            self.assertGreaterEqual(start, release)
            self.assertGreaterEqual(finish, start)
            self.assertGreaterEqual(cpu, work)
            self.assertLessEqual(cpu, finish - start)
            if previous_seq >= 0:
                self.assertGreater(release, previous_finish,
                                   "expired releases must be counted as skipped")
                self.assertLessEqual(release - period, previous_finish,
                                     "must not skip a future release")
            self.assertEqual(row["task_class"], "unmanaged")
            self.assertEqual(row["mode"], "NA")
            self.assertEqual(row["drop_flag"], "NA")
            late += finish > release + period
            cpu_sum += cpu
            previous_seq, previous_finish = seq, finish
        if previous_seq < planned - 1:
            self.assertGreaterEqual(previous_finish, epoch + (planned - 1) * period,
                                    "must not skip future releases at the tail")
        self.assertEqual(int(rows[0]["job_seq"]), 0)
        self.assertEqual(int(summary["planned"]), planned)
        self.assertEqual(int(summary["executed"]), len(rows))
        self.assertEqual(int(summary["skipped"]), planned - len(rows))
        self.assertEqual(int(summary["late"]), late)
        self.assertEqual(int(summary["cpu_total_ns"]), cpu_sum)
        return rows, summary

    def test_finite_run(self):
        self.validate_run(self.run_controller(), 100, 10_000_000, 1_000_000)

    def test_overload_skips_without_rebasing_release(self):
        rows, summary = self.validate_run(self.run_controller(
            "--jobs", "12", "--period-ns", "1000000", "--work-ns", "3500000"),
            12, 1_000_000, 3_500_000)
        self.assertGreater(int(summary["skipped"]), 0)
        self.assertGreater(int(summary["late"]), 0)

    def test_bad_input_stops_before_measurement(self):
        for args in [("--jobs", "0"), ("--jobs", "100001"),
                     ("--jobs", "-1"), ("--period-ns", "0"),
                     ("--work-ns", "1x"), ("--work-ns", "18446744073709551616"),
                     ("--jobs",), ("--unknown", "1")]:
            with self.subTest(args=args):
                result = self.run_controller(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("wl-controller:", result.stderr)

    def test_guest_runner_rejects_stale_identity_and_preserves_exit_status(self):
        import hashlib
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            app = workspace / "apps/starry/embodied-runtime"
            (app / "tests").mkdir(parents=True)
            (app / "workloads").mkdir()
            (app / "CMakeLists.txt").write_text("project(fixture C)\n")
            source = app / "workloads/wl-controller.c"
            source.write_text("fixture input\n")
            helper = app / "tests/run_guest.py"
            shutil.copyfile(Path(__file__).with_name("run_guest.py"), helper)
            case = workspace / "test-suit/starryos/qemu/system/embodied-contract"
            case.mkdir(parents=True)
            tools = workspace / "tools"
            tools.mkdir()
            cargo = tools / "cargo"
            cargo.write_text("""#!/usr/bin/env python3
import os, sys
from pathlib import Path
if str(Path.cwd()) != os.environ['EXPECTED_WORKSPACE']:
    sys.exit(9)
print('CONTROLLER_CONFIG source_sha256=' + os.environ['FIXTURE_SHA'])
print('RUNNER_CONFIG source_sha256=' + os.environ['FIXTURE_RUNNER_SHA'])
sys.exit(int(os.environ['FIXTURE_EXIT']))
""")
            cargo.chmod(0o755)
            for name in ("shared.h", "shared.c", "ring.h", "ring.c", "sensor_stream.c", "wl-runner.c", "wl-sensor.c", "wl-perception.c", "cpu_work.h", "cpu_work.c", "transport.h", "transport.c", "wl-background.c", "native_sched.h", "native_sched.c"):
                (app / "workloads" / name).write_text("fixture peer input\n")
            names = ("CMakeLists.txt", "workloads/shared.h", "workloads/shared.c", "workloads/ring.h", "workloads/ring.c",
                     "workloads/sensor_stream.c", "workloads/wl-runner.c", "workloads/wl-sensor.c", "workloads/wl-perception.c",
                     "workloads/cpu_work.h", "workloads/cpu_work.c", "workloads/transport.h", "workloads/transport.c",
                     "workloads/wl-background.c", "workloads/wl-controller.c", "workloads/native_sched.h", "workloads/native_sched.c")
            identity = "".join(name + ":" + hashlib.sha256((app / name).read_bytes()).hexdigest() + "\n"
                               for name in names)
            runner_sha = hashlib.sha256(identity.encode()).hexdigest()
            expected = runner_sha
            env = dict(os.environ, PATH=str(tools) + os.pathsep + os.environ["PATH"],
                       EXPECTED_WORKSPACE=str(workspace), FIXTURE_SHA=expected, FIXTURE_RUNNER_SHA=runner_sha, FIXTURE_EXIT="0")
            log = workspace / "run.log"
            command = ["python3", str(helper), "--log", str(log)]
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, log.read_text())
            env["FIXTURE_RUNNER_SHA"] = "stale"
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            env["FIXTURE_RUNNER_SHA"] = runner_sha
            env["FIXTURE_SHA"] = "stale"
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            env.update(FIXTURE_SHA=expected, FIXTURE_EXIT="7")
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 7)

    def test_guest_fingerprint_tracks_external_app_source(self):
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            app = workspace / "apps/starry/embodied-runtime"
            (app / "tests").mkdir(parents=True)
            (app / "workloads").mkdir()
            (app / "CMakeLists.txt").write_text("project(fixture C)\n")
            source = app / "workloads/wl-controller.c"
            source.write_text("first input\n")
            helper = app / "tests/run_guest.py"
            shutil.copyfile(Path(__file__).with_name("run_guest.py"), helper)
            case = workspace / "test-suit/starryos/qemu/system/embodied-contract"
            case.mkdir(parents=True)
            command = ["python3", str(helper), "--prepare-only"]
            subprocess.run(command, capture_output=True, text=True, check=True)
            stamp = case / ".controller-inputs.sha256"
            first = stamp.read_text()
            subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertEqual(stamp.read_text(), first)
            source.write_text("changed input\n")
            subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertNotEqual(stamp.read_text(), first)

    def test_libc_policy_stub_is_bypassed(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "policy_stub.c"
            library = Path(directory) / "policy_stub.so"
            source.write_text("""#include <errno.h>
#include <sys/types.h>
int sched_getscheduler(pid_t pid) {
    (void)pid; errno = ENOSYS; return -1;
}
""")
            subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            str(source), "-o", str(library)], check=True)
            env = dict(os.environ, LD_PRELOAD=str(library))
            self.validate_run(self.run_controller("--jobs", "2", env=env),
                              2, 10_000_000, 1_000_000)

    def test_cpu_clock_failure_does_not_fall_back_to_wall_time(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "clock_fault.c"
            library = Path(directory) / "clock_fault.so"
            source.write_text("""#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <time.h>
int clock_gettime(clockid_t id, struct timespec *value) {
    if (id == CLOCK_THREAD_CPUTIME_ID) { errno = EINVAL; return -1; }
    int (*real_clock)(clockid_t, struct timespec *) = dlsym(RTLD_NEXT, "clock_gettime");
    return real_clock(id, value);
}
""")
            subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            str(source), "-ldl", "-o", str(library)], check=True)
            env = dict(os.environ, LD_PRELOAD=str(library))
            result = self.run_controller(env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("CPU clock", result.stderr)


if __name__ == "__main__":
    unittest.main(argv=[__file__, *remaining])
