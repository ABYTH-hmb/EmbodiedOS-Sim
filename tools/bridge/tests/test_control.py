"""Keep model output and Semantic execution authorization separate."""
from pathlib import Path
import math
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from threading import Event

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control_actions import execute
from control_contract import validate_control, validate_execution
from decision_backends import LinuxDecisionBackend
from serve_control import Controller
from verify import ROBOT, SemanticScene


class ControlInput(unittest.TestCase):
    def test_commands_use_explicit_units_and_limits(self):
        self.assertEqual(validate_control({"action": "move_base", "value": -80}), ("move_base", -80))
        self.assertEqual(validate_control({"action": "turn_base", "value": 209}), ("turn_base", 209))
        self.assertEqual(validate_control({"action": "center_green"}), ("center_green", None))
        for payload in ({"action": "hold", "value": 0}, {"action": "left_gripper", "value": 40},
                        {"action": "turn_base", "value": "209"}, {"action": "left_gripper", "value": True},
                        {"action": "left_joint", "value": 10, "shell": "echo"},
                        {"action": "place_object"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_control(payload)

    def test_backend_is_explicit_and_defaults_to_starry(self):
        self.assertEqual(validate_execution({"action": "move_base", "value": 50}),
                         ("move_base", 50, "starry"))
        self.assertEqual(validate_execution({"action": "move_base", "value": 50, "backend": "linux"}),
                         ("move_base", 50, "linux"))
        with self.assertRaises(ValueError):
            validate_execution({"action": "move_base", "value": 50, "backend": "other"})

    def test_linux_backend_matches_guest_waypoint_policy(self):
        backend = LinuxDecisionBackend()
        backend.task = "linux-test"
        first = backend.exchange(None, backend.next("move_target", [0, 0, 300, 0, 0]))
        self.assertEqual((first["status"], first["next"]), ("step", [125, 0]))
        final = backend.exchange(None, backend.next("move_target", [295, 0, 300, 0, 0]))
        self.assertEqual((final["status"], final["next"]), ("reached", [295, 0]))

    def test_demo_ranges_do_not_restrict_approved_motion(self):
        for action, value in (("move_base", 800), ("move_base", 10),
                              ("turn_base", 1571), ("turn_base", -6283),
                              ("left_joint", -300), ("left_gripper", 30)):
            with self.subTest(action=action, value=value):
                self.assertEqual(validate_control({"action": action, "value": value}), (action, value))

    def test_conflicting_input_cannot_use_a_valid_execution(self):
        scene = Mock()
        with TemporaryDirectory() as directory:
            controller = Controller(scene, Mock(), Mock(), Mock(), Path(directory))
            controller.authorize = Mock(return_value={"status": "running",
                                                       "input": {"action": "move_base", "value": 80}})
            with self.assertRaisesRegex(ValueError, "approved input"):
                controller.run("redacted", {"action": "move_base", "value": 120})
            scene.observe.assert_not_called()
            self.assertEqual(list(Path(directory).iterdir()), [])


class ControllerSafety(unittest.TestCase):
    def controller(self, directory):
        scene = Mock(cancel=Event())
        scene.scene_id = "scene-test"
        scene.generation = 1
        scene.observe.return_value = {"in_hold": True}
        bridge = Mock(task="test-task")
        controller = Controller(scene, bridge, Mock(), Mock(), Path(directory))
        controller.authorize = Mock(return_value={
            "id": "rex-test", "status": "running", "project_id": "project",
            "run_id": None, "input": {"action": "move_base", "value": 50},
        })
        return controller, scene

    def test_success_does_not_issue_redundant_hold(self):
        with TemporaryDirectory() as directory:
            controller, scene = self.controller(directory)
            with patch("serve_control.execute", return_value={
                    "guest_task_id": "task", "guest_sequence": 1,
                    "action": "move_base", "value": 50, "observed": {},
                    "command_ids": ["command-1"]}):
                result = controller.run("rex-test", {"action": "move_base", "value": 50})
            self.assertEqual(result["command_ids"], ["command-1"])
            scene.hold.assert_not_called()
            evidence = __import__("json").loads((Path(directory) / "rex-test.json").read_text())
            self.assertTrue(evidence["successful_hold_skipped"])
            self.assertFalse(evidence["confirmed_hold"])

    def test_failure_holds_and_confirms_safe_state(self):
        with TemporaryDirectory() as directory:
            controller, scene = self.controller(directory)
            with patch("serve_control.execute", side_effect=RuntimeError("motion failed")):
                result = controller.run("rex-test", {"action": "move_base", "value": 50})
            self.assertIn("motion failed", result["error"])
            scene.hold.assert_called_once_with()
            evidence = __import__("json").loads((Path(directory) / "rex-test.json").read_text())
            self.assertTrue(evidence["confirmed_hold"])


class MotionRegression(unittest.TestCase):
    def test_relative_turn_accumulates_measured_motion_through_a_full_rotation(self):
        scene = Mock(cancel=Event())
        yaw = 3.12

        def current_pose():
            return [0, 0], math.atan2(math.sin(yaw), math.cos(yaw))

        def apply(_, kind, control):
            nonlocal yaw
            self.assertEqual(kind, "base_trajectory")
            yaw = control["points"][-1]["positions"]["yaw"]
            return "succeeded"

        scene.pose.side_effect = current_pose
        scene.apply.side_effect = apply
        scene.observe.return_value = {"joints": {"left_arm_joint1": {"position": 0}}, "grippers": {"left": 0}}
        bridge = Mock(task="turn")
        bridge.next.side_effect = lambda name, args, tolerance: (name, args, tolerance)

        def reply(_, request):
            name, (before, _, target, _, _), tolerance = request
            self.assertEqual(name, "turn_yaw")
            error = target - before
            done = abs(error) <= tolerance
            step = max(-160, min(160, error))
            return {"status": "reached" if done else "step", "next": [before + step, 0],
                    "sequence": bridge.exchange.call_count, "task_id": bridge.task}

        bridge.exchange.side_effect = reply
        result = execute(scene, bridge, None, None, "turn_base", 6283, {})
        self.assertLessEqual(abs(result["observed"]["base_turn_mrad"] - 6283), 15)
        self.assertGreater(len(result["command_ids"]), 8)


class SceneBinding(unittest.TestCase):
    def test_rebinding_resolves_new_active_scene_and_rejects_old_project(self):
        scene = object.__new__(SemanticScene)
        project = {"id": "old", "is_active": True}
        snapshot = {"instance_id": "one", "generation": 1, "state": "running",
                    "scene_key": "palletizing_depalletizing_tote_v1"}

        def api(route):
            if route == "/projects":
                return {"projects": [project]}
            self.assertTrue(route.startswith("/projects/" + project["id"] + "/simulation/"))
            if route.endswith("/simulation/snapshot"):
                return {"simulation": {"instance": snapshot}}
            self.assertIn("/instances/" + snapshot["instance_id"] + "/", route)
            return {"snapshot": {"robots": [{"robot_id": ROBOT, "generation": snapshot["generation"]}]}}

        scene.api = api
        scene.bind("old")
        project["id"], snapshot["instance_id"], snapshot["generation"] = "new", "two", 2
        with self.assertRaisesRegex(RuntimeError, "active project"):
            scene.bind("old")
        scene.bind("new")
        self.assertEqual((scene.scene_id, scene.generation), ("two", 2))
        self.assertEqual(scene.observe()["robot_id"], ROBOT)


if __name__ == "__main__":
    unittest.main()
