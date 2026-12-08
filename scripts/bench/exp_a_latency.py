#!/usr/bin/env python3
"""Exp-A: End-to-End Decision, Scheduling Latency & First-Motion Responsiveness (S1, S2, optional S3)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common


def default_ability_cases() -> List[Dict[str, Any]]:
    return [
        {"label": "robot_state.GetRobotState", "role": "robot_state", "task_name": "GetRobotState", "input": {}},
        {
            "label": "navigation.PlanRoute",
            "role": "navigation",
            "task_name": "PlanRoute",
            "input": {
                "target": {"target_ref": "source-work-pose", "pose": common.work_pose(0.0, 0.5)},
                "navigation_purpose": "approach_grasp",
                "maximum_speed_mps": 0.15,
                "minimum_clearance_m": 0.05,
            },
        },
        {
            "label": "sensor_capture.CaptureRGBD",
            "role": "sensor_capture",
            "task_name": "CaptureRGBD",
            "input": {"sensor_ids": ["camera.rgb", "camera.depth"]},
        },
        {
            "label": "object_perception.LocateObject",
            "role": "object_perception",
            "task_name": "LocateObject",
            "input": {
                "object_ref": "tote-large-smoke",
                "extent_hint_m": [0.6, 0.4, 0.34],
                "category_hint": "tote",
                "minimum_confidence": 0.5,
            },
        },
    ]


def measure_s1(
    client: common.SemanticClient, iters: int, via: str, load_tag: str
) -> Dict[str, Any]:
    cases = default_ability_cases()
    per_case: Dict[str, Any] = {}
    all_ok_latencies: List[float] = []
    for case in cases:
        rows: List[Dict[str, Any]] = []
        latencies: List[float] = []
        ok_count = 0
        for i in range(iters):
            t0 = time.monotonic()
            try:
                if via == "direct":
                    res = client.run_ability_direct(case["role"], case["task_name"], case["input"], timeout=client.ability_timeout)
                else:
                    res = client.run_ability_debug(case["role"], case["task_name"], case["input"], timeout=client.ability_timeout)
                elapsed = float(res["elapsed_s"])
                status = res["status"]
                ok = status in ("succeeded", "completed")
                err = "" if ok else str(res.get("debug") or res.get("payload") or status)[:240]
            except Exception as exc:
                elapsed = time.monotonic() - t0
                status = "error"
                ok = False
                err = str(exc)[:240]
            if ok:
                ok_count += 1
                latencies.append(elapsed)
                all_ok_latencies.append(elapsed)
            print(
                f"  [S1 {load_tag}] {case['role']}.{case['task_name']} iter={i + 1}/{iters} ok={ok} elapsed={elapsed:.2f}s err={err}",
                flush=True,
            )
            rows.append({
                "iter": i + 1,
                "load": load_tag,
                "via": via,
                "status": status,
                "ok": ok,
                "elapsed_s": elapsed,
                "error": err,
            })
        per_case[case["label"]] = {
            "iters": iters,
            "ok_count": ok_count,
            "summary_s": common.summarize_series(latencies),
            "samples": rows,
        }
    return {
        "via": via,
        "load": load_tag,
        "t_ability_all_s": common.summarize_series(all_ok_latencies),
        "cases": per_case,
    }


def measure_s2_nav(
    client: common.SemanticClient, iters: int, load_tag: str, run_prefix: str
) -> Dict[str, Any]:
    steps = common.fixed_skill_steps(client.skill_versions)
    nav_step = steps[0]
    t_local_list: List[float] = []
    ttfm_list: List[float] = []
    rows: List[Dict[str, Any]] = []
    ok_count = 0
    for i in range(iters):
        client.reset_scene()
        sampler = common.TrajectorySampler(client, hz=25.0)
        sampler.start()
        t_sub_ns = time.monotonic_ns()
        t0 = time.monotonic()
        req_key = f"{run_prefix}-{load_tag}-s2nav-{i}-{int(time.time()*1000)}"
        status = "http_error"
        exec_id = ""
        err = ""
        try:
            code, body = client.start_skill_execution(
                nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], req_key
            )
            if code in (200, 201, 202):
                exec_id = common.extract_execution_id(body)
                if exec_id:
                    final = client.wait_robot_execution(exec_id, timeout=client.exec_timeout)
                    ex = final.get("execution") or {}
                    status = str(ex.get("status") or "").lower()
                    err = str(ex.get("error_message") or "")
                else:
                    err = f"Missing execution_id: {body}"
            else:
                err = f"HTTP {code}: {body}"
        except common.SemanticError as exc:
            status = "error"
            err = str(exc)
        elapsed = time.monotonic() - t0
        sampler.stop()
        metrics = sampler.compute_metrics(t_submit_ns=t_sub_ns)
        ttfm = metrics.get("ttfm_s")
        ok = status == "completed"
        if ok:
            ok_count += 1
            t_local_list.append(elapsed)
            if ttfm is not None:
                ttfm_list.append(float(ttfm))
        print(
            f"  [S2 {load_tag}] iter={i + 1}/{iters} status={status} ok={ok} t_local={elapsed:.2f}s ttfm={ttfm} err={err}",
            flush=True,
        )
        rows.append({
            "iter": i + 1,
            "load": load_tag,
            "execution_id": exec_id,
            "status": status,
            "ok": ok,
            "t_local_s": elapsed,
            "ttfm_s": ttfm,
            "end_base_pos_m": metrics.get("end_base_pos_m"),
            "error": err,
        })
    return {
        "load": load_tag,
        "iters": iters,
        "ok_count": ok_count,
        "t_local_s": common.summarize_series(t_local_list),
        "ttfm_s": common.summarize_series(ttfm_list),
        "samples": rows,
    }


def measure_s3_live_ai(client: common.SemanticClient) -> Dict[str, Any]:
    """Optional S3 DeepSeek NL plan -> approve -> workflow WCT benchmark."""
    pid = client.resolve_project()
    try:
        settings = client.api("GET", "/api/v1/settings")
    except Exception as exc:
        return {"status": "error", "error": f"Failed reading settings: {exc}"}
    key_sources = (settings.get("settings") or {}).get("key_sources") or {}
    if not any(v not in ("none", "", None) for k, v in key_sources.items() if "deepseek" in k):
        return {"status": "skipped", "reason": f"No DeepSeek key configured (key_sources={key_sources})"}

    client.reset_scene()
    prompt = "把 tote-large-smoke 放到 pallet-b-slot-r1-c1"
    sampler = common.TrajectorySampler(client, hz=20.0)
    sampler.start()
    t0 = time.monotonic()
    t0_ns = time.monotonic_ns()
    try:
        sid = client.create_conversation(title=f"Exp-A S3 {int(time.time())}")
        client.send_plan_message(sid, prompt)
        kind, payload = client.wait_ready_proposal_or_clarify(timeout=120.0)
        ttfp_s = time.monotonic() - t0
        if kind != "proposal":
            sampler.stop()
            return {"status": "interaction_required", "ttfp_s": ttfp_s, "interaction": payload}
        prop_id = str(payload["id"])
        approved = client.api("POST", f"/api/v1/projects/{pid}/plan-proposals/{prop_id}/approve", {})
        wf_id = str((approved.get("workflow") or approved.get("execution") or {}).get("id") or payload.get("workflow_id") or "")
        deadline = time.monotonic() + 240.0
        wf_status = ""
        wf_obj: Dict[str, Any] = {}
        while time.monotonic() < deadline and wf_id:
            view = client.api("GET", f"/api/v1/projects/{pid}/workflows/{wf_id}/view")
            wf_obj = view.get("workflow") or view
            wf_status = str(wf_obj.get("status") or "").lower()
            if wf_status in common.TERMINAL_WORKFLOW_STATUSES:
                break
            time.sleep(0.5)
        e2e_wct_s = time.monotonic() - t0
        sampler.stop()
        phys = sampler.compute_metrics(t_submit_ns=t0_ns)
        metering = None
        trace_id = wf_obj.get("trace_id") or (approved.get("trace_id") if isinstance(approved, dict) else None)
        if trace_id:
            try:
                metering = client.api("GET", f"/api/v1/metering/traces/{trace_id}")
            except Exception:
                metering = None
        return {
            "status": wf_status or "unknown",
            "ttfp_s": ttfp_s,
            "e2e_wct_s": e2e_wct_s,
            "ttfm_s": phys.get("ttfm_s"),
            "workflow_id": wf_id,
            "metering": metering,
            "physical": phys,
        }
    except Exception as exc:
        sampler.stop()
        return {"status": "error", "elapsed_s": time.monotonic() - t0, "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-A: Scheduling Latency & TTFM Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--iters", type=int, default=5, help="Iterations per ability/skill condition")
    parser.add_argument("--s2-iters", type=int, default=2, help="Iterations per S2 skill condition")
    parser.add_argument("--via", choices=("pilot", "direct"), default="pilot",
                        help="Ability invocation channel: pilot (/ws/devices) or direct (18100)")
    parser.add_argument("--load", choices=("idle", "s4", "both"), default="both")
    parser.add_argument("--mode", choices=("deterministic", "live-ai", "both"), default="deterministic")
    parser.add_argument("--cpu-workers", type=int, default=4)
    parser.add_argument("--mem-burst-mb", type=int, default=256)
    parser.add_argument("--studio-pollers", type=int, default=2)
    args = parser.parse_args()

    out_dir = common.make_out_dir(args, "exp_a")
    pw = common.resolve_password(args)
    client = common.make_client(args, pw)
    client.ensure_ready()

    loads = ["idle", "s4"] if args.load == "both" else [args.load]
    s1_results: Dict[str, Any] = {}
    s2_results: Dict[str, Any] = {}
    s3_result: Any = None
    run_prefix = f"expa-{int(time.time())}"

    if args.mode in ("deterministic", "both"):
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
                print(f"[Exp-A] Running S1 ({args.via}, iters={args.iters}) under load={load_tag}...", flush=True)
                s1_results[load_tag] = measure_s1(client, args.iters, args.via, load_tag)
                print(f"[Exp-A] Running S2 semantic-navigation (iters={args.s2_iters}) under load={load_tag}...", flush=True)
                s2_results[load_tag] = measure_s2_nav(client, args.s2_iters, load_tag, run_prefix)
            finally:
                if interf is not None:
                    interf.stop()

    if args.mode in ("live-ai", "both"):
        print("[Exp-A] Running S3 Live-AI End-to-End prompt test...", flush=True)
        s3_result = measure_s3_live_ai(client)

    comparisons: Dict[str, Any] = {}
    if "idle" in s1_results and "s4" in s1_results:
        idle_s1 = s1_results["idle"]["t_ability_all_s"]
        s4_s1 = s1_results["s4"]["t_ability_all_s"]
        comparisons["s1_p99_dr"] = common.degradation_ratio(s4_s1.get("p99"), idle_s1.get("p99"))
        comparisons["s1_p50_dr"] = common.degradation_ratio(s4_s1.get("p50"), idle_s1.get("p50"))
    if "idle" in s2_results and "s4" in s2_results:
        comparisons["s2_t_local_p99_dr"] = common.degradation_ratio(
            s2_results["s4"]["t_local_s"].get("p99"), s2_results["idle"]["t_local_s"].get("p99")
        )
        comparisons["s2_ttfm_p99_dr"] = common.degradation_ratio(
            s2_results["s4"]["ttfm_s"].get("p99"), s2_results["idle"]["ttfm_s"].get("p99")
        )

    payload = {
        "experiment": "Exp-A",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {
            "iters": args.iters,
            "s2_iters": args.s2_iters,
            "via": args.via,
            "load": args.load,
            "mode": args.mode,
        },
        "s1_abilities": s1_results,
        "s2_skill_nav": s2_results,
        "s3_live_ai": s3_result,
        "comparisons": comparisons,
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-A] Saved {out_file}")
    for load_tag in loads:
        if load_tag in s1_results:
            st = s1_results[load_tag]["t_ability_all_s"]
            print(f"  S1[{load_tag}] T_Ability p50={st.get('p50')}s p99={st.get('p99')}s n={st.get('count')}")
        if load_tag in s2_results:
            tl = s2_results[load_tag]["t_local_s"]
            tf = s2_results[load_tag]["ttfm_s"]
            print(f"  S2[{load_tag}] T_Local p50={tl.get('p50')}s TTFM p50={tf.get('p50')}s ok={s2_results[load_tag]['ok_count']}/{s2_results[load_tag]['iters']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
