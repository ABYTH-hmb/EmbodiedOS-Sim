#!/usr/bin/env python3
"""Validate the lcr sensor-frame v1 contract and export one complete successful run."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zlib

HEADER = ("frame_seq", "release_ns", "sample_ns", "publish_ns", "consume_start_ns",
          "consume_finish_ns", "payload_bytes", "crc32", "status", "drop_reason")
U64_MAX = (1 << 64) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(text, maximum=U64_MAX):
    require(bool(re.fullmatch(r"[0-9]+", text)), "expected unsigned decimal: " + text)
    value = int(text)
    require(value <= maximum, "integer out of range")
    return value


def metadata(text, prefix):
    lines = re.findall(re.escape(prefix) + r" ([^\r\n]+)", text)
    require(len(lines) == 1, "expected exactly one " + prefix)
    fields = {}
    for item in lines[0].split():
        key, value = item.split("=", 1)
        require(key not in fields, "duplicate metadata field")
        fields[key] = value
    return fields


def select_case(text, case):
    if case is None:
        return text
    blocks = re.findall(r"RUNNER_CASE_BEGIN ([A-Za-z0-9_-]+)\r?\n(.*?)(?=RUNNER_CASE_BEGIN |\Z)", text, re.S)
    selected = [body for name, body in blocks if name == case]
    require(len(selected) == 1 and "RUNNER_CASE_PASSED " + case in selected[0], "case not uniquely passed")
    return selected[0]


def validate(text, expected_sha):
    config = metadata(text, "RUNNER_CONFIG")
    summary = metadata(text, "RUNNER_SUMMARY")
    require(config["schema_version"] == "1", "unsupported frame schema version")
    require(bool(re.fullmatch(r"[0-9a-f]{64}", expected_sha)) and config["source_sha256"] == expected_sha,
            "source identity mismatch")
    require(summary["result"] == "ok" and re.search(r"(?:^|\n)RUNNER_OK\r?(?:\n|$)", text), "run not successful")
    numeric = ("frames", "payload_bytes", "timeout_ms", "planned", "slots", "period_ns", "consumer_delay_ns", "cursor_start")
    cfg = {name: number(config[name]) for name in numeric}
    require(1 <= cfg["planned"] <= 256 and cfg["frames"] == cfg["planned"], "invalid planned count")
    require(cfg["slots"] in (2, 4, 8, 16) and cfg["payload_bytes"] == 256, "invalid buffer configuration")
    require(100 <= cfg["timeout_ms"] <= 30000 and 1 <= cfg["period_ns"] <= 1_000_000_000 and
            cfg["consumer_delay_ns"] <= 1_000_000_000, "invalid timing configuration")
    stats = {key: number(summary[key]) for key in ("spawned", "reaped", "published", "ack", "epoch_ns", "planned", "dropped_full", "deadline_ns")}
    transport = config.get("transport", "shm")
    require(transport in ("shm", "pipe"), "unknown transport")
    expected_roles = {"sensor", "perception"}
    for key, role in (("controller_enabled", "controller"), ("background_enabled", "background")):
        flag = number(config.get(key, "0"), 1)
        if flag:
            expected_roles.add(role)
    require(stats["spawned"] == stats["reaped"] == len(expected_roles) and stats["planned"] == cfg["planned"], "invalid process/count summary")
    epoch, deadline = stats["epoch_ns"], stats["deadline_ns"]
    require(0 < epoch < deadline, "invalid time range")
    children = re.findall(r"RUNNER_CHILD ([^\r\n]+)", text)
    require(len(children) == len(expected_roles), "incorrect child count")
    roles, pids = set(), set()
    for line in children:
        child = dict(item.split("=", 1) for item in line.split())
        roles.add(child["role"]); pids.add(number(child["pid"]))
        require(child["reaped"] == "1" and child["exit"] == "0" and child["signal"] == "0", "child failed")
        require(0 < number(child["ready_ns"]) < epoch <= number(child["start_ns"]) < deadline, "child barrier timestamps invalid")
    require(roles == expected_roles and len(pids) == len(expected_roles) and 0 not in pids, "invalid child identity")
    blocks = re.findall(r"FRAME_CSV_V1_BEGIN\r?\n(.*?)FRAME_CSV_V1_END", text, re.S)
    require(len(blocks) == 1, "expected exactly one complete frame CSV")
    table = list(csv.reader(io.StringIO(blocks[0]), strict=True))
    require(table and tuple(table[0]) == HEADER, "frame CSV header mismatch")
    rows = table[1:]
    require(len(rows) == cfg["planned"], "missing or extra frame rows")
    consumed, dropped = 0, 0
    previous_finish = 0
    for seq, row in enumerate(rows):
        require(len(row) == len(HEADER), "invalid frame width")
        f = dict(zip(HEADER, row))
        require(number(f["frame_seq"]) == seq, "frame sequence missing/duplicated/reordered")
        release, sample = number(f["release_ns"]), number(f["sample_ns"])
        require(release == epoch + seq * cfg["period_ns"] and release <= sample < deadline, "invalid sampling grid")
        require(number(f["payload_bytes"]) == cfg["payload_bytes"], "payload size mismatch")
        if f["status"] == "dropped":
            require(f["drop_reason"] == "full" and all(f[key] == "NA" for key in
                    ("publish_ns", "consume_start_ns", "consume_finish_ns", "crc32")), "invalid dropped-frame NA/reason")
            dropped += 1
        else:
            require(f["status"] == "consumed" and f["drop_reason"] == "NA", "unknown frame outcome")
            published, start, finish = (number(f[key]) for key in ("publish_ns", "consume_start_ns", "consume_finish_ns"))
            require(sample <= published <= start <= finish < deadline, "invalid consumption order")
            require(start >= previous_finish and finish - start >= cfg["consumer_delay_ns"],
                    "overlapping consumption or incomplete processing delay")
            previous_finish = finish
            payload = bytes(((seq * 17 + i * 29) ^ (i >> 2)) & 255 for i in range(cfg["payload_bytes"]))
            require(number(f["crc32"], (1 << 32) - 1) == zlib.crc32(payload), "frame CRC mismatch")
            consumed += 1
    require(consumed > 0 and consumed == stats["published"] == stats["ack"] and
            dropped == stats["dropped_full"] and consumed + dropped == cfg["planned"], "frame accounting mismatch")
    require(summary.get("transport", "shm") == transport, "transport summary mismatch")
    copy_stats = {key: number(summary.get(key, "0")) for key in
                  ("pipe_write_bytes", "pipe_read_bytes", "copied_payload_bytes")}
    expected_bytes = consumed * 272 if transport == "pipe" else 0
    require(copy_stats["pipe_write_bytes"] == copy_stats["pipe_read_bytes"] == expected_bytes and
            copy_stats["copied_payload_bytes"] == (consumed * cfg["payload_bytes"] * 2 if transport == "pipe" else 0),
            "copy accounting mismatch")
    background = None
    if "background" in expected_roles:
        bgcfg = metadata(text, "BACKGROUND_CONFIG"); bgsum = metadata(text, "BACKGROUND_SUMMARY")
        require(bgcfg["source_sha256"] == expected_sha and bgsum["result"] == "ok", "background identity/failure")
        memory = number(bgcfg["memory_bytes"]); work = number(bgcfg["work_ns"])
        period = number(bgcfg["period_ns"]); limit = number(bgcfg["cycles_limit"])
        cycles = number(bgsum["cycles"]); partial = number(bgsum["partial_cycles"], 1)
        total = number(bgsum["cpu_total_ns"])
        require(memory <= 33554432 and number(bgcfg["memory_cap_bytes"]) == 33554432 and
                number(bgsum["memory_bytes"]) == memory and 0 < work <= min(period, 10000000) and
                period <= 1000000000 and 0 < limit <= 1000 and cycles + partial <= limit and
                total >= cycles * work and bgsum["stop_requested"] in ("0", "1"), "background bounds mismatch")
        background = {"memory_bytes": memory, "work_ns": work, "period_ns": period,
                      "cycles_limit": limit, "cycles": cycles, "partial_cycles": partial,
                      "cpu_total_ns": total, "stop_requested": int(bgsum["stop_requested"])}
    manifest = {"schema_version": 1, "kind": "sensor-frames", "clock_domain": "CLOCK_MONOTONIC",
                "time_unit": "ns", "source_sha256": expected_sha, **cfg,
                "epoch_ns": epoch, "deadline_ns": deadline, "published": consumed,
                "consumed": consumed, "dropped_full": dropped,
                "drop_denominator": cfg["planned"], "crc_algorithm": "CRC-32/ISO-HDLC",
                "transport": transport, **copy_stats, "background": background,
                "controller_enabled": "controller" in expected_roles}
    return rows, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--case")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--environment", required=True)
    parser.add_argument("--expected-source-sha", required=True)
    args = parser.parse_args()
    try:
        require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.run_id)), "invalid run id")
        raw = args.log.read_bytes()
        rows, manifest = validate(select_case(raw.decode("utf-8"), args.case), args.expected_source_sha)
        manifest.update(run_id=args.run_id, environment=args.environment,
                        raw_log_sha256=hashlib.sha256(raw).hexdigest())
        args.out.mkdir(parents=True, exist_ok=False)
        csv_text = io.StringIO(newline="")
        writer = csv.writer(csv_text, lineterminator="\n"); writer.writerow(HEADER); writer.writerows(rows)
        data = csv_text.getvalue().encode("utf-8")
        (args.out / "frames.csv").write_bytes(data)
        manifest["frames_csv_sha256"] = hashlib.sha256(data).hexdigest()
        (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        print("CSV_V1_EXPORTED " + str(args.out))
        return 0
    except (ValueError, KeyError, OSError, UnicodeError, csv.Error) as error:
        print("csv-v1: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
