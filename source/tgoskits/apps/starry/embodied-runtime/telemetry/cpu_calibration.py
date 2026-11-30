#!/usr/bin/env python3
"""Report measured CPU-target error; strict mode never hides outliers."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
from csv_v1 import require, number

JOB_HEADER = ("release_ns", "start_ns", "finish_ns", "exec_ns", "job_seq", "task_class", "mode", "drop_flag")


def quantile(values, p):
    return sorted(values)[max(0, math.ceil(len(values) * p) - 1)]


def analyze(text, expected_sha, tolerance_ppm):
    require(bool(re.fullmatch(r"[0-9a-f]{64}", expected_sha)), "invalid expected identity")
    runs = []
    pattern = r"CONTROLLER_CONFIG ([^\r\n]+)\r?\n(.*?)CONTROLLER_SUMMARY ([^\r\n]+)"
    for match in re.finditer(pattern, text, re.S):
        config = dict(item.split("=", 1) for item in match[1].split())
        summary = dict(item.split("=", 1) for item in match[3].split())
        require(config["source_sha256"] == expected_sha, "controller identity mismatch")
        target = number(config["work_ns"]); require(target > 0, "zero CPU target")
        planned = number(config["planned"]); period = number(config["period_ns"])
        require(1 <= planned <= 100000 and 0 < period <= 60000000000 and target <= 1000000000 and
                number(config["deadline_ns"]) == period, "invalid controller configuration")
        table = list(csv.reader(io.StringIO(match[2]), strict=True))
        require(table and tuple(table[0]) == JOB_HEADER and len(table) > 1, "missing controller samples")
        errors, execs, total, previous = [], [], 0, -1
        previous_finish, late = 0, 0
        epoch = None
        for row in table[1:]:
            require(len(row) == 8, "invalid controller row width")
            release, start, finish, cpu, seq = (number(x) for x in row[:5])
            if epoch is None:
                require(seq == 0, "missing initial controller job")
                epoch = release
            require(previous < seq < planned and release == epoch + seq * period and release <= start <= finish and
                    0 < cpu <= finish - start and row[5:] == ["unmanaged", "NA", "NA"], "invalid controller sample")
            if previous >= 0:
                require(release > previous_finish and release - period <= previous_finish, "invalid skipped-release gap")
            previous = seq; previous_finish = finish
            late += finish > release + period
            total += cpu; execs.append(cpu)
            errors.append(abs(cpu - target) * 1000000 / target)
        count = len(execs)
        require(previous == planned - 1 or previous_finish >= epoch + (planned - 1) * period,
                "unexpired tail jobs were dropped")
        require(number(summary["late"]) == late, "incorrect late count")
        require(number(summary["planned"]) == planned and number(summary["executed"]) == count and
                number(summary["skipped"]) + count == planned and number(summary["cpu_total_ns"]) == total,
                "controller summary mismatch")
        labels = re.findall(r"(?:CONTROLLER|RUNNER)_CASE_BEGIN ([^\r\n]+)", text[:match.start()])
        outside = sum(error > tolerance_ppm for error in errors)
        runs.append({"case": labels[-1] if labels else "standalone", "target_ns": target,
                     "planned": planned, "executed": count, "skipped": number(summary["skipped"]),
                     "min_exec_ns": min(execs), "mean_exec_ns": total / count, "max_exec_ns": max(execs),
                     "mean_error_ppm": sum(errors) / count, "p95_error_ppm": quantile(errors, .95),
                     "p99_error_ppm": quantile(errors, .99), "max_error_ppm": max(errors),
                     "outside_tolerance": outside, "within_tolerance": count - outside,
                     "all_within_tolerance": outside == 0})
    require(runs and len(runs) == len(re.findall(r"CONTROLLER_CONFIG ", text)), "missing/incomplete calibration runs")
    return {"source_sha256": expected_sha, "tolerance_ppm": tolerance_ppm,
            "error_definition": "abs(exec_ns-target_ns)/target_ns", "runs": runs,
            "all_within_tolerance": all(run["all_within_tolerance"] for run in runs)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--expected-source-sha", required=True)
    parser.add_argument("--tolerance-ppm", type=int, default=100000)
    parser.add_argument("--require-all", action="store_true")
    args = parser.parse_args()
    try:
        require(0 <= args.tolerance_ppm <= 1000000, "invalid tolerance")
        raw = args.log.read_bytes()
        report = analyze(raw.decode(), args.expected_source_sha, args.tolerance_ppm)
        report["raw_log_sha256"] = hashlib.sha256(raw).hexdigest()
        args.out.parent.mkdir(parents=True, exist_ok=True)
        require(not args.out.exists(), "refusing to overwrite calibration evidence")
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        print("CPU_CALIBRATION all_within_tolerance=" + str(report["all_within_tolerance"]).lower())
        return 3 if args.require_all and not report["all_within_tolerance"] else 0
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print("cpu-calibration: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
