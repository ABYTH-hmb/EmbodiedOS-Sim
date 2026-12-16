"""Per-trial contact preload with bounded advance from the previous command."""
import ast
from pathlib import Path
from stage_load_probe import sha, once

PRELOAD_M_S = 0.025


def stage(overlay):
    path = overlay / "plugin_mujoco/native/backend.py"
    before = sha(path)
    src = path.read_text()
    # Only in the active clamp observation branch. Reuse the measured deficit
    # and profile force floor. Never manufacture a positive contact or a latch.
    original = """                    if contact_latched and previous_target.get("contact_latched"):
                        effective_opening = previous_preload_target
                    else:
                        effective_opening = max(
                            opening,
                            min(previous_preload_target, current_opening - preload),
                        )"""
    replacement = f"""                    if contact_latched:
                        effective_opening = max(opening, min(previous_preload_target, current_opening))
                    else:
                        reference = float(previous_target["position"]) if same_command else current_opening
                        increment = min(preload, {PRELOAD_M_S!r} * self.timestep)
                        effective_opening = max(opening, reference - increment)"""
    src = once(src, original, replacement)
    ast.parse(src)
    path.write_text(src)
    return dict(original=before, after=sha(path), adapter=sha(Path(__file__)),
                scope="clamp_contact_before_profile_latch", rate_m_s=PRELOAD_M_S)
