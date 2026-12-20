"""Private host only. A bounded, dissipative derivative term for loaded shoulder tracking."""
from pathlib import Path
from postcompare_reference_v84_r129a import stage as original,sha
import ast
def swap(s,a,b):
    assert s.count(a)==1
    return s.replace(a,b)
DEF="""
    @staticmethod
    def _shoulder_term_v85(error, measured, reference):
        # Relieve only opposing damping for a lagging joint moving in the commanded direction.
        if measured * reference <= 0 or error * reference <= 0:
            return 0.0
        return 0.25 * (measured if abs(measured) < abs(reference) else reference)

"""
ARM="""                    shoulder = internal.endswith(('left_arm_joint1','right_arm_joint1'))
                    rate = 0.0
                    if shoulder and previous is not None:
                        interval = now - previous[0]
                        if interval == 0.0 and target == previous[1]:
                            rate = previous[3]
                        elif self.timestep * 0.99 <= interval <= self.timestep * 1.01:
                            rate = (target - previous[1]) / interval
                        if rate:
                            relief = self._shoulder_term_v85(error, float(self.data.qvel[dof_address]), rate)
                            if relief:
                                side = 'left' if internal.endswith('left_arm_joint1') else 'right'
                                self._reference_hits_v85[side] += 1
                    self._reaction_history[internal] = (now, target, constraint, rate)
"""
def instrument(src):
    src=swap(src,'        self._reaction_history = {}',"        self._reference_hits_v85 = dict(left=0,right=0)\n        self._reaction_history = {}")
    src=swap(src,'    def _drive_joint(',DEF+'    def _drive_joint(')
    key='            if internal in self._reaction_names and control_limit is None:'
    src=swap(src,key,'            relief = 0.0\n'+key)
    src=swap(src,'                    self._reaction_history[internal] = (now, target, constraint)\n',ARM)
    src=swap(src,'control = error * kp - float(self.data.qvel[dof_address]) * kd + feedforward','control = error * kp - (float(self.data.qvel[dof_address]) - relief) * kd + feedforward')
    src=swap(src,'actual=measured,reference=dict(positions))','actual=measured,reference=dict(positions),shoulder=dict(self._reference_hits_v85))')
    ast.parse(src)
    return src
def stage(w,overlay,job):
    base=original(w,overlay,job)
    path=overlay/'plugin_mujoco/native/backend.py'
    assert sha(path)==base['after']
    path.write_text(instrument(path.read_text()))
    return dict(base,observed_parent=base['after'],after=sha(path),shoulder_adapter=sha(Path(__file__)),reference_damping_fraction=0.25)
