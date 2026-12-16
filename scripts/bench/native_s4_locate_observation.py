"""Verify a native LocateObject observation, depth gate and independent simulator trace."""
from math import dist, isfinite
import re


def locate_metrics(index, begin, end, reply, scene, generation, robot, target):
    debug=reply.get("debug") or {}
    poses=[o for o in debug.get("observations",[]) if o.get("kind")=="target_pose"]
    obs=poses[0] if len(poses)==1 else {}
    value=obs.get("value") or {}
    pose=value.get("pose") or {}
    pos=pose.get("position_m") or []
    rev=obs.get("revision") or ""
    result=debug.get("result") or {}
    valid=bool(reply.get("status")=="succeeded" and debug.get("invocation_id") and
               debug["invocation_id"]==reply.get("native_invocation" if reply.get("mode")=="guest_verify" else "debug_id") and debug.get("framework_task_id") and
               debug.get("robot_id")==robot and obs.get("subject_ref")==value.get("object_ref")==target and
               pose.get("frame_id")==obs.get("frame_id")=="world" and rev==pose.get("revision") and
               rev.startswith(f"scene:{scene}:{generation}:") and result.get("verification")==value and
               len(pos)==3 and all(isinstance(x,(float,int)) and isfinite(x) for x in pos))
    return dict(index=index,begin_ns=begin,end_ns=end,latency_s=(end-begin)/1e9,status=reply.get("status"),
                invocation=debug.get("invocation_id"),framework_task=debug.get("framework_task_id"),
                target_matches=valid,revision=rev,robot=robot,object_ref=target,position_m=pos,
                model_profile=result.get("model_profile"))


def verify_locate(row, scene, generation, group, gates, reservations, trace, *, mode="kernel"):
    inv=row["invocation"]
    matches=[r for r in gates if r.get("invocation")==inv]
    sched=[r for r in reservations if r.get("invocation")==inv]
    g=matches[0] if len(matches)==1 else {}
    age=g.get("age_upper_ns")
    gate=bool(g.get("task")=="LocateObject" and g.get("boundary")=="locate" and
              mode in ("kernel","user") and g.get("mode")==mode and g.get("allowed") is True and g.get("buffer_released") is True and
              g.get("sensor")=="camera.depth" and g.get("reference")==row["revision"] and
              g.get("scene")==scene and g.get("generation")==g.get("expected_generation")==generation and
              g.get("robot")==row["robot"] and (g.get("buffer_handle") or 0)>0 and (g.get("size") or 0)>0 and
              re.fullmatch(r"[0-9a-f]{64}",g.get("sha256","")) and
              isinstance(age,int) and 0<=g["age_lower_ns"]<=age<=1_500_000_000 and
              0<g["host_capture_ns"]<=g["host_serve_ns"] and 0<g["guest_request_ns"]<=g["guest_receive_ns"]<=g["check_ns"])
    scheduled=(not sched if group=="Opt2" else len(sched)==1 and all(
        r.get("scope")=="reservation" and r.get("task")=="LocateObject" and r.get("task_class")==1 and
        r.get("registered") and r.get("unregistered") and r["start_ns"]<=g.get("check_ns",0)<=r["end_ns"] and
        r["after_cpu_ns"]>r["before_cpu_ns"] for r in sched))
    snap=[r for r in trace if row["begin_ns"]<=r["t_ns"]<=row["end_ns"] and r.get("instance_id")==scene
          and r.get("generation")==generation and r.get("tote_observed") and r.get("tote_pos")]
    distance=min((1000*dist(row["position_m"],r["tote_pos"]) for r in snap),default=None) if row["target_matches"] else None
    return dict(gate_verified=gate,reservation_verified=bool(scheduled),physics_verified=distance is not None and distance<=1,
                inside_samples=len(snap),closest_target_mm=distance,depth_age_upper_ns=age,
                gate_sequence=g.get("sequence"),depth_sha256=g.get("sha256"),buffer_handle=g.get("buffer_handle"))


def accounting_verified(before, after, retained, workers, gates, reservations, group, count):
    return bool(not workers and len(gates)==count and len(reservations)==count*int(group=="Opt1+Opt2")
                and after["vision_frame_accepts"]-before["vision_frame_accepts"]==len(gates)
                and before["vision_frame_rejects"]==after["vision_frame_rejects"]
                and retained["acquired"]==retained["released"]
                and after["buffer_imported_objects"]-before["buffer_imported_objects"]==retained["acquired"]+len(gates)
                and all(before[k]==after[k] for k in ("buffer_used_sensor","buffer_objects","buffer_job_leases","registration_rejects"))
                and before["registered"]==after["registered"]==0)
