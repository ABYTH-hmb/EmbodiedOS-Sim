"""Opt-in sampling on an ephemeral host copy. No added controller or modified solver parameter."""
import ast
from pathlib import Path
from stage_load_probe import sha, once

SOURCE = Path(__file__).with_name("exp_d_step_trace.py")


def stage(overlay):
    path = overlay/"plugin_mujoco/native/backend.py"
    before = sha(path)
    original = path.read_text()
    init = "        from .exp_d_step_trace import StepTrace\n        self._step_trace = StepTrace()\n"
    src = once(original,"        self._tool_contact_sample_period_s = 0.004\n",init+"        self._tool_contact_sample_period_s = 0.004\n")
    src = once(src,"            self.mj.mj_resetData(self.model, self.data)",
               "            self._step_trace = type(self._step_trace)()\n            self.mj.mj_resetData(self.model, self.data)")
    src = once(src,"            if float(self.data.time) + 1e-12 >= self._next_tool_contact_sample_time:",
               "            _trace_updated = False\n            if float(self.data.time) + 1e-12 >= self._next_tool_contact_sample_time:")
    src = once(src, """                    float(self.data.time) + self._tool_contact_sample_period_s
                )""","""                    float(self.data.time) + self._tool_contact_sample_period_s
                )
                _trace_updated = True
            self._step_trace.sampled(self, _trace_updated)""")
    src = once(src, """                observed_at=utc_now(),
                base_pose=base_pose,""", """                observed_at=self._step_trace.observed(utc_now(),robot_id,generation),
                base_pose=base_pose,""")
    tap = "            self.data.ctrl[actuator_id] = control\n"
    src = once(src, tap, tap + """            if internal in self._step_trace.drives:
                self._step_trace.drives[internal] = (
                    self.data.qfrc_constraint[dof_address], constraint,
                    self.data.qvel[dof_address], error, control, holding_load)
""")
    ast.parse(src)
    with path.with_name(SOURCE.name).open("xb") as out:
        out.write(SOURCE.read_bytes())
    path.write_text(src)
    return dict(original=before, observed=sha(path), hook=sha(SOURCE), adapter=sha(Path(__file__)), diagnostic_only=True)
