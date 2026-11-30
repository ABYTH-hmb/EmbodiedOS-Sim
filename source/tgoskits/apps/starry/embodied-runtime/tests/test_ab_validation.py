#!/usr/bin/env python3
"""Validate real guest pair and reject changes that would invalidate comparison."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--log", type=Path, required=True)
parser.add_argument("--sha", required=True)
args, rest = parser.parse_known_args()
SCRIPT = Path(__file__).resolve().parents[1] / "telemetry/ab_v1.py"


class PairValidation(unittest.TestCase):
    def test_valid_pair_and_rejection_before_export(self):
        self.assertTrue(SCRIPT.is_file(), "A/B comparison validator is missing")
        raw = args.log.read_text()
        for label in ("valid", "budget", "policy", "source"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                text = raw
                before, after = text.split("RUNNER_CASE_BEGIN baseline-B", 1)
                if label == "budget": after = after.replace("runtime_hi_ns=2000000", "runtime_hi_ns=3000000", 1)
                if label == "policy": after = after.replace("RUNNER_SCHED role=controller policy=6", "RUNNER_SCHED role=controller policy=0", 1)
                if label == "source": after = after.replace(args.sha, "0" * 64, 1)
                path = Path(directory); log = path / "raw.log"; out = path / "export"
                log.write_text(before + "RUNNER_CASE_BEGIN baseline-B" + after)
                result = subprocess.run(["python3", str(SCRIPT), "--log", str(log), "--out", str(out),
                    "--expected-source-sha", args.sha, "--run-id", "contract", "--environment", "starry-qemu-riscv64"],
                    capture_output=True, text=True)
                if label == "valid":
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue((out / "manifest.json").is_file())
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *rest])
