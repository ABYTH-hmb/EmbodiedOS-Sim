"""Resolve only immutable per-model indices once per joint. Never retain live values."""
import ast
from pathlib import Path
from postcompare_scalar_v86_r117a import stage as base_stage,swap,sha
BEFORE="""        joint_id = self._id(self.mj.mjtObj.mjOBJ_JOINT, internal)
        qpos_address = int(self.model.jnt_qposadr[joint_id])
        dof_address = int(self.model.jnt_dofadr[joint_id])
        error = target - float(self.data.qpos[qpos_address])
        actuator_id = self._optional_id(self.mj.mjtObj.mjOBJ_ACTUATOR, internal)"""
AFTER="""        address = self._joint_addresses_v87.get(internal)
        if address is None:
            joint_id = self._id(self.mj.mjtObj.mjOBJ_JOINT, internal)
            qpos_address = int(self.model.jnt_qposadr[joint_id])
            dof_address = int(self.model.jnt_dofadr[joint_id])
            actuator_id = self._optional_id(self.mj.mjtObj.mjOBJ_ACTUATOR, internal)
            self._joint_addresses_v87[internal] = (qpos_address, dof_address, actuator_id)
        else:
            qpos_address, dof_address, actuator_id = address
            self._address_hits_v87 += 1
        error = target - float(self.data.qpos[qpos_address])"""
def instrument(src):
    src=swap(src,"        self._interior_v86 = self._boundary_v86 = 0","        self._joint_addresses_v87 = {}\n        self._address_hits_v87 = 0\n        self._interior_v86 = self._boundary_v86 = 0")
    src=swap(src,BEFORE,AFTER)
    src=swap(src,"clamp=[self._interior_v86,self._boundary_v86])","clamp=[self._interior_v86,self._boundary_v86],addresses=[self._address_hits_v87,len(self._joint_addresses_v87)])")
    ast.parse(src)
    return src
def stage(w,overlay,job):
    ev=base_stage(w,overlay,job)
    path=overlay/'plugin_mujoco/native/backend.py'
    assert sha(path)==ev['after']
    path.write_text(instrument(path.read_text()))
    return dict(ev,address_parent=ev['after'],after=sha(path),address_adapter=sha(Path(__file__)),index_scope="one_backend_one_model")
