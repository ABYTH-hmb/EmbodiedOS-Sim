"""Measure the stock MoveToPosture ability returning one displaced wrist joint to travel."""
import argparse
import json
import math
from pathlib import Path
import statistics
import time
import uuid
from urllib.parse import urlparse

import common


JOINT = "left_arm_joint7"
OFFSET = 0.03
TOLERANCE = 0.002


def positions(client, generation):
    snap = client.get_mujoco_snapshot()
    if snap.get("generation") != generation or snap.get("instance_id") != client.instance_id:
        raise RuntimeError("The benchmark scene changed during this round")
    robot = next(r for r in snap["robots"] if r["robot_id"] == client.robot_id)
    joints = {name: float(v["position"]) for name, v in robot["joints"].items()
              if "_arm_joint" in name or name.startswith("torso_joint")}
    if JOINT not in joints:
        raise RuntimeError("The wrist is absent from the simulation snapshot")
    return joints


def prepare_offset(client, generation, angle, key):
    """Set only the test fixture's starting position; its time is excluded from the measured ability."""
    initial = positions(client, generation)
    if max(abs(v) for v in initial.values()) > TOLERANCE:
        raise RuntimeError("Benchmark must start at the documented travel posture")
    path = f"/robots/{client.robot_id}/commands"
    request = dict(command_id=key, scene_generation=generation, type="joint_trajectory", timeout_seconds=15,
                   joint_trajectory=dict(resources=["arm"], frame_id="world", position_tolerance_rad=TOLERANCE,
                                         points=[dict(time_from_start_seconds=0, positions={JOINT:initial[JOINT]}),
                                                 dict(time_from_start_seconds=1, positions={JOINT:angle})]))
    receipt = client.runtime("POST", path, request, expected=(202,))
    if receipt["command_id"] != key:
        raise RuntimeError("Unexpected fixture command identity")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        receipt = client.runtime("GET", f"{path}/{key}")
        if receipt["status"] in {"succeeded", "failed", "cancelled"}:
            break
        time.sleep(0.1)
    if receipt["status"] != "succeeded":
        raise RuntimeError(f"Fixture did not reach a known successful terminal state: {receipt['status']}")
    before = positions(client, generation)
    if abs(before[JOINT] - angle) > TOLERANCE or any(abs(v) > TOLERANCE for k,v in before.items() if k != JOINT):
        raise RuntimeError("Initial one-joint displacement did not match the commanded pose")
    return before


def measure(rows, initial, final):
    angle = initial[JOINT]
    values = [angle, *(r["joints"][JOINT] for r in rows), final[JOINT]]
    gaps = [(b["t_ns"]-a["t_ns"])/1e6 for a,b in zip(rows,rows[1:])]
    other = max((abs(v) for r in rows for k,v in r["joints"].items() if k in initial and k != JOINT), default=0)
    other = max(other, max(abs(v) for k,v in final.items() if k != JOINT))
    return dict(endpoint_absolute_error_rad=abs(final[JOINT]), starting_angle_rad=angle,
                overshoot_rad=max(0.0,max(-math.copysign(1,angle)*v for v in values)),
                other_joint_max_abs_rad=other, measured_samples=len(rows),
                median_sample_interval_ms=statistics.median(gaps) if gaps else None,
                worst_sample_interval_ms=max(gaps) if gaps else None,
                observed_movement_rad=max(values)-min(values))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    common.add_common_args(parser)
    parser.add_argument("--rounds", type=int, default=30)
    args=parser.parse_args()
    out=Path(args.out_dir)
    out.mkdir(parents=True,exist_ok=False)
    client=common.make_client(args,common.resolve_password(args))
    if urlparse(client.runtime_url).hostname not in {"127.0.0.1","localhost"}:
        raise RuntimeError("This fixture requires a local MuJoCo test runtime")
    client.ensure_ready()
    if client.runtime("GET","/api/v1/runtime").get("engine") != "mujoco":
        raise RuntimeError("This fixture requires the MuJoCo simulator")
    rows=[]
    for number in range(1,args.rounds+1):
        state=client.get_device()
        if state.get("status") not in {"ready","idle"}:
            raise RuntimeError("A previous robot action still owns the simulated fixture")
        previous = state.get("current_execution_id")
        if previous:
            binding = client.get_robot_execution(previous, after_sequence=2147483647)["execution"]
            if binding["id"] != previous or binding["status"] not in {"completed","failed","stopped","cancelled","canceled"}:
                raise RuntimeError("The bound robot execution lacks a definite terminal receipt")
        generation=client.reset_scene()
        fixture_id="bench-e-wrist-"+uuid.uuid4().hex
        trial=dict(round=number, fixture_id=fixture_id, submitted=False, generation=generation,
                   instance_id=client.instance_id, joint=JOINT, requested_offset_rad=OFFSET if number%2 else -OFFSET)
        trace=out/f"round-{number:02}.jsonl"
        try:
            initial=prepare_offset(client,generation,trial["requested_offset_rad"],fixture_id)
            sampler=common.TrajectorySampler(client,out_jsonl=trace,hz=25)
            sampler.start()
            try:
                start=time.monotonic()
                result=client.run_ability_debug("manipulator_motion","MoveToPosture",{"posture":"travel"},timeout=client.ability_timeout)
                trial.update(elapsed_s=time.monotonic()-start,debug_id=result.get("debug_id"),ability_status=result["status"])
                trial["submitted"]=bool(trial["debug_id"])
                time.sleep(0.3)
            finally:
                samples=sampler.stop()
            if not samples or any(r.get("instance_id")!=client.instance_id or r.get("generation")!=generation or JOINT not in r.get("joints",{}) for r in samples):
                raise RuntimeError("Motion samples do not match this scene and joint")
            trial.update(measure(samples,initial,positions(client,generation)))
            trial["physical_success"] = bool(trial["submitted"] and trial["ability_status"] in {"succeeded","completed"}
                                         and trial["endpoint_absolute_error_rad"] <= TOLERANCE
                                         and trial["other_joint_max_abs_rad"] <= TOLERANCE
                                         and trial["observed_movement_rad"] >= OFFSET-2*TOLERANCE)
        except (common.SemanticError,RuntimeError) as exc:
            trial["error"]=str(exc)
        rows.append(trial)
        common.write_json(out/"result.json",dict(rounds_planned=args.rounds,rows=rows,target=args.target))
        print(number,trial.get("ability_status"),trial.get("physical_success"),trial.get("error"),flush=True)
        if trial.get("error"):
            raise RuntimeError("Review the saved fixture and trial receipt before a separate retry")


if __name__=="__main__":
    main()
