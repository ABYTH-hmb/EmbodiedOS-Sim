#!/usr/bin/env python3
"""Check the four explicit G0 evidence items; preserve CPU-accuracy limitations separately."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "telemetry"))
from ab_v1 import pair
from cpu_calibration import analyze
from csv_v1 import require, metadata


def check(off, on, smp, listing, sha):
    require("embodied-baseline" in listing and re.search(r"[─ ]system(?:\s|$)", listing), "missing test discovery evidence")
    pairs, calibration = {}, {}
    for text in (off, on, smp):
        lines = [line for line in text.splitlines() if line.startswith(("CONTROLLER_CONFIG ", "RUNNER_CONFIG "))]
        require(lines, "missing workload identity")
        for line in lines:
            require(metadata(line, line.split()[0])["source_sha256"] == sha, "stale workload identity")
    for state, text in (("off", off), ("on", on)):
        require("all starry qemu tests passed" in text and
                re.search(r"STARRY_SYSTEM_TEST_SUMMARY: total=1 passed=1 failed=0", text), "guest suite did not pass")
        require("Welcome to Starry OS!" in text and "SMP=1\n" in text, "missing serial/single-CPU build evidence")
        proof = "G0_FEATURE_PASSED state=" + state + " device_present=" + ("0" if state == "off" else "1 abi_version=1 version_bytes=8 info_bytes=32")
        require(text.count(proof) == 1 and text.count("G0_ROOTFS_CONTRACT_PASSED programs=5") == 1,
                "missing feature/rootfs proof")
        feature_sets = re.findall(r"cargo build -p starryos [^\n]*?--features ([^\s]+)", text)
        require(feature_sets and any("embodied" in value.split(",") for value in feature_sets) == (state == "on"),
                "kernel feature build command mismatch")
        data = pair(text, sha)
        pairs[state] = {group: {"config": run["config"], "controller_config": run["controller_config"],
                              "background_config": run["background_config"], "observed": run["observed"], "summary": run["summary"]}
                        for group, run in data.items()}
        calibration[state] = analyze(text, sha, 100000)
    for group in ("A", "B"):
        require(pairs["off"][group]["config"] == pairs["on"][group]["config"], "feature toggle changed workload profile")
        require(pairs["off"][group]["observed"] == pairs["on"][group]["observed"], "feature toggle changed native policy")
        for profile in ("controller_config", "background_config"):
            require(pairs["off"][group][profile] == pairs["on"][group][profile], "feature toggle changed " + profile)
    require("SMP=4\n" in smp and "all starry qemu tests passed" in smp and
            "NATIVE_ADMISSION_REJECTION_PASSED before_go=1 reaped=4" in smp and
            "G0_FEATURE_PASSED state=off device_present=0" in smp, "missing original SMP regression/admission rejection")
    return {"kind": "g0-evidence-check", "g0_four_items_passed": True,
            "checks": {"serial_boot_and_selected_tests": True, "test_discovery": True,
                       "native_ab_one_round_each": True, "feature_off_on_regression": True},
            "source_sha256": sha, "architecture": "riscv64", "positive_pair_vcpus": 1,
            "smp_regression_vcpus": 4, "pairs": pairs,
            "cpu_accuracy_all_within_10_percent": all(v["all_within_tolerance"] for v in calibration.values()),
            "cpu_calibration": calibration,
            "limits": ["G0 evidence is not full-system 535-case regression or statistical performance proof",
                       "CPU accuracy is reported separately; G0 success does not override outliers",
                       "Native Deadline is not Embodied registration or LO/HI management"]}


def main():
    parser = argparse.ArgumentParser()
    for name in ("off-log", "on-log", "smp-log", "list-log"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source-sha", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        paths = {key: getattr(args, key + "_log") for key in ("off", "on", "smp", "list")}
        raw = {key: path.read_bytes() for key, path in paths.items()}
        result = check(*(raw[key].decode() for key in ("off", "on", "smp", "list")), args.expected_source_sha)
        result["evidence_sha256"] = {key: hashlib.sha256(value).hexdigest() for key, value in raw.items()}
        require(not args.out.exists(), "refusing to overwrite gate evidence")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n")
        print("G0_FOUR_ITEMS_PASSED cpu_accuracy_all_within_10_percent=" + str(result["cpu_accuracy_all_within_10_percent"]).lower())
        return 0
    except (OSError, ValueError, KeyError) as error:
        print("g0-check: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
