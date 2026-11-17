#!/usr/bin/env python3
"""Export one strictly matched native A/B smoke pair, without claiming statistical improvement."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from csv_v1 import HEADER, metadata, number, require, select_case, validate
from cpu_calibration import analyze, quantile


def pair(text, expected_sha):
    groups = {}
    for group in ("A", "B"):
        block = select_case(text, "baseline-" + group)
        rows, frame = validate(block, expected_sha)
        config = metadata(block, "RUNNER_CONFIG")
        require(config["baseline"] == group and config["transport"] == ("pipe" if group == "A" else "shm"),
                "incorrect baseline transport")
        require(config["controller_enabled"] == config["background_enabled"] == "1", "missing workload")
        cpu, hi = number(config["cpu"], 1023), number(config["runtime_hi_ns"])
        require(0 < hi <= 10000000, "invalid HI budget")
        observed = {}
        for line in re.findall(r"^RUNNER_SCHED ([^\r\n]+)", block, re.M):
            fields = metadata("RUNNER_SCHED " + line, "RUNNER_SCHED")
            role = fields.pop("role")
            require(role not in observed and role in ("sensor", "perception", "controller", "background"),
                    "duplicate/unknown native role")
            values = {name: number(fields[name]) for name in
                      ("policy", "cpu", "affinity_count", "runtime_ns", "deadline_ns", "period_ns")}
            expected = 6 if group == "B" and role in ("controller", "perception") else 0
            require(values["policy"] == expected and values["cpu"] == cpu and values["affinity_count"] == 1,
                    "native policy/affinity mismatch")
            if expected == 6:
                require(values["runtime_ns"] == hi and values["deadline_ns"] == values["period_ns"] == 10000000,
                        "native HI reservation mismatch")
            observed[role] = values
        require(len(observed) == 4, "missing native readback")
        ctrl = metadata(block, "CONTROLLER_CONFIG"); summary = metadata(block, "CONTROLLER_SUMMARY")
        require(number(ctrl["policy"]) == (0 if group == "A" else 6), "controller observed policy mismatch")
        calibration = analyze(block, expected_sha, 100000)["runs"][0]
        require(number(ctrl["period_ns"]) == number(ctrl["deadline_ns"]) == 10000000,
                "controller period differs from native reservation")
        table = re.search(r"CONTROLLER_CONFIG [^\n]+\n(.*?)CONTROLLER_SUMMARY ", block, re.S)
        require(table is not None, "missing controller CSV")
        jobs_csv = table[1]; jobs = list(csv.reader(io.StringIO(jobs_csv)))[1:]
        responses = [int(row[2]) - int(row[0]) for row in jobs]
        jitters = [int(row[1]) - int(row[0]) for row in jobs]
        planned = number(summary["planned"]); late = number(summary["late"]); skipped = number(summary["skipped"])
        groups[group] = {"config": config, "controller_config": ctrl,
                         "background_config": metadata(block, "BACKGROUND_CONFIG"),
                         "observed": observed, "frames": frame, "calibration": calibration,
                         "summary": {"planned": planned, "executed": len(jobs), "skipped": skipped, "late": late,
                                     "unserved_rate": (late + skipped) / planned,
                                     "response_p95_ns": quantile(responses, .95), "response_p99_ns": quantile(responses, .99),
                                     "jitter_p99_ns": quantile(jitters, .99)},
                         "rows": rows, "jobs_csv": jobs_csv}
    a, b = groups["A"], groups["B"]
    require({k: v for k, v in a["config"].items() if k not in ("baseline", "transport")} ==
            {k: v for k, v in b["config"].items() if k not in ("baseline", "transport")}, "A/B workload or HI budget differs")
    require({k: v for k, v in a["controller_config"].items() if k != "policy"} ==
            {k: v for k, v in b["controller_config"].items() if k != "policy"}, "A/B controller profile differs")
    require(a["background_config"] == b["background_config"], "A/B Background profile differs")
    return groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-source-sha", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--environment", required=True)
    args = parser.parse_args()
    try:
        require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.run_id)), "invalid run id")
        raw = args.log.read_bytes(); groups = pair(raw.decode(), args.expected_source_sha)
        require(not args.out.exists(), "refusing to overwrite pair evidence")
        args.out.mkdir(parents=True)
        manifest = {"schema_version": 1, "kind": "native-ab-smoke", "run_id": args.run_id,
                    "environment": args.environment, "source_sha256": args.expected_source_sha,
                    "raw_log_sha256": hashlib.sha256(raw).hexdigest(), "rounds_per_group": 1, "groups": {}}
        for name, data in groups.items():
            out = args.out / name; out.mkdir()
            rows = data.pop("rows"); jobs = data.pop("jobs_csv")
            stream = io.StringIO(newline=""); writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(HEADER); writer.writerows(rows)
            (out / "frames.csv").write_text(stream.getvalue()); (out / "jobs.csv").write_text(jobs)
            (out / "manifest.json").write_text(json.dumps(data, indent=2) + "\n")
            manifest["groups"][name] = data
        (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        print("NATIVE_AB_V1_EXPORTED " + str(args.out))
        return 0
    except (ValueError, KeyError, OSError, UnicodeError, csv.Error) as error:
        print("ab-v1: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
