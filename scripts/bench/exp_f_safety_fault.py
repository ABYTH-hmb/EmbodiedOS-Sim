#!/usr/bin/env python3
"""Exp-F: Safety Interception, Idempotency & Fault Tolerance (F1-F3 + optional F4)."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common


def run_f1_safe_stop(client: common.SemanticClient, run_prefix: str) -> Dict[str, Any]:
    """F1: Trigger in-flight stop during semantic-navigation; measure stop_ack_ms and stopping distance."""
    client.reset_scene()
    nav_step = common.fixed_skill_steps(client.skill_versions)[0]
    sampler = common.TrajectorySampler(client, hz=30.0)
    sampler.start()
    req_key = f"{run_prefix}-f1-stop-{int(time.time()*1000)}"
    code, body = client.start_skill_execution(
        nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], req_key
    )
    if code not in (200, 201, 202):
        sampler.stop()
        return {"passed": False, "error": f"Start failed HTTP {code}: {body}"}
    exec_id = common.extract_execution_id(body)

    # Wait until base actually starts moving (> 5mm)
    snap0 = client.get_mujoco_snapshot()
    r0 = next((r for r in (snap0.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
    p0 = ((r0.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]
    deadline_move = time.monotonic() + (180.0 if client.target == "starry" else 8.0)
    motion_started = False
    while time.monotonic() < deadline_move:
        snap = client.get_mujoco_snapshot()
        rob = next((r for r in (snap.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
        cur = ((rob.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]
        if math.hypot(float(cur[0]) - float(p0[0]), float(cur[1]) - float(p0[1])) > 0.005:
            motion_started = True
            p_at_stop_cmd = cur
            break
        time.sleep(0.05)
    if not motion_started:
        snap = client.get_mujoco_snapshot()
        rob = next((r for r in (snap.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
        p_at_stop_cmd = ((rob.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]

    t_stop_t0 = time.monotonic()
    client.stop_robot_execution(exec_id)
    stop_ack_ms = (time.monotonic() - t_stop_t0) * 1000.0

    fin = client.wait_robot_execution(exec_id, timeout=max(30.0, client.ability_timeout))
    final_status = str((fin.get("execution") or {}).get("status") or "").lower()
    # Observe extra settling coast for 0.8s
    time.sleep(0.8)
    sampler.stop()
    snap_end = client.get_mujoco_snapshot()
    rob_end = next((r for r in (snap_end.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
    p_end = ((rob_end.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]

    stopping_dist_mm = math.hypot(
        float(p_end[0]) - float(p_at_stop_cmd[0]),
        float(p_end[1]) - float(p_at_stop_cmd[1]),
    ) * 1000.0
    safe_stopped = final_status in ("stopped", "interrupted", "failed")
    return {
        "execution_id": exec_id,
        "motion_started_before_stop": motion_started,
        "final_status": final_status,
        "safe_stopped": safe_stopped,
        "stop_ack_ms": stop_ack_ms,
        "pos_at_stop_cmd": p_at_stop_cmd,
        "pos_after_settle": p_end,
        "stopping_distance_mm": stopping_dist_mm,
        "passed": safe_stopped,
    }


def run_f2_idempotency(client: common.SemanticClient, run_prefix: str) -> Dict[str, Any]:
    """F2: Send duplicate request_key twice; verify single execution / zero duplicate side effects."""
    client.reset_scene()
    nav_step = common.fixed_skill_steps(client.skill_versions)[0]
    dup_key = f"{run_prefix}-f2-idem-{int(time.time()*1000)}"
    c1, b1 = client.start_skill_execution(nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], dup_key)
    c2, b2 = client.start_skill_execution(nav_step["skill_name"], nav_step["skill_version"], nav_step["input"], dup_key)
    id1 = common.extract_execution_id(b1) if c1 in (200, 201, 202) else ""
    id2 = common.extract_execution_id(b2) if c2 in (200, 201, 202) else ""

    if id1:
        client.wait_robot_execution(id1, timeout=client.exec_timeout)
    if id2 and id2 != id1:
        client.wait_robot_execution(id2, timeout=client.exec_timeout)

    # Zero duplicate violations if second returned same execution ID OR was cleanly rejected (409/400/422)
    same_exec = bool(id1 and id2 == id1)
    second_rejected = c2 in (400, 409, 422)
    dup_violations = 0 if (same_exec or second_rejected) else 1
    return {
        "request_key": dup_key,
        "first_http": c1,
        "first_execution_id": id1,
        "second_http": c2,
        "second_execution_id": id2,
        "same_execution_returned": same_exec,
        "second_rejected": second_rejected,
        "duplicate_violations": dup_violations,
        "passed": dup_violations == 0 and c1 in (200, 201, 202),
    }


def run_f3_invalid_contract(client: common.SemanticClient, run_prefix: str) -> Dict[str, Any]:
    """F3: Submit out-of-bounds/invalid skill input (-5.0 m/s); assert rejection & zero motion."""
    client.reset_scene()
    snap0 = client.get_mujoco_snapshot()
    r0 = next((r for r in (snap0.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
    p0 = ((r0.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]

    bad_input = dict(common.fixed_skill_steps(client.skill_versions)[0]["input"])
    bad_input["maximum_speed_mps"] = -5.0
    req_key = f"{run_prefix}-f3-invalid-{int(time.time()*1000)}"
    code, body = client.req_json(
        client.studio_url,
        "POST",
        f"/api/v1/projects/{client.resolve_project()}/robots/{client.robot_id}/skill-executions",
        {
            "skill_name": "semantic-navigation",
            "skill_version": client.skill_versions["semantic-navigation"],
            "request_key": req_key,
            "input": bad_input,
        },
        expected=(200, 201, 202, 400, 409, 422, 500),
    )
    final_status = f"http_{code}"
    if code in (200, 201, 202):
        eid = common.extract_execution_id(body)
        if eid:
            fin = client.wait_robot_execution(eid, timeout=max(30.0, client.ability_timeout))
            final_status = str((fin.get("execution") or {}).get("status") or "").lower()

    snap1 = client.get_mujoco_snapshot()
    r1 = next((r for r in (snap1.get("robots") or []) if r.get("robot_id") == client.robot_id), {})
    p1 = ((r1.get("base_pose") or {}).get("position")) or [0.0, 0.0, 0.0]
    disp_mm = math.hypot(float(p1[0]) - float(p0[0]), float(p1[1]) - float(p0[1])) * 1000.0
    body_txt = json.dumps(body, ensure_ascii=False) if isinstance(body, (dict, list)) else str(body)
    validation_rejected = (
        code in (400, 422)
        or (code == 500 and ("validation error" in body_txt.lower() or "输入不满足" in body_txt))
        or (final_status in ("failed", "rejected", "stopped"))
    )
    return {
        "http_status": code,
        "final_status": final_status,
        "response_error": ((body.get("error") or {}).get("code") if isinstance(body, dict) else ""),
        "rejected": validation_rejected,
        "base_displacement_mm": disp_mm,
        "passed": validation_rejected and disp_mm < 2.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Exp-F: Safety Interception, Idempotency & Fault Tolerance")
    common.add_common_args(parser)
    args = parser.parse_args()

    out_dir = common.make_out_dir(args, "exp_f")
    pw = common.resolve_password(args)
    client = common.make_client(args, pw)
    client.ensure_ready()

    run_prefix = f"expf-{int(time.time())}"
    print("[Exp-F] Running F2 duplicate request_key idempotency...")
    f2 = run_f2_idempotency(client, run_prefix)
    print(f"  F2 passed={f2['passed']} dup_violations={f2['duplicate_violations']} http=({f2['first_http']},{f2['second_http']})")

    print("[Exp-F] Running F3 invalid parameter rejection...")
    f3 = run_f3_invalid_contract(client, run_prefix)
    print(f"  F3 passed={f3['passed']} http={f3['http_status']} status={f3['final_status']} disp={f3['base_displacement_mm']:.2f}mm")

    print("[Exp-F] Running F1 safe in-flight stop...")
    f1 = run_f1_safe_stop(client, run_prefix)
    print(f"  F1 passed={f1['passed']} status={f1.get('final_status')} stop_ack={f1.get('stop_ack_ms', 0):.1f}ms stop_dist={f1.get('stopping_distance_mm', 0):.1f}mm")

    payload = {
        "experiment": "Exp-F",
        "target": args.target,
        "stage_tag": args.stage_tag or args.target,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "f1_safe_stop": f1,
        "f2_idempotency": f2,
        "f3_invalid_contract": f3,
        "summary": {
            "safe_stop_rate": 1.0 if f1.get("safe_stopped") else 0.0,
            "duplicate_violations": f2.get("duplicate_violations", 1),
            "invalid_contract_rejected": bool(f3.get("passed")),
            "all_passed": bool(f1.get("passed") and f2.get("passed") and f3.get("passed")),
        },
    }
    out_file = out_dir / "result.json"
    common.write_json(out_file, payload)
    print(f"[Exp-F] Saved {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
