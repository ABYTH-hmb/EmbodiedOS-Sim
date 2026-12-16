"""Optional pre-contact setpoint slew for isolated, matched Exp-D controller trials."""
import ast
from pathlib import Path
from stage_load_probe import sha, once

RATE_M_S = 0.10


def stage(overlay):
    path = overlay / "plugin_mujoco/native/backend.py"
    before = sha(path)
    text = path.read_text()
    anchor = '                self._gripper_targets[robot_id][side] = {\n                    "command_id": command.command_id,'
    added = f"""                # Limit reference travel only until the first clamp observation.
                # Keep the profile preload, latch, force limit and sensor path intact.
                ramping = False
                if close_until_contact and tool is not None and previous_target and not contact_seen:
                    origin = float(previous_target["position"])
                    if not same_command:
                        actual = sum(
                            self._public_joint_position(binding, name) for name in joint_names
                        ) / len(joint_names)
                        origin = min(origin, actual)
                    requested = effective_opening
                    effective_opening = max(requested, origin - {RATE_M_S!r} * self.timestep)
                    ramping = effective_opening > requested
"""
    text = once(text, anchor, added + anchor)
    text = once(text, "or (not contact_seen and not require_contact and reached_target)",
                "or (not ramping and not contact_seen and not require_contact and reached_target)")
    ast.parse(text)
    path.write_text(text)
    return dict(original=before, after=sha(path), adapter=sha(Path(__file__)),
                scope="before_first_clamp_observation", rate_m_s=RATE_M_S)
