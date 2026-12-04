#!/usr/bin/env python3
"""The gate must reject a missing feature-off device proof, even if workloads pass."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import re
import sys
import unittest
parser = argparse.ArgumentParser()
for name in ("off-log", "on-log", "smp-log", "list-log"):
    parser.add_argument("--" + name, type=Path, required=True)
parser.add_argument("--sha", required=True)
args, rest = parser.parse_known_args()
SCRIPT = Path(__file__).with_name("check_g0.py")


class GateValidation(unittest.TestCase):
    def test_complete_evidence_and_missing_device_proof(self):
        self.assertTrue(SCRIPT.is_file(), "G0 acceptance checker is missing")
        for case in ("valid", "missing-feature", "malformed-source", "toggle-profile"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory); off = root / "off.log"; out = root / "gate.json"
                text = args.off_log.read_text()
                on = root / "on.log"; on_text = args.on_log.read_text()
                if case == "missing-feature":
                    text = text.replace("G0_FEATURE_PASSED state=off device_present=0", "feature not checked")
                if case == "malformed-source":
                    text = re.sub(r"(?m)^(RUNNER_CONFIG [^\n]*?source_sha256=)[^\s]+", r"\1invalid", text, count=1)
                if case == "toggle-profile":
                    on_text = on_text.replace("memory_bytes=1048576", "memory_bytes=1048575")
                off.write_text(text); on.write_text(on_text)
                command = ["python3", str(SCRIPT), "--off-log", str(off), "--on-log", str(on),
                           "--smp-log", str(args.smp_log), "--list-log", str(args.list_log),
                           "--expected-source-sha", args.sha, "--out", str(out)]
                result = subprocess.run(command, capture_output=True, text=True)
                if case == "valid":
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(out.is_file())
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *rest])
