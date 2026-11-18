#!/usr/bin/env python3
"""EmbodiedOS 实验数据分析工具（owner: xmj；GUIDE 第 3 部分步骤 2）

输入：run-exp.sh 产出的实验目录
    artifacts/embodied/<exp-id>/
        raw/run-<G>-<NN>.csv    列: release_ns,start_ns,finish_ns,exec_ns,
                                job_seq,task_class,mode,drop_flag
        raw/run-<G>-<NN>.meta   可选: executed/skipped/late/planned 计数
        raw/run-<G>-<NN>.status 可选: success/timeout/invalid

输出（写回实验目录）:
    summary.csv   每 run 一行 + 每组聚合行
    report.md     人读汇总表
    figures/      可选（--figures 且安装了 matplotlib）：响应时间 CDF

指标口径（方案 §14.2，报告引用时以本注释为准）:
    J  = start_ns - release_ns                启动抖动
    R  = finish_ns - release_ns               响应时间
    违约 = finish_ns > release_ns + deadline_ns（需 --deadline-ns）
    未按期服务率 = (违约 job 数 + skipped) / planned
        planned 取 .meta 的 planned；缺 .meta 时用样本数且 skipped 记 0（如实标注）。
    分位数：线性插值法（同 numpy.percentile 默认），样本数一并输出；
    实测最大值只写"本次观测最大值"，不是 WCET。

用法:
    python3 tools/analyze/analyze.py artifacts/embodied/<exp-id> [--deadline-ns 10000000] [--figures]
"""
import argparse
import csv
import glob
import math
import os
import re
import sys

REQUIRED_COLS = ("release_ns", "start_ns", "finish_ns")


def percentile(sorted_vals, p):
    """线性插值分位数：p∈[0,100]，与 numpy.percentile 默认一致。"""
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * (p / 100.0)
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return float(sorted_vals[int(k)])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo))


def stats(vals):
    if not vals:
        return {}
    s = sorted(vals)
    return {
        "n": len(s),
        "p50": percentile(s, 50),
        "p95": percentile(s, 95),
        "p99": percentile(s, 99),
        "p999": percentile(s, 99.9),
        "max": float(s[-1]),
        "mean": sum(s) / len(s),
    }


def fmt(v):
    return "" if v is None else (f"{v:.0f}" if isinstance(v, float) and v == int(v) else f"{v:.1f}")


def load_run(csv_path):
    rows = []
    with open(csv_path, newline="") as f:
        for rec in csv.DictReader(f):
            try:
                rel, st, fin = (int(rec["release_ns"]), int(rec["start_ns"]), int(rec["finish_ns"]))
            except (KeyError, TypeError, ValueError):
                continue  # 脏行不计入，数量差异会体现在 n 与 planned 的对照里
            ex = int(rec.get("exec_ns") or 0)
            rows.append({"rel": rel, "st": st, "fin": fin, "ex": ex,
                         "cls": rec.get("task_class", ""), "drop": rec.get("drop_flag", "")})
    return rows


def load_kv(path):
    kv = {}
    if os.path.exists(path):
        for m in re.finditer(r"(\w+)=(\d+)", open(path).read()):
            kv[m.group(1)] = int(m.group(2))
    return kv


def main():
    ap = argparse.ArgumentParser(description="EmbodiedOS 实验汇总分析")
    ap.add_argument("exp_dir", help="实验目录，如 artifacts/embodied/sched-smoke")
    ap.add_argument("--deadline-ns", type=int, default=None,
                    help="相对截止时间（纳秒）；缺省时不计算违约")
    ap.add_argument("--figures", action="store_true", help="输出 CDF 图（需 matplotlib）")
    args = ap.parse_args()

    runs = []
    for csv_path in sorted(glob.glob(os.path.join(args.exp_dir, "raw", "run-*.csv"))):
        m = re.search(r"run-([A-Za-z0-9]+)-(\d+)\.csv$", csv_path.replace("\\", "/"))
        if not m:
            continue
        group, idx = m.group(1), m.group(2)
        rid = f"{group}-{idx}"
        rows = load_run(csv_path)
        kv = load_kv(os.path.join(args.exp_dir, "raw", f"run-{rid}.meta"))
        status = "success"
        sp = os.path.join(args.exp_dir, "raw", f"run-{rid}.status")
        if os.path.exists(sp):
            status = open(sp).read().strip() or "success"

        J = [r["st"] - r["rel"] for r in rows]
        R = [r["fin"] - r["rel"] for r in rows]
        E = [r["ex"] for r in rows if r["ex"]]
        violations = 0
        if args.deadline_ns:
            violations = sum(1 for r in rows if r["fin"] > r["rel"] + args.deadline_ns)
        planned = kv.get("planned", len(rows))
        skipped = kv.get("skipped", 0)
        planned_reported = "planned" in kv

        runs.append({
            "id": rid, "group": group, "status": status,
            "samples": len(rows), "planned": planned, "planned_reported": planned_reported,
            "skipped": skipped, "violations": violations,
            "miss_rate": (violations + skipped) / planned if planned else None,
            "J": stats(J), "R": stats(R), "E": stats(E),
        })

    if not runs:
        print(f"未在 {args.exp_dir}/raw/ 找到 run-*.csv", file=sys.stderr)
        sys.exit(1)

    # 1) summary.csv：每 run 一行
    out_csv = os.path.join(args.exp_dir, "summary.csv")
    cols = ["run", "group", "status", "samples", "planned", "planned_source",
            "skipped", "violations", "miss_rate", "deadline_ns",
            "p50_R_ns", "p95_R_ns", "p99_R_ns", "max_R_ns",
            "p50_J_ns", "p95_J_ns", "p99_J_ns", "p50_exec_ns", "p99_exec_ns"]
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in runs:
            w.writerow([
                r["id"], r["group"], r["status"], r["samples"], r["planned"],
                "meta" if r["planned_reported"] else "samples",
                r["skipped"], r["violations"],
                f"{r['miss_rate']:.4f}" if r["miss_rate"] is not None else "",
                args.deadline_ns or "",
                fmt(r["R"].get("p50")), fmt(r["R"].get("p95")), fmt(r["R"].get("p99")), fmt(r["R"].get("max")),
                fmt(r["J"].get("p50")), fmt(r["J"].get("p95")), fmt(r["J"].get("p99")),
                fmt(r["E"].get("p50")), fmt(r["E"].get("p99")),
            ])
        # 每组聚合（只聚合 status=success 的 run，失败 run 单列不混入）
        groups = sorted({r["group"] for r in runs})
        for g in groups:
            ok = [r for r in runs if r["group"] == g and r["status"] == "success"]
            if not ok:
                continue
            agg = {
                "n_runs": len(ok), "runs_failed": len([r for r in runs if r["group"] == g]) - len(ok),
                "samples": sum(r["samples"] for r in ok),
                "violations": sum(r["violations"] for r in ok),
                "skipped": sum(r["skipped"] for r in ok),
                "planned": sum(r["planned"] for r in ok),
            }
            agg["miss_rate"] = (agg["violations"] + agg["skipped"]) / agg["planned"] if agg["planned"] else None
            # R 的跨 run 汇总取各 run p99 的中位数（避免把同 run 内强相关样本当独立重复）
            r99 = sorted(r["R"]["p99"] for r in ok if r["R"].get("p99") is not None)
            r50 = sorted(r["R"]["p50"] for r in ok if r["R"].get("p50") is not None)
            w.writerow([f"AGG-{g}", g, "aggregate", agg["samples"], agg["planned"], "meta" if ok[0]["planned_reported"] else "samples",
                        agg["skipped"], agg["violations"],
                        f"{agg['miss_rate']:.4f}" if agg["miss_rate"] is not None else "",
                        args.deadline_ns or "",
                        fmt(percentile(r50, 50)), "", fmt(percentile(r99, 50)), "",
                        "", "", "", "", ""])

    # 2) report.md：人读汇总
    lines = ["# 实验汇总 report", "",
             f"- 实验目录：`{args.exp_dir}`",
             f"- deadline_ns：{args.deadline_ns if args.deadline_ns else '未指定（未计算违约）'}",
             "- 分位数口径：线性插值；聚合行的 p50/p99_R 为各 run 分位数的中位数（run 是独立重复单位）",
             "- max 为本次观测最大值，不代表 WCET", ""]
    for g in groups:
        gr = [r for r in runs if r["group"] == g]
        lines += [f"## 组 {g}（{len(gr)} run，失败 {sum(1 for r in gr if r['status'] != 'success')}）", "",
                  "| run | status | samples | violations | skipped | miss_rate | p50_R | p95_R | p99_R |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in gr:
            mr = f"{r['miss_rate']:.4f}" if r["miss_rate"] is not None else "-"
            lines.append(
                f"| {r['id']} | {r['status']} | {r['samples']} | {r['violations']} | {r['skipped']} | "
                f"{mr} | {fmt(r['R'].get('p50'))} | {fmt(r['R'].get('p95'))} | {fmt(r['R'].get('p99'))} |")
        lines.append("")
    rep = os.path.join(args.exp_dir, "report.md")
    with open(rep, "w") as f:
        f.write("\n".join(lines))

    # 3) 可选 CDF 图
    if args.figures:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            figdir = os.path.join(args.exp_dir, "figures")
            os.makedirs(figdir, exist_ok=True)
            fig, ax = plt.subplots(figsize=(7, 4.5))
            for g in groups:
                vals = []
                for x in runs:
                    if x["group"] != g or x["status"] != "success":
                        continue
                    for row in load_run(os.path.join(args.exp_dir, "raw", f"run-{x['id']}.csv")):
                        vals.append(row["fin"] - row["rel"])
                vals.sort()
                if vals:
                    ax.plot(vals, [(i + 1) / len(vals) for i in range(len(vals))], label=f"group {g}")
            ax.set_xlabel("R = finish - release (ns)")
            ax.set_ylabel("CDF")
            ax.legend()
            ax.grid(alpha=0.3)
            fig.tight_layout()
            fig.savefig(os.path.join(figdir, "response_cdf.png"), dpi=150)
            plt.close(fig)
            lines.append(f"- 图表：figures/response_cdf.png")
            with open(rep, "a") as f:
                f.write("\n- 图表：figures/response_cdf.png\n")
        except ImportError:
            print("提示: 未安装 matplotlib，跳过图表（pip install matplotlib 后加 --figures）", file=sys.stderr)

    print(f"完成: {out_csv}\n      {rep}")


if __name__ == "__main__":
    main()
