"""Read-only diagnostic at the end of the private native simulation's real physics step."""
import json
from pathlib import Path
import mmap
import os
import struct
import time
from uuid import uuid4

LIMIT = 100000
OBS_LIMIT = 32000
SIDE = ("hook", "clamp", "hook_n", "clamp_n", "goal_m", "hold_m", "jaw_m", "jaw_velocity",
        "jaw_actuator", "latched", "seen", "reported_hook", "reported_clamp",
        "reported_hook_n", "reported_clamp_n", "reported_support", "reported_speed")
KEYS = ("sim_s","sensor_tick","in_hold","holding","support_latch","tote_x","tote_y","tote_z","roll_q","pitch_q") + tuple(
    side+"_"+k for side in ("left","right") for k in SIDE)
ARM = ("left_arm_joint2","left_arm_joint4","right_arm_joint2","right_arm_joint4",
       "torso_joint2","torso_joint4")
FEATURES = ("reaction","compensated","velocity","error","actuator","enabled")
KEYS += ("left_hook_body_z","right_hook_body_z") + tuple(
    k+"_"+f for k in ARM for f in FEATURES)
STEP = struct.Struct("<QQQ"+"d"*len(KEYS))
READ = struct.Struct("<QQQQQ")


def storage(path, size):
    with path.open("xb+") as output:
        output.truncate(size)
        return mmap.mmap(output.fileno(), size)


class StepTrace:
    def __init__(self):
        self.active = False
        self.stopped = False
        self.i = self.j = 0
        self.drives = {}
        self.root = Path(os.environ["EMBODIED_MOTION_RECEIPTS"]).parent

    def fail(self, exc):
        self.stopped = True
        try:
            with (self.root/"contact-trace-errors.jsonl").open("a") as out:
                tb = exc.__traceback__
                while tb.tb_next:
                    tb = tb.tb_next
                out.write(json.dumps(dict(cause=type(exc).__name__, line=tb.tb_lineno, step=self.i))+"\n")
        except Exception:
            pass

    def start(self, b, rid):
        import numpy as np
        self.rid = rid
        self.wrench = np.zeros(6, dtype=float)
        self.robot = b._bindings_by_robot_id[rid]
        m = b._profiles[rid]
        self.parts = {}
        self.jaws = {}
        self.drives = {self.robot.prefix+n:None for n in ARM}
        self.hooks = []
        self.geom = {}
        obj = "tote-large-smoke"
        self.tote = b.mj.mj_name2id(b.model, b.mj.mjtObj.mjOBJ_BODY, obj)
        if self.tote < 0:
            raise KeyError(obj)
        for side_id, side in enumerate(("left","right")):
            tool = m.gripper_tools[side]
            for offset, names in enumerate((tool.hook_bodies,tool.clamp_bodies)):
                for name in names:
                    self.parts[self.robot.prefix+name] = side_id*2+offset
            body = b.mj.mj_name2id(b.model, b.mj.mjtObj.mjOBJ_BODY, self.robot.prefix+tool.hook_bodies[0])
            if body < 0:
                raise KeyError(tool.hook_bodies[0])
            self.hooks.append(body)
            self.jaws[side] = []
            for public in m.grippers[side]:
                name = self.robot.prefix+public
                jid = b.mj.mj_name2id(b.model, b.mj.mjtObj.mjOBJ_JOINT, name)
                if jid < 0:
                    raise KeyError(name)
                self.jaws[side].append((name,int(b.model.jnt_qposadr[jid]),int(b.model.jnt_dofadr[jid])))
        for geom in range(b.model.ngeom):
            body = int(b.model.geom_bodyid[geom])
            while body > 0:
                raw = b.mj.mj_id2name(b.model, b.mj.mjtObj.mjOBJ_BODY, body)
                if body == self.tote:
                    self.geom[geom] = -1
                    break
                if raw in self.parts:
                    self.geom[geom] = self.parts[raw]
                    break
                if raw in b.build.object_body_names or (raw and self.robot.prefix and raw.startswith(self.robot.prefix)):
                    break
                body = int(b.model.body_parentid[body])
        if not set(range(-1,4)).issubset(self.geom.values()):
            raise ValueError("Incomplete body map")
        folder = self.root/("contact-trace-"+uuid4().hex[:12])
        folder.mkdir()
        self.steps = storage(folder/"step.bin",LIMIT*STEP.size)
        self.reads = storage(folder/"obs.bin",OBS_LIMIT*READ.size)
        (folder/"meta.json").write_text(json.dumps(dict(robot=rid,step_s=b.timestep,sensor_period_s=b._tool_contact_sample_period_s,
             timebase="host monotonic ns and exact RobotState observed UTC us", object=obj, columns=KEYS,geom=self.geom,
             jaw_joints=self.jaws, step_struct=STEP.format,read_struct=READ.format, diagnostic_only=True),indent=2))
        self.active = True

    def sampled(self, b, updated):
        if self.stopped or self.i >= LIMIT:
            return
        try:
            if not self.active:
                if not updated:
                    return
                for robot, items in b._tool_contacts.items():
                    if any(v.get("hook_contact") or v.get("clamp_contact") for v in items.values()):
                        self.start(b,robot)
                        break
                if not self.active:
                    return
            begin = time.monotonic_ns()
            rid = self.rid
            d = b.data
            forces = [0.0]*4
            touched = [0]*4
            lookup = self.geom.get
            for index in range(d.ncon):
                contact = d.contact[index]
                a, c = lookup(int(contact.geom1)), lookup(int(contact.geom2))
                k = c if a == -1 else a if c == -1 else None
                if k is None or k < 0:
                    continue
                touched[k] = 1
                b.mj.mj_contactForce(b.model,d,index,self.wrench)
                forces[k] = max(forces[k],abs(float(self.wrench[0])))
            row = [d.time, updated, b._in_hold.get(rid,False),bool(b._holding.get(rid)),
                   b._load_support_latched.get(rid,False), *d.xpos[self.tote], *d.xquat[self.tote,1:3]]
            for offset, side in ((0,"left"),(2,"right")):
                slots = self.jaws[side]
                n = len(slots)
                observed = b._tool_contacts.get(rid,{}).get(side,{})
                target = b._gripper_targets.get(rid,{}).get(side,{})
                hold = b._hold_targets.get(rid,{})
                row.extend([*touched[offset:offset+2], *forces[offset:offset+2], target.get("position",float("nan")),
                            sum(hold.get(name,float("nan"))for name,_,_ in slots)/n,
                            sum(d.qpos[q] for _,q,_ in slots)/n,
                            sum(d.qvel[v] for _,_,v in slots)/n,
                            sum(d.qfrc_actuator[v] for _,_,v in slots)/n,
                            bool(target.get("contact_latched")),bool(target.get("contact_seen")),
                            bool(observed.get("hook_contact")),bool(observed.get("clamp_contact")),
                            observed.get("hook_force_n",0.0),observed.get("clamp_force_n",0.0),
                            observed.get("hook_support_ratio",0.0),observed.get("hook_tangential_speed_m_s",0.0)])
            row.extend(d.xpos[body,2] for body in self.hooks)
            for key, values in self.drives.items():
                row.extend(values if values is not None else (float("nan"),)*len(FEATURES))
                self.drives[key] = None
            STEP.pack_into(self.steps,self.i*STEP.size,self.i+1,begin,time.monotonic_ns()-begin,*row)
            self.i += 1
        except Exception as exc:
            self.fail(exc)

    def observed(self, at, robot, generation):
        if self.active and not self.stopped and self.i < LIMIT and self.j < OBS_LIMIT and robot == self.rid:
            try:
                READ.pack_into(self.reads,self.j*READ.size,self.j+1,round(at.timestamp()*1e6),generation,self.i,time.monotonic_ns())
                self.j += 1
            except Exception as exc:
                self.fail(exc)
        return at
