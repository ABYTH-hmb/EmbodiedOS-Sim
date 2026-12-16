"""Re-observe the native scene and depth before admitting an expired grasp clearance."""
from datetime import datetime
import fcntl
import math
import time

from .managed_gate import FRAME, FRAME_IOCTL, FrameRejected, LIMIT_NS, authorize, log_event

# Maximum displacement of any point in each bounded object (0.1 mm).
MAX_DELTA_M = 0.0001


def same_observation_pose(left, right):
    if left.keys()!=right.keys() or any(left[k]!=right[k] for k in left if k!="observed_at"):
        return False
    def parse(pose):
        stamp=pose["observed_at"]
        instant=datetime.fromisoformat(stamp[:-1]+"+00:00" if stamp.endswith("Z") else stamp)
        if instant.tzinfo is None:
            raise ValueError("Observation timestamp requires an explicit time zone")
        return instant
    return parse(left)==parse(right)


def pose_record(pose):
    return dict(frame=pose.frame_id, position=list(pose.position), quaternion=list(pose.quaternion_xyzw))


def geometry(snapshot):
    objects = {}
    for kind, items in (("object", snapshot.objects), ("region", snapshot.regions)):
        for item in items:
            key = kind+"/"+item.source_id
            if key in objects:
                raise ValueError("Ambiguous geometry identifier")
            objects[key] = dict(pose=pose_record(item.pose), extent=list(item.extent) if item.extent is not None else None,
                                category=getattr(item,"category",None))
    return dict(scene=snapshot.instance_id, generation=snapshot.generation, frame=snapshot.coordinate_frame,
                observed_at=snapshot.observed_at.isoformat(), objects=objects)


def displacement(old, new, radius):
    def vector(data, count):
        value = tuple(map(float,data))
        if len(value)!=count or not all(map(math.isfinite,value)):
            raise ValueError("Invalid pose coordinates")
        return value
    if old["frame"]!=new["frame"]:
        raise ValueError("Pose reference frame changed")
    a,b = (vector(p["position"],3) for p in (old,new))
    u,v = (vector(p["quaternion"],4) for p in (old,new))
    nu,nv = math.sqrt(sum(t*t for t in u)),math.sqrt(sum(t*t for t in v))
    if min(nu,nv)<.999 or max(nu,nv)>1.001:
        raise ValueError("Invalid pose orientation")
    u,v = tuple(t/nu for t in u),tuple(t/nv for t in v)
    # Quaternion sign has no physical meaning. 2*chord bounds 2*sin(angle/2).
    chord = min(math.dist(u,v),math.dist(u,tuple(-t for t in v)))
    if radius is None and chord>1e-12:
        raise ValueError("Rotation of object with unknown extent")
    return math.dist(a,b)+2*(radius or 0.)*chord


def compare(original, current, target):
    if any(original[k]!=current[k] for k in ("scene","generation","frame")):
        raise ValueError("Scene or generation changed")
    if original["observed_at"]==current["observed_at"] or original["objects"].keys()!=current["objects"].keys():
        raise ValueError("No new matching scene observation")
    key="object/"+target
    if key not in original["objects"] or not original["objects"][key]["extent"]:
        raise ValueError("Target geometry missing")
    deltas={}
    for name,old in original["objects"].items():
        new=current["objects"][name]
        if old["category"]!=new["category"] or old["extent"]!=new["extent"]:
            raise ValueError("Object shape or identity changed")
        extent=old["extent"]
        if extent is not None and (len(extent)!=3 or any(not math.isfinite(v) or v<0 for v in extent)):
            raise ValueError("Invalid object extent")
        radius=math.sqrt(sum(t*t for t in extent))/2 if extent is not None else None
        deltas[name]=displacement(old["pose"],new["pose"],radius)
    return deltas


def recover(backend, source, safety, event):
    event["revalidated"]=False
    held_at = safety.get("clearance_hold_confirmed_ns")
    if held_at is None:
        event["recovery_hold_begin_ns"] = time.monotonic_ns()
        backend.hold(backend.robot_id)
        if not backend.state(backend.robot_id).in_hold:
            raise FrameRejected("Original observation expired and hold unconfirmed")
        held_at = time.monotonic_ns()
    else:
        event["recovery_hold_begin_ns"] = safety["clearance_hold_begin_ns"]
        if not event["recovery_hold_begin_ns"] <= held_at <= safety["guest_request_ns"]:
            raise FrameRejected("Hold does not precede this safety observation")
    event.update(recovery_hold_confirmed=True, recovery_hold_confirmed_ns=held_at)
    # The runtime serves its most recent published image. A second GET can return the safety frame.
    deadline = safety["capture_earliest_ns"] + LIMIT_NS
    min_sequence = max(source["sequence"], safety["sequence"])
    min_capture = max(source["host_capture_ns"], safety["host_capture_ns"])
    event["recovery_depth_poll_count"] = 0
    pair = safety.get("paired_depth", False)
    if pair:
        from .managed_depth_pair import take
        (frame, clock), held_snapshot, held_base = take(safety["reference"], safety["sequence"])
        if not (frame.generation == safety["generation"] and clock["scene"] == safety["scene"]
                and frame.sequence > min_sequence and clock["host_capture_ns"] > min_capture):
            raise FrameRejected("Paired depth does not supersede the candidate and safety frame")
        event.update(paired_depth=True, recovery_depth_poll_count=1)
    else:
        while time.monotonic_ns() < deadline:
            frame, clock = backend.latest_timed_sensor_frame(backend.robot_id, "camera.depth")
            event["recovery_depth_poll_count"] += 1
            if (frame.generation != safety["generation"] or clock["scene"] != safety["scene"]):
                raise FrameRejected("Scene or generation changed while awaiting a new depth frame")
            if frame.sequence > min_sequence and clock["host_capture_ns"] > min_capture:
                break
            remaining = deadline - time.monotonic_ns()
            if remaining > 0:
                time.sleep(min(0.025, remaining / 1e9))
        else:
            raise FrameRejected("No independent depth frame arrived within the safety frame lifetime")
    if time.monotonic_ns() >= deadline:
        raise FrameRejected("Safety frame expired while awaiting a new depth frame")
    fresh=authorize(backend,safety["generation"],"clearance-reobservation",safety["reference"],
                    observed_depth=(frame,clock))
    log_event(fresh)
    current=geometry(held_snapshot if pair else backend.scene_snapshot())
    event.update(new_geometry=current,new_sha256=fresh["sha256"],new_sequence=fresh["sequence"],
                 new_host_capture_ns=fresh["host_capture_ns"],new_capture_earliest_ns=fresh["capture_earliest_ns"],
                 new_capture_latest_ns=fresh["capture_latest_ns"],geometry_limit_m=MAX_DELTA_M)
    if not (fresh["mode"]=="kernel" and fresh["sequence"]>max(source["sequence"],safety["sequence"])
            and fresh["host_capture_ns"]>max(source["host_capture_ns"],safety["host_capture_ns"])
            and fresh["allowed"] and fresh["buffer_released"]):
        raise FrameRejected("New source frame not independently observed")
    field=compare(source["original_geometry"],current,source["scene_source_id"])
    planning=compare(source["planning_geometry"],current,source["scene_source_id"])
    base=pose_record(held_base if pair else backend.state(backend.robot_id).base_pose)
    base_delta=displacement(source["planning_base"],base,1.)
    event.update(locate_geometry_deltas_m=field,planning_geometry_deltas_m=planning,base_delta_m=base_delta)
    if max([base_delta,*field.values(),*planning.values()])>MAX_DELTA_M:
        raise FrameRejected("Geometry changed since the candidate was computed")
    # Check both the independently re-observed source and the safety frame again at dispatch.
    for label,frame in (("new",fresh),("safety",safety)):
        args=bytearray(FRAME.pack(frame["capture_earliest_ns"],frame["capture_latest_ns"],frame["generation"],frame["sequence"],0,0))
        with open("/dev/embodied","r+b",buffering=0) as dev:
            fcntl.ioctl(dev,FRAME_IOCTL,args)
        *_,now,ok=FRAME.unpack(args)
        event[label+"_final_check_ns"]=now
        event[label+"_final_age_upper_ns"]=now-frame["capture_earliest_ns"]
        if not ok or not 0<=event[label+"_final_age_upper_ns"]<=LIMIT_NS:
            raise FrameRejected("Frame expired during geometry revalidation")
    event.update(revalidated=True,allowed=True,admitted_source_sequence=fresh["sequence"])
