"""Time a continuous bilateral waypoint using a recorded loaded robot configuration."""
import importlib.util
import json
import math
from pathlib import Path
import statistics
import sys
import time
import yaml
import semantic_robot_sdk_r1pro.providers.local_kinematics as default

candidate = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location(default.__package__ + ".candidate", candidate)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
root = Path.home() / ".local/share/semantic/current/assets/mujoco/robot/r1_pro_tote_gripper"
profile = yaml.safe_load((root / "config/semantic_robot_profile.yaml").read_text())
kin = profile["kinematics"]
groups = profile["joint_groups"]
solver = module.PinocchioKinematics(root / kin["urdf"], kin["end_effector_frames"],
    mesh_directories=[str(root.parent)], disabled_collision_pairs=kin["disabled_collision_pairs"],
    controlled_joints_by_end_effector={arm: groups["torso"] + groups[arm+"_arm"] for arm in ("left","right")})
with Path("build/bench/D2-Fair-S3-20261209-ik24/exp_a/supplemental-trajectory.jsonl").open() as stream:
    row = next(r for r in map(json.loads, stream) if r["left_contact"] and r["right_contact"] and r["tote_pos"][2] > .60)
seed = row["joints"]
assert solver.collision_free(seed, None)
original = solver.pin.computeJointJacobians
def counted(*args):
    global iterations
    iterations += 1
    return original(*args)
solver.pin.computeJointJacobians = counted

records = []
for displacement in [-.015, -.005, .005, .015]:
    goal_seed = dict(seed, left_arm_joint2=seed["left_arm_joint2"] + displacement,
                          right_arm_joint2=seed["right_arm_joint2"] - displacement)
    targets = {arm: solver.forward_kinematics(arm, goal_seed) for arm in ("left","right")}
    iterations = 0
    start = time.monotonic()
    try:
        result = solver.solve_end_effectors(targets, seed, continuous_seed=True)
    finally:
        elapsed = time.monotonic() - start
    joints = {**seed, **result}
    errors = []
    for name, target in targets.items():
        real = solver.forward_kinematics(name, joints)
        angle = 2*math.acos(min(1, abs(sum(a*b for a,b in zip(real.quaternion_xyzw,target.quaternion_xyzw)))))
        errors.append([math.dist(real.position,target.position), angle])
    assert solver.collision_free(joints,None)
    assert all(e[0]<=solver.position_tolerance and e[1]<=solver.orientation_tolerance for e in errors)
    records.append(dict(delta_joint_rad=displacement,iterations=iterations,wall_s=elapsed,residuals=errors))
print(json.dumps(records,indent=2), flush=True)
assert all(r["iterations"] > 0 for r in records), "missing solver probe"
assert statistics.median(r["iterations"] for r in records) <= 6, "continuous local targets require too many updates"
# Validate collision and reachability on the real two-arm model for the candidate.
from semantic_robot_sdk_core.models import EnvironmentCollisionObject, EnvironmentCollisionSet
pose = solver.forward_kinematics("left",seed)
block = EnvironmentCollisionObject(source_id="test-obstacle",shape="box",
        pose=module.Pose(position=(0,0,0),quaternion_xyzw=(0,0,0,1),frame_id="base_link"),size_xyz=(5,5,5))
env=EnvironmentCollisionSet(frame_id="base_link",objects=(block,))
assert not solver.collision_free(seed, env)
for case in ("obstructed","unreachable"):
    bad_targets = {arm:solver.forward_kinematics(arm,seed) for arm in ("left","right")}
    if case == "unreachable":
        bad_targets["left"] = bad_targets["left"].model_copy(update={"position":(8.0,0.0,0.0)})
    try:
        solver.solve_end_effectors(bad_targets,seed,environment=env if case=="obstructed" else None,
                                   continuous_seed=True, time_budget_s=3.0)
    except module.PlanningError as e:
        print(case,"rejected",str(e))
    else:
        raise AssertionError(case+" unexpectedly produced a solution")
