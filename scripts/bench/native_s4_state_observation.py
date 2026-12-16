"""Check native GetRobotState API observations against time-bracketing MuJoCo samples."""
from math import dist, isfinite


def state_metrics(index, begin, end, answer, generation, robot):
    debug=answer.get("debug") or {}
    obs=[o for o in debug.get("observations",[]) if o["kind"]=="robot.state"]
    state=obs[0]["value"] if len(obs)==1 else {}
    joints=state.get("joint_positions") or {}
    pos=(state.get("base_pose") or {}).get("position",[])
    valid=bool(answer["status"]=="succeeded" and debug.get("framework_task_id") and
               debug.get("invocation_id") and debug["invocation_id"]==answer.get("debug_id") and
               state.get("robot_id")==debug.get("robot_id")==robot and state.get("generation")==generation
               and joints and all(isfinite(v) for v in joints.values()) and len(pos)==3 and all(isfinite(v) for v in pos)
               and obs[0].get("revision") and obs[0].get("observed_at"))
    return dict(index=index,begin_ns=begin,end_ns=end,latency_s=(end-begin)/1e9,invocation=debug.get("invocation_id"),
                framework_task=debug.get("framework_task_id"),status=answer["status"],target_matches=valid,
                observation_revision=obs[0].get("revision") if obs else None,joints=joints,base_position=pos)


def compare_physics(row, trace):
    first,last=row["begin_ns"],row["end_ns"]
    before=next((t for t in reversed(trace) if t["t_ns"]<=first),None)
    after=next((t for t in trace if t["t_ns"]>=last),None)
    window=[t for t in trace if first<=t["t_ns"]<=last]
    if not row["target_matches"] or not before or not after or not window:
        return dict(verified=False,inside=len(window))
    window=[before,*window,after]
    joints=row["joints"]
    if not all(joints.keys()<=r["joints"].keys() for r in window):
        return dict(verified=False,inside=len(window)-2)
    delta=max(max(0,min(r["joints"][k] for r in window)-v,
                      v-max(r["joints"][k] for r in window)) for k,v in joints.items())
    distance=min(dist(row["base_position"],r["base_pos"]) for r in window)
    return dict(verified=bool(distance<=.001 and delta<=1e-5),inside=len(window)-2,
                joints_observed=len(joints),joint_excursion_outside_sample_range=delta,
                closest_base_mm=distance*1000)
