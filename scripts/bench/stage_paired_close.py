"""Keep the original simulator, controller, guest and safety checks. Pair only staged, committed closes."""
import ast
import hashlib
from pathlib import Path

from stage_load_probe import once, sha

SOURCE = Path(__file__).with_name("exp_d_paired_close.py")


def stage(overlay):
    api = overlay/"plugin_mujoco/api/app.py"
    before = sha(api)
    text = once(api.read_text(), "    clearance = StagedClearancePairs()", """    clearance = StagedClearancePairs()
    from .exp_d_paired_close import PairedClose
    paired = PairedClose(clearance)""")
    text = once(text, """        clearance.check_command(instance,robot_id,payload,claimed)
        result = instance.submit_command(robot_id, payload)""", """        clearance.check_command(instance,robot_id,payload,claimed)
        result = paired.accept(instance,robot_id,payload,arrival_ns) if claimed else None
        if result is None:
            clearance.check_command(instance,robot_id,payload,claimed)
            result = instance.submit_command(robot_id, payload)""")
    text = once(text, "        return _active(request).command(robot_id, command_id)", """        instance = _active(request)
        result = instance.command(robot_id, command_id)
        paired.observe(instance, robot_id, result)
        return result""")
    ast.parse(text)
    core = overlay/"plugin_mujoco/runtime/instance.py"
    assert "self._condition = threading.Condition(threading.RLock())" in core.read_text()
    assert "self._command_started_monotonic[key] = self.components.physics.sim_time" in core.read_text()
    with api.with_name(SOURCE.name).open("xb") as fp:
        fp.write(SOURCE.read_bytes())
    api.write_text(text)
    return dict(before=before,after=sha(api),runtime=sha(core),adapter=sha(SOURCE),
                entry=sha(Path(__file__)),physics=sha(overlay/"plugin_mujoco/native/backend.py"))
