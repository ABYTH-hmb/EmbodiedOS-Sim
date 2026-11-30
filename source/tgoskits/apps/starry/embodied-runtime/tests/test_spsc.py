#!/usr/bin/env python3
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from run_guest import runner_identity

BUILD = None
APP = Path(__file__).resolve().parents[1]


class SpscTest(unittest.TestCase):
    def test_full_empty_borrowed_slot_and_counter_wrap(self):
        binary = BUILD / "ring-contract-test"
        self.assertTrue(binary.is_file(), "SPSC contract executable not built: feature missing")
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=3)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SPSC_RING_CONTRACT_PASSED", result.stdout)

    def test_real_peers_csv_and_wrap(self):
        cases = [("normal", []), ("slow", ["--consumer-delay-ns", "10000000"]),
                 ("wrap", ["--cursor-start", "18446744073709551612", "--slots", "4"])]
        for name, options in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as directory:
                d = Path(directory)
                result = subprocess.run([str(BUILD / "wl-runner"), "--sensor", str(BUILD / "wl-sensor"),
                    "--perception", str(BUILD / "wl-perception"), "--frames", "32", "--timeout-ms", "1500", *options],
                    capture_output=True, text=True, timeout=4)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                log = d / "run.log"; log.write_text(result.stdout)
                export = subprocess.run(["python3", str(APP / "telemetry/csv_v1.py"), "--log", str(log),
                    "--out", str(d / "bundle"), "--run-id", name, "--environment", "linux-host", "--expected-source-sha", runner_identity(APP)],
                    capture_output=True, text=True)
                self.assertEqual(export.returncode, 0, export.stdout + export.stderr)
                manifest = json.loads((d / "bundle/manifest.json").read_text())
                rows = list(csv.DictReader(io.StringIO((d / "bundle/frames.csv").read_text())))
                self.assertEqual(len(rows), 32)
                self.assertEqual(manifest["planned"], manifest["consumed"] + manifest["dropped_full"])
                self.assertGreater(manifest["consumed"], 0)
                # Rejection checks operate on real valid output, not a fake producer.
                bad_cases = [("identity", result.stdout.replace(runner_identity(APP), "0" * 64)),
                             ("version", result.stdout.replace("schema_version=1", "schema_version=99")),
                             ("missing-row", result.stdout.replace(next(x for x in result.stdout.splitlines() if x.startswith("0,")) + "\n", "")),
                             ("summary", result.stdout.replace("planned=32", "planned=31"))]
                lines = result.stdout.splitlines()
                consumed = [i for i, line in enumerate(lines) if line.endswith(",consumed,NA")]
                def changed(index, column, value):
                    altered = lines.copy(); row = altered[index].split(","); row[column] = value
                    altered[index] = ",".join(row)
                    return "\n".join(altered) + "\n"
                bad_cases.append(("crc", changed(consumed[0], 7, str((int(lines[consumed[0]].split(",")[7]) + 1) & 0xffffffff))))
                if len(consumed) > 1:
                    bad_cases.append(("overlap", changed(consumed[0], 5, lines[consumed[1]].split(",")[5])))
                if name == "slow":
                    bad_cases.append(("short-delay", changed(consumed[0], 5, lines[consumed[0]].split(",")[4])))
                dropped = [i for i, line in enumerate(lines) if line.endswith(",dropped,full")]
                if dropped:
                    bad_cases.append(("drop-zero", changed(dropped[0], 3, "0")))
                for label, bad in bad_cases:
                    with self.subTest(rejection=label):
                        badlog = d / (label + ".log"); badlog.write_text(bad)
                        invalid = subprocess.run(["python3", str(APP / "telemetry/csv_v1.py"), "--log", str(badlog),
                            "--out", str(d / label), "--run-id", label, "--environment", "linux-host", "--expected-source-sha", runner_identity(APP)], capture_output=True, text=True)
                        self.assertNotEqual(invalid.returncode, 0, label)
                        self.assertFalse((d / label).exists(), label)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--build", type=Path, required=True)
    args, remaining = parser.parse_known_args(); BUILD = args.build.resolve()
    unittest.main(argv=[sys.argv[0], *remaining])
