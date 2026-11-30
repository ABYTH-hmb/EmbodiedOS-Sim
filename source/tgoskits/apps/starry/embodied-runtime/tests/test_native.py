#!/usr/bin/env python3
"""Real Linux client integration; native Deadline success is proved separately in guest."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import unittest

parser = argparse.ArgumentParser()
parser.add_argument("--build", type=Path, required=True)
args, rest = parser.parse_known_args()
BUILD = args.build.resolve()


def fields(text, prefix):
    return [dict(v.split("=", 1) for v in line.split()[1:])
            for line in text.splitlines() if line.startswith(prefix + " ")]


class NativeBaseline(unittest.TestCase):
    def run_group(self, group, cpu, *extra):
        command = [str(BUILD / "wl-runner"), "--baseline", group, "--cpu", str(cpu),
                   "--sensor", str(BUILD / "wl-sensor"), "--perception", str(BUILD / "wl-perception"),
                   "--controller", str(BUILD / "wl-controller"), "--background", str(BUILD / "wl-background"), *extra]
        return subprocess.run(command, capture_output=True, text=True, timeout=5)

    def test_fair_round_applies_and_observes_every_role(self):
        cpu = min(os.sched_getaffinity(0))
        result = self.run_group("A", cpu)
        self.assertEqual(result.returncode, 0, result.stderr)
        reports = fields(result.stdout, "RUNNER_SCHED")
        self.assertEqual({v["role"] for v in reports}, {"sensor", "perception", "controller", "background"})
        for report in reports:
            self.assertEqual(report["policy"], "0")
            self.assertEqual(report["cpu"], str(cpu))
            self.assertEqual(report["affinity_count"], "1")
        config = fields(result.stdout, "RUNNER_CONFIG")[0]
        self.assertEqual(config["runtime_hi_ns"], "2000000")
        self.assertEqual(config["baseline"], "A")
        self.assertEqual(config["transport"], "pipe")
        summary = fields(result.stdout, "RUNNER_SUMMARY")[0]
        self.assertEqual(summary["spawned"], summary["reaped"])
        self.assertEqual(summary["spawned"], "4")
        self.assertIn("RUNNER_OK", result.stdout)

    def test_native_setup_failure_never_reaches_go_or_success(self):
        # A syntactically valid but unavailable CPU must fail during peer setup.
        cpu = next(i for i in range(1024) if i not in os.sched_getaffinity(0))
        result = self.run_group("B", cpu)
        self.assertNotEqual(result.returncode, 0)
        summaries = fields(result.stdout, "RUNNER_SUMMARY")
        self.assertEqual(len(summaries), 1, result.stdout)
        self.assertEqual(summaries[0]["result"], "failed")
        self.assertEqual(summaries[0]["spawned"], summaries[0]["reaped"])
        self.assertNotIn("RUNNER_OK", result.stdout)
        for child in fields(result.stdout, "RUNNER_CHILD"):
            self.assertEqual(child["start_ns"], "0")
            self.assertFalse(Path("/proc").joinpath(child["pid"]).exists())
        invalid = self.run_group("B", min(os.sched_getaffinity(0)), "--runtime-hi-ns", "10000001")
        self.assertEqual(invalid.returncode, 2)
        self.assertNotIn("RUNNER_CHILD", invalid.stdout)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *rest])
