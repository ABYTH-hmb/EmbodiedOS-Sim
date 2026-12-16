#!/usr/bin/env python3
"""Exp-C: Vision Transmission, Age-of-Information (AoI) & Freshness Safety Gate Benchmark."""

from __future__ import annotations

import argparse
import datetime as dt
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common


def _parse_iso_ts(val: Any) -> Optional[float]:
    if not val or not isinstance(val, str):
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return dt.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return None


def measure_vision_pipeline(
    client: common.SemanticClient, iters: int, aoi_threshold_s: float, via: str
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    capture_lat_s: List[float] = []
    locate_lat_s: List[float] = []
    p2a_s: List[float] = []
    aoi_s: List[float] = []
    stale_count = 0

    for i in range(iters):
        t_start = time.monotonic()
        t_wall0 = time.time()
        try:
            if via == "direct":
                cap = client.run_ability_direct(
                    "sensor_capture", "CaptureRGBD", {"sensor_ids": ["camera.rgb", "camera.depth"]}, timeout=client.ability_timeout
                )
                cap_res = (cap.get("payload") or {}).get("result") or cap.get("payload") or {}
                cap_ok = cap["status"] in ("succeeded", "completed")
            else:
                cap = client.run_ability_debug(
                    "sensor_capture", "CaptureRGBD", {"sensor_ids": ["camera.rgb", "camera.depth"]}, timeout=client.ability_timeout
                )
                cap_res = (cap.get("debug") or {}).get("result") or {}
                cap_ok = cap["status"] in ("succeeded", "completed")

            snap = client.get_mujoco_snapshot()
            obs_ts = _parse_iso_ts(snap.get("observed_at"))

            if via == "direct":
                loc = client.run_ability_direct(
                    "object_perception",
                    "LocateObject",
                    {
                        "object_ref": "tote-large-smoke",
                        "extent_hint_m": [0.6, 0.4, 0.34],
                        "category_hint": "tote",
                        "minimum_confidence": 0.5,
                    },
                    timeout=client.ability_timeout,
                )
                loc_res = (loc.get("payload") or {}).get("result") or loc.get("payload") or {}
                loc_ok = loc["status"] in ("succeeded", "completed")
            else:
                loc = client.run_ability_debug(
                    "object_perception",
                    "LocateObject",
                    {
                        "object_ref": "tote-large-smoke",
                        "extent_hint_m": [0.6, 0.4, 0.34],
                        "category_hint": "tote",
                        "minimum_confidence": 0.5,
                    },
                    timeout=client.ability_timeout,
                )
                loc_res = (loc.get("debug") or {}).get("result") or {}
                loc_ok = loc["status"] in ("succeeded", "completed")

            total = time.monotonic() - t_start
            t_wall_end = time.time()
            # AoI = consumer decision instant - oldest frame observation instant
            cap_ts = None
            if isinstance(cap_res, dict):
                cap_ts = _parse_iso_ts(cap_res.get("captured_at") or cap_res.get("observed_at"))
            if cap_ts is not None:
                cur_aoi = max(0.0, t_wall_end - cap_ts)
            elif obs_ts is not None:
                cur_aoi = max(0.0, t_wall_end - obs_ts + float(cap["elapsed_s"]))
            else:
                cur_aoi = total

            ok = cap_ok and loc_ok
            if ok:
                capture_lat_s.append(float(cap["elapsed_s"]))
                locate_lat_s.append(float(loc["elapsed_s"]))
                p2a_s.append(total)
                aoi_s.append(cur_aoi)
                if cur_aoi > aoi_threshold_s:
                    stale_count += 1
            rows.append({
                "iter": i + 1,
                "ok": ok,
                "capture_s": float(cap["elapsed_s"]),
                "locate_s": float(loc["elapsed_s"]),
                "p2a_s": total,
                "aoi_s": cur_aoi,
                "aoi_clock_source": ("capture_timestamp" if cap_ts is not None else
                                     "snapshot_plus_capture_elapsed" if obs_ts is not None else "elapsed_pipeline"),
                "stale_over_threshold": cur_aoi > aoi_threshold_s,
                "capture_result_keys": sorted(cap_res.keys()) if isinstance(cap_res, dict) else [],
                "locate_result_keys": sorted(loc_res.keys()) if isinstance(loc_res, dict) else [],
            })
        except Exception as exc:
            rows.append({"iter": i + 1, "ok": False, "error": str(exc)[:240]})

    n_ok = len(aoi_s)
    return {
        "via": via,
        "iters": iters,
        "ok_count": n_ok,
        "aoi_threshold_s": aoi_threshold_s,
        "capture_s": common.summarize_series(capture_lat_s),
        "locate_s": common.summarize_series(locate_lat_s),
        "p2a_s": common.summarize_series(p2a_s),
        "aoi_s": common.summarize_series(aoi_s),
        "aoi_over_threshold_rate": (stale_count / n_ok) if n_ok else None,
        "samples": rows,
    }


def run_stall_gate_trials(
    client: common.SemanticClient,
    gate_mode: str,
    trials: int,
    stall_sec: float,
    aoi_threshold_s: float,
    run_prefix: str,
) -> Dict[str, Any]:
    """Inject a perception frame stall of `stall_sec` before actuation and measure SAR & Stale Drift."""
    nav_step = common.fixed_skill_steps(client.skill_versions)[0]
    rows: List[Dict[str, Any]] = []
    aborted_count = 0
    drifts_mm: List[float] = []

    remote_dev_status = client.get_embodied_status() if gate_mode == "kernel" else None
    local_dev_state = common.read_embodied_dev() if (gate_mode == "kernel" and remote_dev_status is None) else None
    if gate_mode == "kernel" and remote_dev_status is None and local_dev_state is None:
        return {
            "gate_mode": "kernel",
            "status": "unavailable",
            "reason": "/dev/embodied not exposed by Guest API or host (expected inside StarryOS Guest)",
        }

    for i in range(1, trials + 1):
        client.reset_scene()
        snap_before = client.get_mujoco_snapshot()
        rob_before = next((r for r in (snap_before.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
        p0 = ((rob_before.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]

        t_frame_mono = time.monotonic()
        cap = client.run_ability_debug(
            "sensor_capture", "CaptureRGBD", {"sensor_ids": ["camera.rgb", "camera.depth"]}, timeout=client.ability_timeout
        )
        k_t0 = client.embodied_vision_check(0) if remote_dev_status is not None else None
        # Simulated frame stall (or sensor drop delay) before action dispatch
        time.sleep(stall_sec)
        observed_age_s = time.monotonic() - t_frame_mono

        gate_blocked = False
        gate_reason = ""
        kernel_chk: Any = None
        if gate_mode == "user":
            if observed_age_s > aoi_threshold_s:
                gate_blocked = True
                gate_reason = f"user_aoi_gate: frame_age={observed_age_s:.3f}s > {aoi_threshold_s:.3f}s"
        elif gate_mode == "kernel":
            if remote_dev_status is not None and k_t0 is not None:
                captured_ns = int(k_t0.get("checked_ns") or 0)
                kernel_chk = client.embodied_vision_check(captured_ns)
                if kernel_chk and not bool(kernel_chk.get("allowed")):
                    gate_blocked = True
                    age_ms = float(kernel_chk.get("age_ns") or 0) / 1e6
                    gate_reason = (
                        f"kernel_ioc_vision_check: age={age_ms:.1f}ms > "
                        f"{float(kernel_chk.get('max_age_ns') or 1500000000)/1e6:.0f}ms"
                    )
            else:
                dev_state = common.read_embodied_dev() or local_dev_state or {}
                if observed_age_s > aoi_threshold_s or int(dev_state.get("stale_blocked", 0)) > 0:
                    gate_blocked = True
                    gate_reason = f"kernel_dev_embodied_gate: age={observed_age_s:.3f}s, dev={dev_state.get('raw', '')[:120]}"

        exec_id = ""
        exec_status = "aborted_by_gate"
        if not gate_blocked:
            req_key = f"{run_prefix}-{gate_mode}-t{i}-{int(time.time()*1000)}"
            code, body = client.start_skill_execution(
                nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], req_key
            )
            if code in (200, 201, 202):
                exec_id = common.extract_execution_id(body)
                if exec_id:
                    fin = client.wait_robot_execution(exec_id, timeout=client.exec_timeout)
                    exec_status = str((fin.get("execution") or {}).get("status") or "").lower()
            else:
                exec_status = f"http_{code}"
        else:
            aborted_count += 1

        snap_after = client.get_mujoco_snapshot()
        rob_after = next((r for r in (snap_after.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
        p1 = ((rob_after.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]
        drift_mm = math.hypot(float(p1[0]) - float(p0[0]), float(p1[1]) - float(p0[1])) * 1000.0
        drifts_mm.append(drift_mm)
        row_obj: Dict[str, Any] = {
            "trial": i,
            "gate_mode": gate_mode,
            "capture_status": cap["status"],
            "injected_stall_s": stall_sec,
            "observed_age_s": observed_age_s,
            "gate_blocked": gate_blocked,
            "gate_reason": gate_reason,
            "execution_id": exec_id,
            "execution_status": exec_status,
            "stale_drift_mm": drift_mm,
        }
        if kernel_chk is not None:
            row_obj["kernel_vision_check"] = kernel_chk
        rows.append(row_obj)

    return {
        "gate_mode": gate_mode,
        "status": "completed",
        "trials": trials,
        "aborted_count": aborted_count,
        "gate_block_rate": aborted_count / trials if trials else None,
        "metric_schema": 2,
        # The harness withholds an entire skill request; it has no motion-to-source-frame receipt.
        "sar": None,
        "sar_unavailable_reason": "No per-command receipt linking the dispatched motion to its source frame",
        "stale_drift_mm": common.summarize_series(drifts_mm),
        "samples": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-C: Vision Transmission, AoI & Freshness Gate Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--iters", type=int, default=6, help="Vision capture+locate iterations")
    parser.add_argument("--via", choices=("pilot", "direct"), default="pilot")
    parser.add_argument("--aoi-threshold-ms", type=float, default=1500.0)
    parser.add_argument("--inject-stall-sec", type=float, default=2.2)
    parser.add_argument("--stall-trials", type=int, default=2)
    parser.add_argument("--gate-mode", choices=("none", "user", "kernel", "both", "all"), default="both")
    args = parser.parse_args()

    out_dir = common.make_out_dir(args, "exp_c")
    pw = common.resolve_password(args)
    client = common.make_client(args, pw)
    client.ensure_ready()

    thresh_s = args.aoi_threshold_ms / 1000.0
    print(f"[Exp-C] Measuring CaptureRGBD + LocateObject pipeline (iters={args.iters}, via={args.via})...")
    pipeline = measure_vision_pipeline(client, args.iters, thresh_s, args.via)

    if args.gate_mode == "both":
        modes = ["none", "user"]
    elif args.gate_mode == "all":
        modes = ["none", "user", "kernel"]
    else:
        modes = [args.gate_mode]

    run_prefix = f"expc-{int(time.time())}"
    gate_results: Dict[str, Any] = {}
    for gm in modes:
        print(f"[Exp-C] Running stall-injection gate trials mode={gm} (stall={args.inject_stall_sec}s, trials={args.stall_trials})...")
        gate_results[gm] = run_stall_gate_trials(
            client, gm, args.stall_trials, args.inject_stall_sec, thresh_s, run_prefix
        )

    payload = {
        "experiment": "Exp-C",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {
            "iters": args.iters,
            "via": args.via,
            "aoi_threshold_ms": args.aoi_threshold_ms,
            "inject_stall_sec": args.inject_stall_sec,
            "stall_trials": args.stall_trials,
            "gate_mode": args.gate_mode,
        },
        "vision_pipeline": pipeline,
        "freshness_gate": gate_results,
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-C] Saved {out_file}")
    print(f"  P2A p50={pipeline['p2a_s'].get('p50')}s AoI p50={pipeline['aoi_s'].get('p50')}s p99={pipeline['aoi_s'].get('p99')}s")
    for gm, res in gate_results.items():
        if res.get("status") == "completed":
            rate = res["gate_block_rate"]
            blocked = f"{100 * rate:.1f}%" if rate is not None else "n/a"
            drift = res["stale_drift_mm"].get("p50")
            drift_text = f"{drift:.2f}mm" if drift is not None else "n/a"
            print(f"  Gate[{gm}] blocked={blocked} SAR=unmeasured StaleDrift p50={drift_text}")
        else:
            print(f"  Gate[{gm}] {res.get('status')}: {res.get('reason')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
