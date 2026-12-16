#!/usr/bin/env python3
"""Exp-E: Control Timing Smoothness & Motion Execution Precision (RMS Jerk, Nav Error, Timing Jitter)."""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common


def run_control_round(
    client: common.SemanticClient,
    round_idx: int,
    load_tag: str,
    run_prefix: str,
    traj_dir: Path,
) -> Dict[str, Any]:
    client.reset_scene()
    nav_step = common.fixed_skill_steps(client.skill_versions)[0]
    traj_path = traj_dir / f"ctrl_{load_tag}_r{round_idx}.jsonl"
    if traj_path.exists():
        traj_path.unlink()

    sampler = common.TrajectorySampler(client, out_jsonl=traj_path, hz=25.0)
    sampler.start()
    t0 = time.monotonic()
    t_sub_ns = time.monotonic_ns()

    # 1. Semantic navigation segment
    req_key = f"{run_prefix}-{load_tag}-r{round_idx}-nav-{int(time.time()*1000)}"
    exec_id = ""
    nav_ok = False
    nav_err = ""
    try:
        code, body = client.start_skill_execution(
            nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], req_key
        )
        if code in (200, 201, 202):
            exec_id = common.extract_execution_id(body)
            if exec_id:
                fin = client.wait_robot_execution(
                    exec_id, timeout=client.exec_timeout, stop_on_waiting_agent=True
                )
                ex = fin.get("execution") or {}
                nav_ok = str(ex.get("status") or "").lower() == "completed"
                nav_err = str(ex.get("error_message") or "")
            else:
                nav_err = f"Missing exec_id: {body}"
        else:
            nav_err = f"HTTP {code}: {body}"
    except common.SemanticError as e:
        nav_ok = False
        nav_err = str(e)
        if exec_id:
            try:
                client.stop_robot_execution(exec_id)
            except Exception:
                pass

    # 2. Direct actuator/end-effector micro-commands (SetOpening + MoveToPosture)
    t_ee = time.monotonic()
    try:
        ee_res = client.run_ability_debug(
            "end_effector",
            "SetOpening",
            {
                "tools": [
                    {"tool_ref": "component://tool/left", "target_position_m": 0.03, "maximum_force_n": 60.0, "hold": False},
                    {"tool_ref": "component://tool/right", "target_position_m": 0.03, "maximum_force_n": 60.0, "hold": False},
                ]
            },
            timeout=client.ability_timeout,
        )
    except common.SemanticError as e:
        ee_res = {"status": "error", "elapsed_s": time.monotonic() - t_ee, "error": str(e)}

    t_arm = time.monotonic()
    try:
        arm_res = client.run_ability_debug(
            "manipulator_motion",
            "MoveToPosture",
            {"posture": "travel"},
            timeout=max(client.ability_timeout, client.exec_timeout),
        )
    except common.SemanticError as e:
        arm_res = {"status": "error", "elapsed_s": time.monotonic() - t_arm, "error": str(e)}

    total_s = time.monotonic() - t0
    samples = sampler.stop()
    phys = sampler.compute_metrics(t_submit_ns=t_sub_ns)

    dts_ms = [
        (samples[i]["t_ns"] - samples[i - 1]["t_ns"]) / 1e6
        for i in range(1, len(samples))
    ]
    dt_summary = common.summarize_series(dts_ms)
    tgt = nav_step["input"]["target"]["pose"]["position_m"]
    end_b = phys.get("end_base_pos_m") or [0.0, 0.0, 0.0]
    nav_pos_err_mm = math.hypot(float(end_b[0]) - float(tgt[0]), float(end_b[1]) - float(tgt[1])) * 1000.0

    rec: Dict[str, Any] = {
        "round": round_idx,
        "load": load_tag,
        "nav_ok": nav_ok,
        "nav_error_msg": nav_err,
        "set_opening_ok": ee_res["status"] in ("succeeded", "completed"),
        "set_opening_s": ee_res["elapsed_s"],
        "move_posture_ok": arm_res["status"] in ("succeeded", "completed"),
        "move_posture_s": arm_res["elapsed_s"],
        "total_s": total_s,
        "ttfm_s": phys.get("ttfm_s"),
        "nav_error_mm": nav_pos_err_mm,
        "rms_jerk_mps3": phys.get("rms_jerk_mps3"),
        "sample_interval_ms": dt_summary,
        "trajectory_file": str(traj_path),
    }
    if ee_res.get("error"):
        rec["set_opening_error"] = ee_res["error"]
    if arm_res.get("error"):
        rec["move_posture_error"] = arm_res["error"]
    return rec


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-E: Control Smoothness & Precision Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--load", choices=("idle", "s4", "both"), default="both")
    parser.add_argument("--cpu-workers", type=int, default=4)
    parser.add_argument("--mem-burst-mb", type=int, default=256)
    parser.add_argument("--studio-pollers", type=int, default=2)
    args = parser.parse_args()

    out_dir = common.make_out_dir(args, "exp_e")
    traj_dir = out_dir / "trajectories"
    traj_dir.mkdir(parents=True, exist_ok=True)
    pw = common.resolve_password(args)
    client = common.make_client(args, pw)
    client.ensure_ready()

    loads = ["idle", "s4"] if args.load == "both" else [args.load]
    by_load: Dict[str, Any] = {}
    run_prefix = f"expe-{int(time.time())}"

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
            recs: List[Dict[str, Any]] = []
            for r in range(1, args.rounds + 1):
                print(f"[Exp-E] Running smoothness round {r}/{args.rounds} load={load_tag}...")
                rec = run_control_round(client, r, load_tag, run_prefix, traj_dir)
                recs.append(rec)
                print(
                    f"  r={r} nav_ok={rec['nav_ok']} ee_ok={rec['set_opening_ok']} arm_ok={rec['move_posture_ok']} "
                    f"nav_err={rec['nav_error_mm']:.1f}mm jerk={rec['rms_jerk_mps3']}"
                )
            by_load[load_tag] = {
                "rounds": recs,
                "nav_error_mm": common.summarize_series([x["nav_error_mm"] for x in recs]),
                "rms_jerk_mps3": common.summarize_series([x["rms_jerk_mps3"] for x in recs if x["rms_jerk_mps3"] is not None]),
                "set_opening_s": common.summarize_series([x["set_opening_s"] for x in recs]),
                "move_posture_s": common.summarize_series([x["move_posture_s"] for x in recs]),
                "sample_dt_p99_ms": common.summarize_series([x["sample_interval_ms"].get("p99") for x in recs if x["sample_interval_ms"].get("p99") is not None]),
            }
        finally:
            if interf is not None:
                interf.stop()

    comparisons: Dict[str, Any] = {}
    if "idle" in by_load and "s4" in by_load:
        comparisons["rms_jerk_p50_dr"] = common.degradation_ratio(
            by_load["s4"]["rms_jerk_mps3"].get("p50"), by_load["idle"]["rms_jerk_mps3"].get("p50")
        )
        comparisons["nav_err_p50_dr"] = common.degradation_ratio(
            by_load["s4"]["nav_error_mm"].get("p50"), by_load["idle"]["nav_error_mm"].get("p50")
        )

    payload = {
        "experiment": "Exp-E",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {"rounds": args.rounds, "load": args.load},
        "loads": by_load,
        "comparisons": comparisons,
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-E] Saved {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
