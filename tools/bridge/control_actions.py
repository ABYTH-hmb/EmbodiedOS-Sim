"""Execute bounded StarryOS decisions against the live Semantic scene."""

import math
import time

from control_contract import MOTION_TIMEOUT_SECONDS, WIRE_POSITION_LIMIT
from verify import require
from vision import command_yaw, require_fresh_vision, yaw_delta


def execute(scene, bridge, conn, vision, action, value, evidence):
    timings = evidence.setdefault("timings_ns", {})
    timings["control_started"] = time.time_ns()
    origin, yaw0 = scene.pose()
    timings["initial_state_ready"] = time.time_ns()
    command_ids = []
    deadline = time.monotonic() + (42 if action == "center_green" else MOTION_TIMEOUT_SECONDS)

    def check_running():
        require(not scene.cancel.is_set(), "motion cancelled")
        require(time.monotonic() < deadline, "StarryOS action timed out")

    def requested(kind, values, tolerance=None):
        check_running()
        started = time.time_ns()
        result = bridge.exchange(conn, bridge.next(kind, values, tolerance=tolerance))
        evidence.setdefault("decision_intervals_ns", []).append({
            "action": kind, "started": started, "finished": time.time_ns()
        })
        return result

    def id_for(result):
        command_id = "{}-{}".format(bridge.task, result["sequence"])
        command_ids.append(command_id)
        return command_id

    if action == "hold":
        receipt = requested("hold", [0, 0, 0, 0, 0])
        require(receipt["status"] == "holding" and receipt["next"] == [0, 0], "guest did not hold")
        scene.hold()
        require(scene.observe()["in_hold"], "simulator did not hold")
    elif action == "center_green":
        while True:
            check_running()
            receipt, frame = vision.request(scene, bridge, conn)
            evidence.setdefault("vision", []).append(frame)
            frame["guest"] = receipt
            status = receipt["status"]
            require(status in ("vision_turn", "vision_aligned"), "guest camera decision: " + status)
            if status == "vision_aligned":
                require_fresh_vision(receipt, frame)
                require(receipt["next"] == [0, 0], "unexpected aligned motion")
                break
            delta, unused = receipt["next"]
            require(unused == 0 and 0 < abs(delta) <= 240, "guest visual turn outside limit")
            xy, before = scene.pose()
            require_fresh_vision(receipt, frame)
            command_yaw(scene, id_for(receipt), xy, before, before + delta / 1000)
            after_xy, after = scene.pose()
            require(math.dist(xy, after_xy) <= 15 and abs(yaw_delta(after, before) * 1000 - delta) <= 35,
                    "visual turn disagrees with guest decision")

    else:
        if action == "move_base":
            target = [origin[0] + round(value * math.cos(yaw0)), origin[1] + round(value * math.sin(yaw0))]
            kind, limit, tolerance = "move_target", 125, 20

            def observe():
                return scene.pose()[0]

            def apply(cid, before, waypoint):
                return scene.apply_base(cid, before, waypoint, yaw0)
        elif action == "turn_base":
            target = [value, 0]
            kind, limit, tolerance = "turn_yaw", 160, 15
            last_yaw, turned = yaw0, 0.0

            def observe():
                nonlocal last_yaw, turned
                yaw = scene.pose()[1]
                turned += yaw_delta(yaw, last_yaw)
                last_yaw = yaw
                return [round(turned * 1000), 0]

            def apply(cid, before, waypoint):
                xy, yaw = scene.pose()
                return command_yaw(scene, cid, xy, yaw, yaw + (waypoint[0] - before[0]) / 1000)
        else:
            target = [value, 0]
            joint = action == "left_joint"
            kind, limit, tolerance = ("move_joint", 75, 8) if joint else ("move_gripper", 15, 2)
            require(not scene.observe().get("holding_object"), "axis command requires an empty gripper")

            def observe():
                robot = scene.observe()
                val = robot["joints"]["left_arm_joint1"]["position"] if joint else robot["grippers"]["left"]
                return [round(val * 1000), 0]

            def apply(cid, before, waypoint):
                return scene.apply_axis(cid, kind, before[0], waypoint[0])

        require(all(abs(position) <= WIRE_POSITION_LIMIT for position in target),
                "target is outside the guest position encoding")
        before = observe()
        tolerance = min(tolerance, max(1, int(math.dist(before, target)) // 4))
        while True:
            before = observe()
            receipt = requested(kind, before + target + [0], tolerance)
            if receipt["status"] == "reached":
                require(math.dist(before, target) <= tolerance, "guest reached outside tolerance")
                break
            waypoint = receipt["next"]
            require(receipt["status"] == "step" and 0 < math.dist(before, waypoint) <= limit
                    and math.dist(waypoint, target) < math.dist(before, target)
                    and (action == "move_base" or waypoint[1] == 0), "guest waypoint outside motion contract")
            command_started = time.time_ns()
            require(apply(id_for(receipt), before, waypoint) == "succeeded", "physical command failed")
            evidence.setdefault("physical_intervals_ns", []).append({
                "started": command_started, "finished": time.time_ns(), "waypoint": waypoint
            })
            settle = time.monotonic() + 3
            after = observe()
            while math.dist(after, waypoint) > tolerance and time.monotonic() < settle:
                check_running()
                time.sleep(0.1)
                after = observe()
            require(math.dist(after, waypoint) <= tolerance
                    and math.dist(after, target) < math.dist(before, target), "physical feedback disagrees with waypoint")
            evidence.setdefault("feedback", []).append({"before": before, "target": target, "after": after})

    check_running()
    xy, yaw = scene.pose()
    robot = scene.observe()
    timings["final_state_ready"] = time.time_ns()
    observed = {
        "base_xy_mm": xy, "base_yaw_mrad": round(yaw * 1000),
        "left_joint_mrad": round(robot["joints"]["left_arm_joint1"]["position"] * 1000),
        "left_gripper_mm": round(robot["grippers"]["left"] * 1000),
    }
    if action == "center_green":
        observed["green_center_px"] = receipt["vision"]["center"]
    if action == "turn_base":
        observed["base_turn_mrad"] = observe()[0]
    timings["control_finished"] = time.time_ns()
    return {"guest_task_id": receipt["task_id"], "guest_sequence": receipt["sequence"],
            "action": action, "value": value, "observed": observed, "command_ids": command_ids}
