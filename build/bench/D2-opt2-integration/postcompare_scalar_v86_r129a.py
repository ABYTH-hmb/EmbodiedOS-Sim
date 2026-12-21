"""Scalar interior check in the private v85 host. Keep NumPy on all boundaries."""
import ast
from pathlib import Path
from postcompare_shoulder_v85_r129a import swap,sha,stage as base_stage
OLD='''                low, high = self.model.actuator_ctrlrange[actuator_id]
                control = float(np.clip(control, low, high))'''
NEW='''                low, high = self.model.actuator_ctrlrange[actuator_id]
                if low < control < high:
                    control = float(control)
                    self._interior_v86 += 1
                else:
                    control = float(np.clip(control, low, high))
                    self._boundary_v86 += 1'''
def instrument(src):
    src=swap(src,"        self._reference_hits_v85 = dict(left=0,right=0)","        self._interior_v86 = self._boundary_v86 = 0\n        self._reference_hits_v85 = dict(left=0,right=0)")
    src=swap(src,OLD,NEW)
    src=swap(src,"shoulder=dict(self._reference_hits_v85))","shoulder=dict(self._reference_hits_v85),clamp=[self._interior_v86,self._boundary_v86])")
    ast.parse(src)
    return src
def stage(w,overlay,job):
    cfg=base_stage(w,overlay,job)
    path=overlay/'plugin_mujoco/native/backend.py'
    assert sha(path)==cfg['after']
    path.write_text(instrument(path.read_text()))
    return dict(cfg,scalar_parent=cfg['after'],after=sha(path),scalar_adapter=sha(Path(__file__)),saturation="strict_interior_v86")
