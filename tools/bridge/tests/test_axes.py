"""Regression coverage for restarting the axis demo after simulated hold drift."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from verify import verify_axes


class Scene:
    def __init__(self, joint=-14, gripper=2):
        self.positions = {"move_joint": joint, "move_gripper": gripper}
        self.commands = []

    def observe(self):
        return {"joints": {"left_arm_joint1": {"position": self.positions["move_joint"] / 1000}},
                "grippers": {"left": self.positions["move_gripper"] / 1000}}

    def apply_axis(self, command_id, action, before, waypoint):
        self.commands.append((action, before, waypoint))
        self.positions[action] = waypoint
        return "succeeded"


class Bridge:
    task = "axes-regression"

    def __init__(self):
        self.sequence = 0

    def next(self, action, values):
        self.sequence += 1
        return action, values

    def exchange(self, conn, request):
        action, (before, _, target, _, _) = request
        if before == target:
            return {"status": "reached"}
        limit = 75 if action == "move_joint" else 15
        waypoint = before + max(-limit, min(limit, target - before))
        return {"status": "step", "next": [waypoint, 0], "sequence": self.sequence}


class AxisRegression(unittest.TestCase):
    def test_measured_start_is_restored_after_bounded_drift(self):
        scene = Scene()
        evidence = {}
        verify_axes(scene, Bridge(), None, evidence)
        self.assertEqual(scene.positions, {"move_joint": -14, "move_gripper": 2})
        self.assertIn(("move_joint", -14, 61), scene.commands)
        self.assertIn(("move_gripper", 2, 12), scene.commands)
        self.assertEqual(len(evidence["axis_commands"]), 6)

    def test_preflight_rejects_larger_displacement_before_moving_either_axis(self):
        scene = Scene(joint=0, gripper=7)
        with self.assertRaisesRegex(RuntimeError, "left gripper"):
            verify_axes(scene, Bridge(), None, {})
        self.assertEqual(scene.commands, [])


if __name__ == "__main__":
    unittest.main()
