#!/usr/bin/env python3
"""把 embodied-ab 用例日志切成 analyze.py 能吃的 raw/run-*.csv（lcr）。

用例 test-embodied-ab 在 guest 内为每个 (组, 轮次, 档位) 打印
    ===CSV-BEGIN=== <G>-<NN>-<phase>
    ... wl-runner / wl-controller 的 stdout（含 job CSV 与 CONTROLLER_SUMMARY）
    ===CSV-END===
    AB_RUN group=<G> run=<NN> phase=<phase> work_ns=... rc=<N>

本脚本按块切分：
    nominal  -> raw/run-<G>-<NN>.csv
    overload -> raw/run-<G>O-<NN>.csv
旁挂 .meta（planned/executed/skipped/late/work_ns 由 CONTROLLER_* 行抽取）与
.status（rc==0 -> success，否则 failed:rc）。组名 token 只用字母数字，
满足 analyze.py 的 run-([A-Za-z0-9]+)-(\\d+).csv 正则。

用法:
    python3 tools/analyze/split_ab.py <case-log> <out-dir>
"""
import pathlib
import re
import sys

HEADER = "release_ns,start_ns,finish_ns,exec_ns,job_seq,task_class,mode,drop_flag"
BEGIN = re.compile(r"^===CSV-BEGIN=== (\S+)$")
ROW = re.compile(r"^\d+(?:,[^,]+)+$")
AB_RUN = re.compile(r"^AB_RUN group=(\S+) run=(\d+) phase=(\S+) work_ns=(\d+) rc=(-?\d+)$")
SUMMARY = re.compile(r"^CONTROLLER_SUMMARY (.*)$")
CONFIG = re.compile(r"^CONTROLLER_CONFIG (.*)$")


def kv(line):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)}


def main() -> int:
    argv = [a for a in sys.argv[1:]]
    run_offset = 0
    if "--run-offset" in argv:
        i = argv.index("--run-offset")
        run_offset = int(argv[i + 1])
        del argv[i : i + 2]
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    log_path, out_dir = pathlib.Path(argv[0]), pathlib.Path(argv[1])
    raw = out_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    text = log_path.read_text(errors="replace")
    blocks = {}
    tag = None
    rows = []
    meta = {}
    in_frame = False
    for line in text.splitlines():
        line = line.replace("\x00", "")
        # 帧级 CSV（FRAME_CSV_V1_*）的行也以数字开头，但它的列语义是
        # frame_seq/release/sample/publish/... 与 job CSV 不同，必须整块跳过，
        # 否则会被当成 job 行混进 raw CSV（表现为 violations 恰好等于帧数）。
        if line.startswith("FRAME_CSV_V1_BEGIN"):
            in_frame = True
            continue
        if line.startswith("FRAME_CSV_V1_END"):
            in_frame = False
            continue
        if in_frame:
            continue
        m = BEGIN.match(line)
        if m:
            tag, rows, meta = m.group(1), [], {}
            continue
        if line.strip() == "===CSV-END===":
            if tag is not None:
                blocks[tag] = (rows, meta)
            tag, rows, meta = None, [], {}
            continue
        if tag is None:
            continue
        if ROW.match(line):
            rows.append(line)
        elif SUMMARY.match(line):
            meta.update(kv(line))
        elif CONFIG.match(line):
            meta.update(kv(line))

    rc = {}
    for line in text.splitlines():
        m = AB_RUN.match(line.replace("\x00", ""))
        if m:
            rc[f"{m.group(1)}-{int(m.group(2)):02d}-{m.group(3)}"] = int(m.group(5))

    written = 0
    for tag, (rows, meta) in sorted(blocks.items()):
        parts = tag.rsplit("-", 2)
        if len(parts) != 3:
            print(f"skip malformed tag {tag}", file=sys.stderr)
            continue
        group, run_no, phase = parts
        suffix = "" if phase == "nominal" else "O"
        index = int(run_no) + run_offset
        stem = f"run-{group}{suffix}-{index:02d}"
        with open(raw / f"{stem}.csv", "w") as f:
            f.write(HEADER + "\n")
            for row in rows:
                f.write(row + "\n")
        planned = meta.get("planned", len(rows))
        skipped = meta.get("skipped", 0)
        with open(raw / f"{stem}.meta", "w") as f:
            f.write(
                f"planned={planned} executed={meta.get('executed', len(rows))} "
                f"skipped={skipped} late={meta.get('late', 0)} "
                f"work_ns={meta.get('work_ns', 0)} jobs={len(rows)}\n"
            )
        code = rc.get(tag)
        with open(raw / f"{stem}.status", "w") as f:
            f.write("success" if code == 0 else f"failed:rc={code}")
        written += 1

    print(f"blocks={len(blocks)} written={written} out={raw}")
    if written == 0:
        print("no CSV blocks found - did the case run?", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
