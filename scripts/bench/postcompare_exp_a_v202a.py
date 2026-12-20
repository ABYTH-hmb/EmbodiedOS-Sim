#!/usr/bin/env python3
"""Exp-A: End-to-End Decision, Scheduling Latency & First-Motion Responsiveness (S1, S2, optional S3)."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import sys
import time
from pathlib import Path
from typing import Tuple, Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path('build/bench/D2-opt2-integration/postcompare/serial-v135/nl172/src/scripts/bench').resolve()))
import common
assert Path(common.__file__).resolve()==Path(sys.path[0])/'common.py'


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


DESIGN_S3_PROMPT = '把 A 托盘上的蓝色大周转箱搬到 B 托盘第一行第一列空槽，按步骤执行并报告结果'

DEFAULT_S3_PROMPT = (
    "请使用当前在线 Robot r1_pro_tote_gripper-1，将周转箱 tote-large-smoke 搬运并放到目标托盘槽位 "
    "pallet-b-slot-r1-c1，双侧工具为 component://tool/left 和 component://tool/right。"
    "先用 map.query 确认地图中的对象与目标槽位信息，然后直接调用 plan.suggest 生成可审阅的 "
    "Plan Proposal；目标已完整明确，不要询问是否开始规划，批准前不要执行 Robot 动作。"
)


def _s3_tasks(last_view: Dict[str, Any]) -> List[Dict[str, Any]]:
    all_subs = last_view.get("subtasks") or []
    task_summary = []
    for t in (last_view.get("tasks") or []):
        subs = t.get("subtasks") or [s for s in all_subs if s.get("task_id") == t.get("id")]
        task_summary.append({
            "id": t.get("id"),
            "title": t.get("title"),
            "status": t.get("status"),
            "reason": t.get("reason"),
            "subtasks": [
                {
                    "id": s.get("id"),
                    "skill_name": (s.get("spec") or {}).get("skill_name") or s.get("skill_name"),
                    "status": s.get("status"),
                    "execution_id": s.get("execution_ref") or s.get("execution_id"),
                }
                for s in subs
            ],
        })
    return task_summary


def _s3_observation(client, path, deadline, errors):
    """Read the same resource within the existing deadline after a transient transport failure."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    try:
        limit = 4.0 if (path.endswith("/view") or path.startswith("/api/v1/interactions?")) else client.timeout
        return client.api("GET", path, timeout=min(client.timeout, remaining, limit))
    except common.SemanticError as exc:
        cause = exc.__cause__
        if not common.transient_read_error(exc):
            raise
        last = errors.setdefault(path, {"count": 0})
        last.update(count=last["count"] + 1, last_type=type(cause).__name__)
        return None


def measure_s3_live_ai(
    client: common.SemanticClient,
    *,
    model: str = "deepseek-flash",
    base_url: str = "https://api.deepseek.com/v1",
    service: str = "deepseek",
    api_key: str = "",
    prompt: str = "",
    trajectory_path: Optional[Path] = None,
    verify_robot_model: bool = False,
    prepared_generation: Optional[int] = None,
) -> Dict[str, Any]:
    """Optional S3 DeepSeek NL plan -> approve -> workflow WCT benchmark."""
    pid = client.resolve_project()
    if api_key:
        try:
            settings = client.configure_llm_provider(model, model, base_url, service, api_key)
        except Exception as exc:
            return {"status": "error", "error": f"Failed configuring LLM provider: {exc}"}
    else:
        try:
            settings = client.api("GET", "/api/v1/settings")
        except Exception as exc:
            return {"status": "error", "error": f"Failed reading settings: {exc}"}
    key_sources = settings.get("key_sources") or (settings.get("settings") or {}).get("key_sources") or {}
    if not any(v not in ("none", "", None) for k, v in key_sources.items() if service in k or "deepseek" in k or k == model):
        return {"status": "skipped", "reason": f"No {service} key configured (key_sources={key_sources})"}

    pre_runs = {
        str(r.get("id") or "")
        for r in (client.api("GET", f"/api/v1/projects/{pid}/runs?page_size=100").get("runs") or [])
    }
    pre_props: set = set()
    try:
        cur_prop = (client.api("GET", f"/api/v1/projects/{pid}/plan-proposals/active").get("plan_proposal") or {})
        if cur_prop.get("id"):
            pre_props.add(str(cur_prop["id"]))
    except common.SemanticError:
        pass
    pre_inter = {
        str(x.get("id") or "")
        for x in (client.api("GET", f"/api/v1/interactions?status=pending&project_id={pid}").get("interactions") or [])
    }

    if prepared_generation is None:
        client.reset_scene()
    else:
        scene=client.runtime("GET","/api/v1/runtime")["active_instance_id"]
        current=client.runtime("GET","/api/v1/scene-instances/"+scene)
        if scene != client.instance_id or current["generation"] != prepared_generation:
            raise RuntimeError("The pinned native S4 scene changed before the prompt")
    use_prompt = prompt.strip() or DEFAULT_S3_PROMPT
    # Use the same S3 target on all platforms. Audit the measured rate separately.
    trajectory_hz = 25.0 if use_prompt == DESIGN_S3_PROMPT else 20.0
    sampler = common.TrajectorySampler(client, out_jsonl=trajectory_path, hz=trajectory_hz)
    sampler.start()
    t0 = time.monotonic()
    t0_ns = time.monotonic_ns()
    is_starry = client.target == "starry"
    poll_s = 2.0 if is_starry else 0.5
    prop_timeout = 300.0 if is_starry else 180.0
    wf_timeout = 1800.0 if is_starry else 600.0
    sid = prop_id = wf_id = ""
    ttfp_s = None
    prompt_submitted = False
    def save_milestone(name, **ids):
        if trajectory_path is None:
            return
        record=dict(observed=datetime.now().astimezone().isoformat(), monotonic_ns=time.monotonic_ns(),
                    model=model, conversation=sid, requested_trajectory_hz=trajectory_hz, **ids)
        target=trajectory_path.with_name("s3-"+name+".json")
        temp=target.with_suffix(f".{os.getpid()}.tmp")
        temp.write_text(json.dumps(record,indent=2))
        temp.replace(target)

    last_view: Dict[str, Any] = {}
    observation_errors: Dict[str, Any] = {}
    try:
        sid = client.create_conversation(title=f"Exp-A S3 {model} {int(time.time())}")
        print(f"  [S3 {model}] created conversation {sid}, sending prompt...", flush=True)
        client.send_plan_message(sid, use_prompt)
        prompt_submitted = True
        save_milestone("submitted")
        kind, payload = client.wait_ready_proposal_or_clarify(
            timeout=prop_timeout,
            ignore_run_ids=sorted(pre_runs),
            ignore_proposal_ids=sorted(pre_props),
            ignore_interaction_ids=sorted(pre_inter),
        )
        ttfp_s = time.monotonic() - t0
        if kind != "proposal":
            sampler.stop()
            print(f"  [S3 {model}] interaction_required after {ttfp_s:.2f}s", flush=True)
            return {
                "status": "interaction_required",
                "model": model,
                "prompt": use_prompt,
                "conversation_id": sid,
                "ttfp_s": ttfp_s,
                "interaction": payload,
            }
        if use_prompt in (DEFAULT_S3_PROMPT, DESIGN_S3_PROMPT) and trajectory_path is not None:
            from plan_scope_evidence import save_ready
            save_ready(trajectory_path.parent,payload,sid)
        if verify_robot_model:
            if use_prompt not in (DEFAULT_S3_PROMPT, DESIGN_S3_PROMPT) or trajectory_path is None:
                raise ValueError("Model correction requires the original single-robot S3 command and evidence directory")
            from live_robot_scope import check_and_replan
            payload = check_and_replan(client,payload,sid,use_prompt,trajectory_path.parent,prop_timeout,
                                       sorted(pre_runs),sorted(pre_inter))
            ttfp_s = time.monotonic() - t0
        prop_id = str(payload["id"])
        prop_rev = int(payload.get("revision") or 1)
        print(f"  [S3 {model}] proposal {prop_id} ready in {ttfp_s:.2f}s (rev={prop_rev}), approving...", flush=True)
        approved = client.api(
            "POST",
            f"/api/v1/projects/{pid}/plan-proposals/{prop_id}/approve",
            {"revision": prop_rev},
        )
        wf_id = str(
            ((approved.get("workflow_view") or {}).get("workflow") or {}).get("id")
            or (approved.get("workflow") or approved.get("execution") or {}).get("id")
            or payload.get("workflow_id")
            or ""
        )
        if wf_id:
            save_milestone("approved",proposal=prop_id,workflow=wf_id,revision=prop_rev)
        deadline = time.monotonic() + wf_timeout
        wf_status = ""
        wf_obj: Dict[str, Any] = {}
        last_log_sig = ""
        paused_since: Dict[str, float] = {}
        reconciliation_checks: Dict[str, Tuple[float, str]] = {}
        reconciliation_events: List[Dict[str, Any]] = []
        paused_tasks: List[Dict[str, Any]] = []
        pending_interactions: List[Dict[str, Any]] = []
        workflow_deadline_expired = False
        while time.monotonic() < deadline and wf_id:
            request_ns = time.monotonic_ns()
            view = _s3_observation(client, f"/api/v1/projects/{pid}/workflows/{wf_id}/view", deadline, observation_errors)
            receive_ns = time.monotonic_ns()
            if view is None:
                time.sleep(poll_s)
                continue
            wv = view.get("workflow_view") or view
            last_view = wv
            if prepared_generation is not None and trajectory_path is not None:
                record=dict(workflow=wf_id, request_ns=request_ns, receive_ns=receive_ns,
                            subtasks=[{k:step[k] for k in ("id","skill_name","status","execution_id")}
                                      for task in _s3_tasks(wv) for step in task["subtasks"]])
                with trajectory_path.with_name("active-observations.jsonl").open("a") as evidence:
                    evidence.write(json.dumps(record)+"\n")
            wf_obj = wv.get("workflow") or wv
            wf_status = str(wf_obj.get("status") or "").lower()
            tasks = wv.get("tasks") or []
            subtasks = wv.get("subtasks") or []
            sig = (
                f"{wf_status}|t="
                + ",".join(f"{t.get('id')}:{t.get('status')}:{t.get('reason','')}" for t in tasks)
                + "|st="
                + ",".join(f"{s.get('id')}:{s.get('status')}" for s in subtasks)
            )
            if sig != last_log_sig:
                print(f"  [S3 {model} +{time.monotonic() - t0:.1f}s] {sig}", flush=True)
                last_log_sig = sig
            if wf_status in common.TERMINAL_WORKFLOW_STATUSES:
                break
            prep_failed = [t for t in tasks if t.get("reason") == "task_preparation_failed"]
            if prep_failed:
                paused_tasks = prep_failed
                break
            interactions = _s3_observation(client, f"/api/v1/interactions?status=pending&project_id={pid}", deadline, observation_errors)
            if interactions is None:
                time.sleep(poll_s)
                continue
            inter = interactions.get("interactions") or []
            new_inter = [x for x in inter if str(x.get("id") or "") not in pre_inter]
            if new_inter:
                pending_interactions = new_inter
                print(f"  [S3 {model}] pending interaction during workflow: {len(new_inter)}", flush=True)
                break
            now_mono = time.monotonic()
            paused_now = [t for t in tasks if str(t.get("status") or "").lower() == "paused"]
            paused_ids = {str(t.get("id") or "") for t in paused_now}
            for tid in list(paused_since):
                if tid not in paused_ids:
                    paused_since.pop(tid, None)
            stuck = []
            for t in paused_now:
                tid = str(t.get("id") or "")
                dt_paused = now_mono - paused_since.setdefault(tid, now_mono)
                reason = str(t.get("reason") or "")
                if reason == "execution_state_unknown" and dt_paused > 30:
                    # A disconnected Pilot may still report the terminal state of the original
                    # execution. Observe it until the existing workflow deadline, without replay.
                    sub = next((v for v in subtasks if v.get("task_id")==tid and v.get("status")=="paused" and v.get("execution_ref")), {})
                    eid = sub.get("execution_ref")
                    if eid:
                        last_check, state = reconciliation_checks.get(eid, (0.0, "unobserved"))
                        if now_mono-last_check >= 10:
                            try:
                                execution = client.get_robot_execution(eid, after_sequence=2147483647)["execution"]
                                observed = str(execution["status"])
                            except common.SemanticError:
                                observed = "unreachable"
                            if observed != state:
                                reconciliation_events.append({"since_submission_s":now_mono-t0,
                                                              "execution_id":eid,"status":observed})
                            state = observed
                            reconciliation_checks[eid] = now_mono, state
                        if state in {"unobserved","unreachable","interrupted","running","completed","starting","queued"}:
                            continue
                if (reason != "recovery_running" and dt_paused > 30.0) or dt_paused > 240.0:
                    stuck.append(t)
            if stuck:
                paused_tasks = stuck
                print(f"  [S3 {model}] detected stuck paused tasks: {[s.get('reason') for s in stuck]}", flush=True)
                break
            time.sleep(poll_s)
        else:
            workflow_deadline_expired = bool(wf_id and time.monotonic() >= deadline)
        e2e_wct_s = time.monotonic() - t0
        sampler.stop()
        phys = sampler.compute_metrics(t_submit_ns=t0_ns)

        # Wait briefly for any in-flight summary agent run to settle and aggregate metering.
        run_dl = time.monotonic() + (60.0 if is_starry else 30.0)
        new_runs: List[Dict[str, Any]] = []
        while time.monotonic() < run_dl:
            runs_page = _s3_observation(client, f"/api/v1/projects/{pid}/runs?page_size=100", run_dl, observation_errors)
            if runs_page is None:
                time.sleep(poll_s)
                continue
            all_runs = runs_page.get("runs") or []
            new_runs = [r for r in all_runs if str(r.get("id") or "") not in pre_runs]
            if new_runs and all(
                str(r.get("status") or "").lower() in ("completed", "failed", "stopped", "cancelled", "canceled", "interrupted")
                for r in new_runs
            ):
                break
            time.sleep(poll_s)

        metering_agg = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "per_run": []}
        for r in new_runs:
            tid = str(r.get("trace_id") or "")
            if not tid:
                continue
            try:
                m = client.api("GET", f"/api/v1/metering/traces/{tid}?page_size=100")
                recs = m.get("records") or []
            except Exception:
                recs = []
            pt = sum(int(rec.get("prompt_tokens") or 0) for rec in recs)
            ct = sum(int(rec.get("completion_tokens") or 0) for rec in recs)
            tt = sum(int(rec.get("total_tokens") or 0) for rec in recs)
            metering_agg["calls"] += len(recs)
            metering_agg["prompt_tokens"] += pt
            metering_agg["completion_tokens"] += ct
            metering_agg["total_tokens"] += tt
            metering_agg["per_run"].append({
                "run_id": r.get("id"),
                "kind": r.get("kind"),
                "endpoint": r.get("endpoint"),
                "status": r.get("status"),
                "calls": len(recs),
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "total_tokens": tt,
            })

        final_status = "workflow_timeout" if workflow_deadline_expired else (wf_status or "unknown")
        if paused_tasks and final_status not in common.TERMINAL_WORKFLOW_STATUSES:
            final_status = "paused_stuck"
        elif pending_interactions and final_status not in common.TERMINAL_WORKFLOW_STATUSES:
            final_status = "interaction_required"

        return {
            "status": final_status,
            "requested_trajectory_hz": trajectory_hz,
            "model": model,
            "base_url": base_url,
            "prompt": use_prompt,
            "conversation_id": sid,
            "proposal_id": prop_id,
            "ttfp_s": ttfp_s,
            "e2e_wct_s": e2e_wct_s,
            "ttfm_s": phys.get("ttfm_s"),
            "workflow_id": wf_id,
            "tasks": _s3_tasks(last_view),
            "observation_errors": observation_errors,
            "prompt_submitted": prompt_submitted,
            "paused_tasks": paused_tasks,
            "reconciliation_events": reconciliation_events,
            "workflow_deadline_s": wf_timeout,
            "observed_workflow_status": wf_status,
            "pending_interactions": pending_interactions,
            "metering": metering_agg,
            "physical": phys,
        }
    except Exception as exc:
        sampler.stop()
        return {
            "status": "error",
            "model": model,
            "prompt": use_prompt,
            "elapsed_s": time.monotonic() - t0,
            "conversation_id": sid,
            "prompt_submitted": prompt_submitted,
            "proposal_id": prop_id,
            "workflow_id": wf_id,
            "ttfp_s": ttfp_s,
            "tasks": _s3_tasks(last_view),
            "observation_errors": observation_errors,
            "error": str(exc),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-A: Scheduling Latency & TTFM Benchmark")
    common.add_common_args(parser)
    parser.add_argument("--iters", type=int, default=5, help="Iterations per ability/skill condition")
    parser.add_argument("--s2-iters", type=int, default=2, help="Iterations per S2 skill condition")
    parser.add_argument("--via", choices=("pilot", "direct"), default="pilot",
                        help="Ability invocation channel: pilot (/ws/devices) or direct (18100)")
    parser.add_argument("--prepared-generation",type=int,help="Use the native load controller's already reset scene generation")
    parser.add_argument("--load", choices=("idle", "s4", "both"), default="both")
    parser.add_argument("--mode", choices=("deterministic", "live-ai", "both"), default="deterministic")
    parser.add_argument("--cpu-workers", type=int, default=4)
    parser.add_argument("--mem-burst-mb", type=int, default=256)
    parser.add_argument("--studio-pollers", type=int, default=2)
    parser.add_argument("--llm-model", default="deepseek-flash")
    parser.add_argument("--llm-base-url", default="https://api.deepseek.com/v1")
    parser.add_argument("--llm-service", default="deepseek")
    parser.add_argument("--llm-api-key-env", default="DEEPSEEK_API_KEY")
    parser.add_argument("--s3-prompt", default="")
    parser.add_argument("--verify-robot-model", action="store_true",help="Check single-robot catalog before S3 approval")
    parser.add_argument("--save-s3-trajectory", action="store_true", help="Save the live snapshot stream (target 25 Hz for the design S3 prompt, 20 Hz otherwise)")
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
        api_key = os.environ.get(args.llm_api_key_env, "").strip()
        print(f"[Exp-A] Running S3 Live-AI End-to-End prompt test (model={args.llm_model})...", flush=True)
        trajectory_path = out_dir / "s3-trajectory.jsonl" if args.save_s3_trajectory else None
        if trajectory_path is not None:
            trajectory_path.touch(exist_ok=False)
        s3_result = measure_s3_live_ai(
            client,
            model=args.llm_model,
            base_url=args.llm_base_url,
            service=args.llm_service,
            api_key=api_key,
            prompt=args.s3_prompt,
            trajectory_path=trajectory_path,
            verify_robot_model=args.verify_robot_model,
            prepared_generation=args.prepared_generation,
        )

        if args.s3_prompt==DESIGN_S3_PROMPT and trajectory_path is not None and s3_result.get("conversation_id"):
            from studio_prompt_evidence import collect
            s3_result["initial_user_message"]=collect(client,s3_result["conversation_id"],DESIGN_S3_PROMPT)
            common.write_json(out_dir/"studio-user-input.json",s3_result["initial_user_message"])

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
