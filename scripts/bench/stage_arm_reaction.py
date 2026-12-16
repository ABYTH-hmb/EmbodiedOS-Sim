"""Transient runtime variant, joint feedback only. Preserve the native contact path."""
import ast
from pathlib import Path
from stage_load_probe import sha, once


def stage(overlay):
    path = overlay / "plugin_mujoco/native/backend.py"
    before = sha(path)
    src = path.read_text()
    key = "        self._initial_qpos = self.data.qpos.copy()"
    src = once(src, key, """        self._reaction_history = {}
        self._closed_at_rest = set()
        self._support_torso = {
            binding.prefix + joint
            for binding in self.build.robots
            for joint in self._profiles[binding.robot_id].joint_groups.get("torso", ())
        }
        self._reaction_names = {
            binding.prefix + joint
            for binding in self.build.robots
            for group in ("left_arm", "right_arm", "torso")
            for joint in self._profiles[binding.robot_id].joint_groups.get(group, ())
        }
""" + key)
    key = "            self._gripper_targets.clear()"
    src = once(src, key, key+"\n            self._reaction_history.clear()\n            self._closed_at_rest.clear()")
    key = "            stable_tool_targets: dict[str, dict[str, float]] = {}"
    src = once(src, key, """            self._closed_at_rest.discard(robot_id)
            for name in list(self._reaction_history):
                if self._joint_robot_ids.get(name)==robot_id:
                    del self._reaction_history[name]
""" + key)
    key = '            if command.type == "base_trajectory":'
    src = once(src, key, """            if command.type != "gripper_command" or not target.get("close_until_contact"):
                self._closed_at_rest.discard(robot_id)
""" + key)
    key = """                    "contact_latched": contact_latched,
                }
                errors = ["""
    src = once(src, key, """                    "contact_latched": contact_latched,
                }
                if close_until_contact and contact_latched and len(mapping.gripper_tools) == 2 and all(
                        self._gripper_targets[robot_id].get(arm, {}).get("contact_latched")
                        for arm in mapping.gripper_tools):
                    self._closed_at_rest.add(robot_id)
                else:
                    self._closed_at_rest.discard(robot_id)
                errors = [""")
    key = "            feedforward = (\n                float(self.data.qfrc_bias[dof_address])"
    insert = """            # The measured wrench and the admission checks are unchanged.
            # Limit rapid reaction changes at a fixed, loaded upper-body target.
            # Never keep compensation across lost support, reset, or an explicit stop.
            if internal in self._reaction_names and control_limit is None:
                if not holding_load or not self._load_support_latched.get(robot_id):
                    self._reaction_history.pop(internal, None)
                else:
                    # Leave a small fraction of the physical reaction uncompensated
                    # until the next command. Do not move any position setpoint.
                    if robot_id in self._closed_at_rest and internal in self._support_torso:
                        constraint *= 0.95
                    previous = self._reaction_history.get(internal)
                    now = float(self.data.time)
                    if previous is not None and previous[1] == target:
                        elapsed = now - previous[0]
                        if 0 <= elapsed <= self.timestep * 1.01:
                            weight = elapsed / (self._tool_contact_sample_period_s + elapsed)
                            constraint = previous[2] + weight * (constraint - previous[2])
                    self._reaction_history[internal] = (now, target, constraint)
"""
    src = once(src, key, insert + key)
    ast.parse(src)
    path.write_text(src)
    return dict(original=before, after=sha(path), adapter=sha(Path(__file__)),
                scope="constant_reference_upper_body_loaded", time_constant="one_tool_sample_period",
                stationary_torso_fraction=0.95)
