#!/usr/bin/env python3
"""analyze.py（owner: xmj）——实验数据分位数/违约率/AoI 统计。

用法:
  python3 tools/analyze/analyze.py <exp-dir>            # 汇总 run-exp.sh 产出
  python3 tools/analyze/analyze.py --csv <file.csv>     # 分析负载 CSV（release/start/finish）

输出: 每组数据的 P50/P95/P99、均值、违约率（超 deadline 比例）、AoI 统计。

CSV 列格式（lcr 冻结，方案 §10.2）:
  release_ns,start_ns,finish_ns[,period_ns,deadline_ns,...]
"""

import argparse
import csv
import os
import sys


def quantile(sorted_values, q):
    """线性插值分位数。"""
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = pos - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def stats_block(name, values, deadline_ns=None):
    if not values:
        print(f"  {name}: (no data)")
        return
    s = sorted(values)
    mean = sum(s) / len(s)
    print(f"  {name}: n={len(s)}")
    print(f"    P50  = {quantile(s, 0.50):.0f} ns")
    print(f"    P95  = {quantile(s, 0.95):.0f} ns")
    print(f"    P99  = {quantile(s, 0.99):.0f} ns")
    print(f"    mean = {mean:.0f} ns  min={s[0]}  max={s[-1]}")
    if deadline_ns:
        violations = sum(1 for v in values if v > deadline_ns)
        rate = violations / len(values) * 100
        print(f"    deadline={deadline_ns} ns  violations={violations} "
              f"({rate:.2f}%)")


def analyze_workload_csv(path):
    """负载 CSV：start-to-finish 时延 + 违约率 + AoI（finish -> 下一次 release）。"""
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                rows.append({k: int(v) for k, v in row.items() if v})
            except (ValueError, TypeError):
                continue
    if not rows:
        print(f"no numeric rows in {path}")
        return

    exec_times = [r["finish_ns"] - r["start_ns"]
                  for r in rows if "finish_ns" in r and "start_ns" in r]
    response = [r["finish_ns"] - r["release_ns"]
                for r in rows if "finish_ns" in r and "release_ns" in r]
    deadline = next((r["deadline_ns"] for r in rows if "deadline_ns" in r),
                    None)

    print(f"== {os.path.basename(path)} ==")
    stats_block("exec (start->finish)", exec_times)
    stats_block("response (release->finish)", response, deadline)

    # AoI：接收时刻(finish)与最新 release 的差（单流近似）。
    aoi = []
    for i in range(1, len(rows)):
        cur = rows[i]
        prev = rows[i - 1]
        if "finish_ns" in cur and "release_ns" in prev:
            aoi.append(cur["finish_ns"] - prev["release_ns"])
    stats_block("AoI (approx, single stream)", aoi)


def analyze_exp_dir(path):
    """run-exp.sh 产出目录：汇总 PASS 率与耗时分布。"""
    summary = os.path.join(path, "summary.txt")
    if not os.path.exists(summary):
        print(f"no summary.txt in {path}")
        return
    wall = []
    passes = 0
    total = 0
    with open(summary) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 3 and parts[0] != "run":
                total += 1
                wall.append(int(parts[2]))
                if parts[1] == "PASS":
                    passes += 1
    print(f"== exp {path} ==")
    print(f"  runs={total} passes={passes} pass_rate="
          f"{(passes / total * 100 if total else 0):.1f}%")
    stats_block("wall_seconds per run", wall)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="exp dir or CSV file")
    parser.add_argument("--csv", action="store_true",
                        help="treat target as a workload CSV")
    args = parser.parse_args()

    if args.csv or args.target.endswith(".csv"):
        analyze_workload_csv(args.target)
    elif os.path.isdir(args.target):
        analyze_exp_dir(args.target)
    else:
        print(f"target not found: {args.target}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
