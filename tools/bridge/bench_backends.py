#!/usr/bin/env python3
"""Platform A/B: Linux direct robot API versus the full StarryOS path."""

import argparse
import json
import math
from pathlib import Path
import statistics
import time
import uuid

from control_contract import SKILL, VERSION
from verify import ROBOT, ROOT, SemanticScene, require


TERMINAL = {"succeeded", "completed", "failed", "cancelled", "stopped", "error"}


def yaw_of(quaternion):
    a, b, c, d = quaternion
    return math.atan2(2 * (d * c + a * b), 1 - 2 * (b * b + c * c))


def measured_pose(scene):
    state = scene.observe()
    position = state["base_pose"]["position"]
    return (position[0] * 1000, position[1] * 1000), yaw_of(state["base_pose"]["quaternion_xyzw"])


def wait_settle(scene, timeout=5):
    previous = None
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        current = measured_pose(scene)
        if previous and math.dist(current[0], previous[0]) < 0.3:
            return current
        previous = current
        time.sleep(0.1)
    return measured_pose(scene)


def result_row(scene, backend, distance, before, yaw, started, execution_id, status):
    after, final_yaw = wait_settle(scene)
    moved = (after[0] - before[0]) * math.cos(yaw) + (after[1] - before[1]) * math.sin(yaw)
    return {
        "backend": backend,
        "execution_id": execution_id,
        "status": status,
        "commanded_mm": distance,
        "moved_mm": moved,
        "error_mm": moved - distance,
        "yaw_drift_mrad": (final_yaw - yaw) * 1000,
        "total_ms": (time.monotonic() - started) * 1000,
    }


def run_linux_direct(scene, distance):
    """Original platform baseline: issue one robot command through the Linux API."""
    before, yaw = measured_pose(scene)
    target = [before[0] + round(distance * math.cos(yaw)),
              before[1] + round(distance * math.sin(yaw))]
    command_id = "linux-direct-" + uuid.uuid4().hex
    started = time.monotonic()
    status = scene.apply_base(command_id, list(before), target, yaw)
    return result_row(scene, "linux-direct", distance, before, yaw, started,
                      command_id, status)


def run_starry_full(scene, distance):
    """Current path: Semantic execution, Pilot, bridge, StarryOS and robot API."""
    before, yaw = measured_pose(scene)
    request_key = "backend-ab-" + uuid.uuid4().hex
    started = time.monotonic()
    created = scene.api(scene.project + "/robots/" + ROBOT + "/skill-executions", {
        "skill_name": SKILL,
        "skill_version": VERSION,
        "input": {"action": "move_base", "value": distance, "backend": "starry"},
        "request_key": request_key,
    })
    execution_id = created["execution"]["id"]
    first_event = None
    final = None
    deadline = started + 180
    while time.monotonic() < deadline:
        detail = scene.api("/robot-executions/" + execution_id)
        if first_event is None and detail.get("events"):
            first_event = time.monotonic()
        final = detail["execution"]
        if final.get("status") in TERMINAL:
            break
        time.sleep(0.05)
    require(final is not None and final.get("status") in TERMINAL, "execution timed out")
    row = result_row(scene, "starry-full", distance, before, yaw, started,
                     execution_id, final["status"])
    row["first_event_ms"] = None if first_event is None else (first_event - started) * 1000
    return row


def summary(rows):
    result = {}
    for backend in ("linux-direct", "starry-full"):
        selected = [row for row in rows if row["backend"] == backend]
        result[backend] = {
            "runs": len(selected),
            "successes": sum(row["status"] in ("succeeded", "completed") for row in selected),
            "mean_total_ms": statistics.fmean(row["total_ms"] for row in selected),
            "mean_abs_error_mm": statistics.fmean(abs(row["error_mm"]) for row in selected),
        }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--distance-mm", type=int, default=50)
    parser.add_argument("--api", default="http://127.0.0.1:3000/api/v1")
    parser.add_argument("--secrets", type=Path,
                        default=Path.home() / ".local/share/semantic/configs/secrets.json")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    require(args.runs > 0 and 0 < abs(args.distance_mm) <= 125, "use 1..125 mm for one-segment A/B")
    scene = SemanticScene(args.api, args.secrets)
    rows = []
    for trial in range(args.runs):
        distance = args.distance_mm if trial % 2 == 0 else -args.distance_mm
        order = ("starry-full", "linux-direct") if trial % 2 == 0 else ("linux-direct", "starry-full")
        for backend in order:
            row = (run_linux_direct(scene, distance) if backend == "linux-direct"
                   else run_starry_full(scene, distance))
            row["trial"] = trial + 1
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    output = args.out or ROOT / "build/bench" / ("backend-ab-" + time.strftime("%Y%m%d-%H%M%S") + ".json")
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {"protocol": "linux-direct-api-vs-starry-full-v1", "rows": rows,
              "summary": summary(rows)}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("saved " + str(output))


if __name__ == "__main__":
    main()
