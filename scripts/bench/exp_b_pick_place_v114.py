#!/usr/bin/env python3
"""Exp-B: Deterministic Fixed Pick-and-Place Closed-Loop Benchmark (S2 4-step loop)."""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common


def run_pick_place_round(
    client: common.SemanticClient,
    round_idx: int,
    load_tag: str,
    run_prefix: str,
    traj_dir: Path,
    reset_first: bool = True,
) -> Dict[str, Any]:
    if reset_first:
        gen = client.reset_scene()
    else:
        gen = int(client.get_mujoco_snapshot().get("generation") or 1)

    steps = common.fixed_skill_steps(client.skill_versions)
    snap0 = client.get_mujoco_snapshot()
    robots0 = {r.get("robot_id"): r for r in snap0.get("robots") or []}
    p0 = ((robots0.get(client.robot_id) or {}).get("base_pose") or {}).get("position") or [0.0, 0.0, 0.0]
    ideal_path_m = (
        math.hypot(0.0 - float(p0[0]), 0.5 - float(p0[1]))
        + math.hypot(1.19 - 0.0, 0.5 - 0.5)
    )

    traj_path = traj_dir / f"traj_{load_tag}_r{round_idx}.jsonl"
    if traj_path.exists():
        traj_path.unlink()
    sampler = client.snapshot_observer.bind(client, out_jsonl=traj_path, hz=25.0)
    sampler.start()
    t_cycle_start = time.monotonic()
    t_submit_ns = time.monotonic_ns()

    step_records: List[Dict[str, Any]] = []
    gc_stage = 0
    step_nav_errors_mm: List[float] = []
    carry_hold_ok = False
    all_steps_ok = True

    for idx, step in enumerate(steps, start=1):
        if idx > 1:
            idle_poll = 1.5 if client.target == "starry" else 0.2
            idle_deadline = time.monotonic() + 30.0
            while time.monotonic() < idle_deadline:
                try:
                    dev_chk = client.get_device()
                    cur_id = str(dev_chk.get("current_execution_id") or "")
                    st_chk = str(dev_chk.get("status") or "").lower()
                    if not cur_id and st_chk in ("idle", "ready", ""):
                        break
                except common.SemanticError:
                    pass
                time.sleep(idle_poll)

        req_key = f"{run_prefix}-{load_tag}-r{round_idx}-{step['id']}-{int(time.time()*1000)}"
        st_t0 = time.monotonic()
        stage_submit_ns = time.monotonic_ns()
        exec_id = ""
        status = "http_error"
        err = ""
        try:
            code, body = client.start_skill_execution(
                step["skill_name"], step["skill_version"], step["input"], req_key
            )
            if code in (200, 201, 202):
                exec_id = common.extract_execution_id(body)
                if exec_id:
                    final = client.wait_robot_execution(exec_id, timeout=client.exec_timeout, stop_on_waiting_agent=True)
                    ex = final.get("execution") or {}
                    status = str(ex.get("status") or "").lower()
                    orig_status = str(final.get("original_status") or "")
                    err = str(ex.get("error_message") or "")
                    if orig_status == "waiting_agent":
                        status = "waiting_agent"
                        if not err:
                            for ev in reversed(final.get("events") or []):
                                pl = ev.get("payload") or {}
                                if isinstance(pl, dict):
                                    reason = (pl.get("error") or {}).get("code") or pl.get("reason") or pl.get("deviation")
                                    if reason:
                                        err = f"waiting_agent: {reason}"
                                        break
                else:
                    err = f"Missing execution_id: {body}"
            else:
                err = f"HTTP {code}: {body}"
        except common.SemanticError as e:
            status = "error"
            err = str(e)
            if exec_id:
                try:
                    client.stop_robot_execution(exec_id)
                except Exception:
                    pass
        stage_terminal_observed_ns = time.monotonic_ns()
        st_elapsed = time.monotonic() - st_t0
        snap_after = client.get_mujoco_snapshot()
        rob_after = next((r for r in (snap_after.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
        bpos = ((rob_after.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]

        step_ok = status == "completed"
        if not step_ok:
            all_steps_ok = False
        else:
            gc_stage = idx

        if step["skill_name"] == "semantic-navigation":
            tgt = step["input"]["target"]["pose"]["position_m"]
            err_mm = math.hypot(float(bpos[0]) - float(tgt[0]), float(bpos[1]) - float(tgt[1])) * 1000.0
            step_nav_errors_mm.append(err_mm)
        if step["id"] == "carry-navigation" and step_ok:
            objs = {o.get("source_id"): o for o in snap_after.get("objects") or []}
            tpos = ((objs.get("tote-large-smoke") or {}).get("pose") or {}).get("position") or [0.0, 0.0, 0.0]
            carry_hold_ok = float(tpos[2]) > 0.36

        step_records.append({
            "step_index": idx,
            "id": step["id"],
            "skill_name": step["skill_name"],
            "execution_id": exec_id,
            "status": status,
            "ok": step_ok,
            "elapsed_s": st_elapsed,
            "submit_monotonic_ns": stage_submit_ns,
            "terminal_observed_monotonic_ns": stage_terminal_observed_ns,
            "base_pos_after": bpos,
            "in_hold_after": bool(rob_after.get("in_hold")),
            "error": err,
        })
        print(
            f"  [Exp-B {load_tag} r={round_idx}] step {idx}/4 {step['id']} status={status} ok={step_ok} elapsed={st_elapsed:.1f}s err={err}",
            flush=True,
        )
        if not step_ok:
            break

    wct_s = time.monotonic() - t_cycle_start
    sampler.stop()
    phys = sampler.compute_metrics(t_submit_ns=t_submit_ns, ideal_path_m=ideal_path_m, target_slot_xy=(1.19, 1.29))

    place_err_mm = float(phys.get("end_place_err_xy_mm") or 9999.0)
    tote_z = float((phys.get("end_tote_pos_m") or [0, 0, 0])[2])
    lift_mm = float(phys.get("max_tote_lift_m") or 0.0) * 1000.0
    phys_success = (
        all_steps_ok
        and place_err_mm <= 180.0
        and tote_z >= 0.16
        and bool(phys.get("end_grippers_released"))
    )
    spl = float(phys.get("spl_if_success") or 0.0) if phys_success else 0.0

    return {
        "round": round_idx,
        "load": load_tag,
        "generation": gen,
        "success": phys_success,
        "all_steps_ok": all_steps_ok,
        "gc_stage": gc_stage,
        "wct_s": wct_s,
        "ttfm_s": phys.get("ttfm_s"),
        "path_length_m": phys.get("path_length_m"),
        "ideal_path_m": ideal_path_m,
        "spl": spl,
        "nav_error_mm_max": max(step_nav_errors_mm) if step_nav_errors_mm else None,
        "nav_errors_mm": step_nav_errors_mm,
        "place_error_mm": place_err_mm,
        "lift_height_mm": lift_mm,
        "carry_hold_stable": carry_hold_ok,
        "rms_jerk_mps3": phys.get("rms_jerk_mps3"),
        "end_tote_pos_m": phys.get("end_tote_pos_m"),
        "end_in_hold": phys.get("end_in_hold"),
        "end_grippers_released": phys.get("end_grippers_released"),
        "trajectory_file": str(traj_path),
        "steps": step_records,
    }


def summarize_load(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(records)
    succ = sum(1 for r in records if r["success"])
    hold_ok = sum(1 for r in records if r["carry_hold_stable"])
    return {
        "rounds": n,
        "success_count": succ,
        "sr": succ / n if n else 0.0,
        "gc_mean": sum(r["gc_stage"] for r in records) / n if n else 0.0,
        "spl_mean": sum(r["spl"] for r in records) / n if n else 0.0,
        "avg_len_m": common.summarize_series([r["path_length_m"] for r in records if r.get("path_length_m") is not None]),
        "wct_s": common.summarize_series([r["wct_s"] for r in records]),
        "ttfm_s": common.summarize_series([r["ttfm_s"] for r in records if r.get("ttfm_s") is not None]),
        "nav_error_mm": common.summarize_series([r["nav_error_mm_max"] for r in records if r.get("nav_error_mm_max") is not None]),
        "place_error_mm": common.summarize_series([r["place_error_mm"] for r in records]),
        "lift_height_mm": common.summarize_series([r["lift_height_mm"] for r in records]),
        "hold_stability_rate": hold_ok / n if n else 0.0,
        "rms_jerk_mps3": common.summarize_series([r["rms_jerk_mps3"] for r in records if r.get("rms_jerk_mps3") is not None]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-B: Pick-and-Place Closed-Loop Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--rounds", type=int, default=1, help="Independent rounds per load condition")
    parser.add_argument("--load", choices=("idle", "s4", "both"), default="both")
    parser.add_argument("--no-reset", action="store_true", help="Do not reset scene between rounds")
    parser.add_argument("--cpu-workers", type=int, default=4)
    parser.add_argument("--mem-burst-mb", type=int, default=256)
    parser.add_argument("--studio-pollers", type=int, default=2)
    args = parser.parse_args()

    out_dir = common.make_out_dir(args, "exp_b")
    traj_dir = out_dir / "trajectories"
    traj_dir.mkdir(parents=True, exist_ok=True)
    pw = common.resolve_password(args)
    client = common.make_client(args, pw)
    client.ensure_ready()

    loads = ["idle", "s4"] if args.load == "both" else [args.load]
    by_load: Dict[str, Any] = {}
    run_prefix = f"expb-{int(time.time())}"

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
            records: List[Dict[str, Any]] = []
            for r_idx in range(1, args.rounds + 1):
                print(f"[Exp-B] Running Pick-and-Place round {r_idx}/{args.rounds} under load={load_tag}...")
                rec = run_pick_place_round(
                    client,
                    r_idx,
                    load_tag,
                    run_prefix,
                    traj_dir,
                    reset_first=(not args.no_reset or r_idx == 1),
                )
                print(
                    f"  round={r_idx} ok={rec['success']} gc={rec['gc_stage']}/4 "
                    f"wct={rec['wct_s']:.2f}s spl={rec['spl']:.3f} place_err={rec['place_error_mm']:.1f}mm"
                )
                records.append(rec)
            by_load[load_tag] = {
                "summary": summarize_load(records),
                "rounds": records,
            }
        finally:
            if interf is not None:
                interf.stop()

    comparisons: Dict[str, Any] = {}
    if "idle" in by_load and "s4" in by_load:
        si = by_load["idle"]["summary"]
        ss = by_load["s4"]["summary"]
        comparisons["wct_p50_dr"] = common.degradation_ratio(ss["wct_s"].get("p50"), si["wct_s"].get("p50"))
        comparisons["rms_jerk_p50_dr"] = common.degradation_ratio(ss["rms_jerk_mps3"].get("p50"), si["rms_jerk_mps3"].get("p50"))
        comparisons["sr_idle"] = si["sr"]
        comparisons["sr_s4"] = ss["sr"]

    payload = {
        "experiment": "Exp-B",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {"rounds": args.rounds, "load": args.load, "reset_between": not args.no_reset},
        "loads": by_load,
        "comparisons": comparisons,
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-B] Saved {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
