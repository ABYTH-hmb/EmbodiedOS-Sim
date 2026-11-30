"""Decision backends used to compare Linux and StarryOS on one platform path."""

import json
import math
import time

from verify import packet, require


class LinuxDecisionBackend:
    """Run the same bounded waypoint policy in the host Linux bridge.

    This backend intentionally shares the Semantic Skill, bridge, command and
    MuJoCo paths with the StarryOS backend.  Only the decision location differs.
    """

    requires_guest = False

    def __init__(self):
        self.sequence = 0
        self.task = "linux-unassigned"
        self.evidence = {"exchanges": []}

    def next(self, action, values, ttl=2500, tolerance=None, fields=None):
        self.sequence += 1
        return packet(self.task, self.sequence, action, values, ttl, tolerance, fields)

    def exchange(self, _conn, data, split=False):
        require(not split, "split frames are only a protocol test feature")
        started = time.monotonic()
        request = json.loads(data[4:])
        values = request["arguments"]
        action = request["action"]
        before = values[:2]
        target = values[2:4]
        status, waypoint = self._plan(action, before, target, bool(values[4]), request.get("tolerance"))
        response = {
            "type": "result",
            "version": 1,
            "task_id": request["task_id"],
            "sequence": request["sequence"],
            "status": status,
            "next": waypoint,
            "decisions": self.sequence,
        }
        finished = time.monotonic()
        self.evidence.setdefault("exchanges", []).append({
            "request": request,
            "response": response,
            "round_trip_ms": round((finished - started) * 1000, 3),
        })
        return response

    @staticmethod
    def _plan(action, before, target, blocked, requested_tolerance):
        if action == "hold":
            return "holding", before
        limits = {
            "move_target": (125, 20),
            "turn_yaw": (160, 15),
            "move_joint": (75, 8),
            "move_gripper": (15, 2),
        }
        require(action in limits, "Linux backend does not implement " + action)
        limit, tolerance = limits[action]
        if requested_tolerance is not None:
            tolerance = min(tolerance, requested_tolerance)
        if blocked:
            return "holding", before
        dx, dy = target[0] - before[0], target[1] - before[1]
        distance = abs(dx) + abs(dy)
        if distance <= tolerance:
            return "reached", before
        if distance > limit:
            dx = int(dx * limit / distance)
            dy = int(dy * limit / distance)
        return "step", [before[0] + dx, before[1] + dy]
