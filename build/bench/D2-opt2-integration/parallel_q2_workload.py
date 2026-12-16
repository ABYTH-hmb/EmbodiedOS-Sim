#!/usr/bin/env python3
"""Exp-D: Mixed-Criticality Concurrency Interference & Kernel Scheduling/Buffer/Accel Benchmark."""

from __future__ import annotations

import argparse
import uuid
import concurrent.futures
import glob
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common
from exp_d_metrics import mixed_rates


WORKLOAD_MIX = [
    {
        "label": "navigation.PlanRoute",
        "role": "navigation",
        "task_name": "PlanRoute",
        "budget_ms": 1000.0,
        "input": {
            "target": {"target_ref": "source-work-pose", "pose": common.work_pose(0.0, 0.5)},
            "navigation_purpose": "approach_grasp",
            "maximum_speed_mps": 0.15,
            "minimum_clearance_m": 0.05,
        },
    },
    {
        "label": "object_perception.LocateObject",
        "role": "object_perception",
        "task_name": "LocateObject",
        "budget_ms": 1000.0,
        "input": {
            "object_ref": "tote-large-smoke",
            "extent_hint_m": [0.6, 0.4, 0.34],
            "category_hint": "tote",
            "minimum_confidence": 0.5,
        },
    },
    {
        "label": "robot_state.GetRobotState",
        "role": "robot_state",
        "task_name": "GetRobotState",
        "budget_ms": 500.0,
        "input": {},
    },
]


def run_concurrent_round(
    client: common.SemanticClient,
    concurrency: int,
    iters: int,
    via: str,
    load_tag: str,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    latencies: List[float] = []
    deadline_misses = 0
    total_calls = 0

    def _one_call(item_idx: int) -> Dict[str, Any]:
        spec = WORKLOAD_MIX[item_idx % len(WORKLOAD_MIX)]
        res = {}
        invocation="d-fg-"+uuid.uuid4().hex
        data=dict(spec["input"],invocation_id=invocation)
        t0 = time.monotonic()
        try:
            if via == "direct":
                res = client.run_ability_direct(spec["role"], spec["task_name"], data, timeout=client.ability_timeout)
            else:
                res = client.run_ability_debug(spec["role"], spec["task_name"], spec["input"], timeout=client.ability_timeout)
            elapsed_ms = float(res["elapsed_s"]) * 1000.0
            ok = res["status"] in ("succeeded", "completed")
            err = "" if ok else str(res.get("status"))
        except Exception as exc:
            elapsed_ms = (time.monotonic() - t0) * 1000.0
            ok = False
            err = type(exc).__name__
        body=res.get("payload") or {}
        actual=body.get("execution",body)
        missed = (not ok) or (elapsed_ms > spec["budget_ms"])
        return {
            "label": spec["label"],
            "task_id": res.get("task_id"),
            "invocation": invocation,
            "observed_invocation": actual.get("invocation_id"),
            "business_status": actual.get("status"),
            "business_error": actual.get("error_code"),
            "response_fields": sorted(actual.keys()) if actual.get("invocation_id")!=invocation else [],
            "terminal": res.get("status"),
            "budget_ms": spec["budget_ms"],
            "elapsed_ms": elapsed_ms,
            "ok": ok,
            "deadline_miss": missed,
            "error": err,
        }

    for r in range(1, iters + 1):
        round_ok = 0
        round_errs: List[str] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            futs = [pool.submit(_one_call, j) for j in range(concurrency)]
            for f in futs:
                rec = f.result()
                rec["round"] = r
                rec["load"] = load_tag
                rows.append(rec)
                total_calls += 1
                if rec["ok"]:
                    latencies.append(rec["elapsed_ms"])
                    round_ok += 1
                elif rec["error"]:
                    round_errs.append(f"{rec['label']}:{rec['error'][:80]}")
                if rec["deadline_miss"]:
                    deadline_misses += 1
        print(
            f"  [Exp-D {load_tag}] round={r}/{iters} ok={round_ok}/{concurrency} errors={round_errs}",
            flush=True,
        )

        if round_ok!=concurrency:
            break
    return {
        "load": load_tag,
        "via": via,
        "concurrency": concurrency,
        "iters": iters,
        "total_calls": total_calls,
        "ok_calls": sum(1 for r in rows if r["ok"]),
        "deadline_misses": deadline_misses,
        **mixed_rates(total_calls, deadline_misses),
        "t_ability_ms": common.summarize_series(latencies),
        "samples": rows,
    }


def parse_bench_lines(log_text: str) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for line in log_text.splitlines():
        s = line.strip()
        if "_BENCH" in s and "group=" in s:
            m_group = re.search(r"group=([^\s]+)", s)
            kv: Dict[str, Any] = {"kind": "bench", "group": m_group.group(1) if m_group else "unknown", "raw": s}
            for k, v in re.findall(r"([A-Za-z0-9_.-]+)=([^\s]+)", s):
                if k == "group":
                    continue
                if re.fullmatch(r"-?\d+", v):
                    kv[k] = int(v)
                elif re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                    kv[k] = float(v)
                else:
                    kv[k] = v
            records.append(kv)
        elif s.startswith("EMB_COUNTER "):
            parts = s.split()
            if len(parts) >= 4:
                val: Any = int(parts[3]) if re.fullmatch(r"-?\d+", parts[3]) else parts[3]
                records.append({"kind": "emb_counter", "domain": parts[1], "metric": parts[2], "value": val, "raw": s})
        elif s.startswith(("RUNNER_SUMMARY ", "AB_SUITE_DONE ")):
            tag = s.split()[0].lower()
            kv = {"kind": tag, "raw": s}
            for k, v in re.findall(r"([A-Za-z0-9_.-]+)=([^\s]+)", s):
                if re.fullmatch(r"-?\d+", v):
                    kv[k] = int(v)
                elif re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                    kv[k] = float(v)
                else:
                    kv[k] = v
            records.append(kv)
    return records


def run_kernel_innovations(kernel_source: str, root: Path) -> Dict[str, Any]:
    cases = ("embodied-sched", "embodied-buffer", "embodied-accel", "embodied-ab-1cpu")
    if kernel_source == "run":
        cmd = ["bash", str(root / "scripts" / "run-tests.sh"), "innovations"]
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=3600)
        summary_path = None
        for line in (proc.stdout + "\n" + proc.stderr).splitlines():
            if "汇总:" in line:
                summary_path = line.split("汇总:", 1)[1].strip()
        log_dirs = sorted(glob.glob(str(root / "build" / "logs" / "tests-*")), reverse=True)
        chosen_dir = Path(summary_path).parent if summary_path else (Path(log_dirs[0]) if log_dirs else None)
        bench_rows: List[Dict[str, Any]] = []
        case_status: Dict[str, Any] = {}
        if chosen_dir and chosen_dir.is_dir():
            for c in ("embodied-sched", "embodied-buffer", "embodied-accel"):
                lf = chosen_dir / f"qemu_system_{c}.log"
                if lf.is_file():
                    txt = lf.read_text(encoding="utf-8", errors="replace")
                    parsed = parse_bench_lines(txt)
                    bench_rows.extend(parsed)
                    case_status[c] = {"log": str(lf), "bench_count": len(parsed), "passed": ("PASS" in txt or proc.returncode == 0)}
        return {
            "source": "fresh_run",
            "returncode": proc.returncode,
            "log_dir": str(chosen_dir) if chosen_dir else "",
            "cases": case_status,
            "bench_records": bench_rows,
        }

    # kernel_source == "existing"
    log_dirs = sorted(glob.glob(str(root / "build" / "logs" / "tests-*")), reverse=True)
    case_status = {}
    bench_rows = []
    for c in cases:
        found = None
        names = (f"qemu_system_{c}.log", f"{c}.log")
        for ld in log_dirs:
            for nm in names:
                cand = Path(ld) / nm
                if cand.is_file():
                    txt = cand.read_text(encoding="utf-8", errors="replace")
                    if any(tok in txt for tok in ("_BENCH", "EMB_COUNTER", "AB_SUITE_DONE", "STARRY_SYSTEM_TEST_PASSED")):
                        found = (cand, txt)
                        break
            if found:
                break
        if found:
            cand, txt = found
            parsed = parse_bench_lines(txt)
            bench_rows.extend(parsed)
            pass_line = [ln for ln in txt.splitlines() if ln.startswith(("PASS", "FAIL", "SKIP", "STARRY_SYSTEM_TEST_PASSED"))]
            case_status[c] = {
                "log": str(cand),
                "bench_count": len(parsed),
                "tail_verdict": pass_line[-1] if pass_line else "",
            }
        else:
            case_status[c] = {"log": "", "bench_count": 0, "tail_verdict": "not_found"}
    return {
        "source": "existing_qemu_logs",
        "cases": case_status,
        "bench_records": bench_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-D: Mixed-Criticality Concurrency & Kernel Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--mode", choices=("platform", "kernel", "all"), default="platform")
    parser.add_argument("--kernel-source", choices=("existing", "run"), default="existing")
    parser.add_argument("--via", choices=("auto", "direct", "pilot"), default="auto")
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--iters", type=int, default=6)
    parser.add_argument("--load", choices=("idle", "s4", "both"), default="both")
    parser.add_argument("--cpu-workers", type=int, default=4)
    parser.add_argument("--mem-burst-mb", type=int, default=256)
    parser.add_argument("--studio-pollers", type=int, default=2)
    args = parser.parse_args()

    effective_via = ("pilot" if args.target == "starry" else "direct") if args.via == "auto" else args.via
    out_dir = common.make_out_dir(args, "exp_d")
    platform_results: Dict[str, Any] = {}
    comparisons: Dict[str, Any] = {}
    kernel_results: Any = None

    if args.mode in ("platform", "all"):
        pw = common.resolve_password(args)
        client = common.make_client(args, pw)
        client.ensure_ready()
        loads = ["idle", "s4"] if args.load == "both" else [args.load]
        for load_tag in loads:
            interf = None
            if load_tag == "s4":
                interf = common.InterferenceManager(
                    cpu_workers=args.cpu_workers,
                    mem_burst_mb=args.mem_burst_mb,
                    studio_pollers=args.studio_pollers,
                    studio_url=args.studio_url,
                    token=client.token,
                    project_id=client.resolve_project(),
                )
                interf.start()
                time.sleep(0.5)
            try:
                print(f"[Exp-D] Concurrent platform workload ({effective_via}, c={args.concurrency}, iters={args.iters}) load={load_tag}...")
                platform_results[load_tag] = run_concurrent_round(
                    client, args.concurrency, args.iters, effective_via, load_tag
                )
            finally:
                if interf is not None:
                    interf.stop()

        if "idle" in platform_results and "s4" in platform_results:
            ti = platform_results["idle"]["t_ability_ms"]
            ts = platform_results["s4"]["t_ability_ms"]
            comparisons["t_ability_p99_dr"] = common.degradation_ratio(ts.get("p99"), ti.get("p99"))
            comparisons["t_ability_p50_dr"] = common.degradation_ratio(ts.get("p50"), ti.get("p50"))
            for load in ("idle", "s4"):
                comparisons["mixed_call_hit_rate_" + load] = platform_results[load]["mixed_call_hit_rate"]

    if args.mode in ("kernel", "all"):
        print(f"[Exp-D] Gathering StarryOS kernel innovations metrics (source={args.kernel_source})...")
        kernel_results = run_kernel_innovations(args.kernel_source, common.repo_root())

    payload = {
        "experiment": "Exp-D",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {
            "mode": args.mode,
            "kernel_source": args.kernel_source,
            "via": effective_via,
            "concurrency": args.concurrency,
            "iters": args.iters,
            "load": args.load,
        },
        "platform": platform_results,
        "comparisons": comparisons,
        "kernel": kernel_results,
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-D] Saved {out_file}")
    for lt, res in platform_results.items():
        st = res["t_ability_ms"]
        p50_s = f"{st['p50']:.1f}ms" if st.get("p50") is not None else "N/A"
        p99_s = f"{st['p99']:.1f}ms" if st.get("p99") is not None else "N/A"
        rate = res["mixed_call_hit_rate"]
        hit = f"{rate:.1%}" if rate is not None else "N/A"
        print(f"  Platform[{lt}] ok={res['ok_calls']}/{res['total_calls']} mixed_call_hit_rate={hit} p50={p50_s} p99={p99_s}")
    if kernel_results:
        print(f"  Kernel[{kernel_results['source']}] records={len(kernel_results.get('bench_records') or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
