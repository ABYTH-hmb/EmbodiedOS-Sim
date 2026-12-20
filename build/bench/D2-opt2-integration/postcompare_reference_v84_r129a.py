"""Read-only diagnostic, sealed derivative of postcompare v83 joint feedback."""
import ast,hashlib
from pathlib import Path
from stage_fixed_reaction_v129a import stage as original
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
MARK='                positions, finished = _interpolate_joints(target["points"], elapsed)\n'
INSERT='''                # Use only original interpolated positions and the current integration state.
                self._trace_reference_v84(binding, mapping, command, positions, elapsed, finished)
'''
DEF='''
    def _trace_reference_v84(self, binding, mapping, command, positions, elapsed, finished):
        if not self._load_support_latched.get(binding.robot_id):
            return
        key = command.command_id
        prev = getattr(self, '_reference_last_v84', None)
        now = float(self.data.time)
        if prev and prev[0] == key and now >= prev[1] and now-prev[1] < 0.019999 and not (finished and not prev[2]):
            return
        import json, os, time
        ts = time.monotonic_ns()
        measured={n:self._public_joint_position(binding,n) for n in mapping.joint_names}
        row=dict(command=key,t_ns=ts,sim=now,elapsed=float(elapsed),finished=bool(finished),
                 actual=measured,reference=dict(positions))
        with open(os.environ['EMBODIED_V84_JOINT_TRACE'],'a',encoding='ascii')as f:
            f.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\\n')
        self._reference_last_v84 = (key,now,finished)
'''
HEAD='    def _public_joint_position('
def instrument(src):
    assert src.count(MARK)==src.count(HEAD)==1
    out=src.replace(MARK,MARK+INSERT).replace(HEAD,DEF+'\n'+HEAD)
    assert out.replace(DEF+'\n','').replace(INSERT,'')==src
    ast.parse(out)
    return out
def stage(w,overlay,job):
    ev=original(w,overlay,job)
    path=overlay/'plugin_mujoco/native/backend.py'
    assert sha(path)==ev['after']
    path.write_text(instrument(path.read_text()))
    return dict(ev,controller_without_trace=ev['after'],after=sha(path),observer=sha(Path(__file__)),trace='loaded_reference_20ms_v84')
