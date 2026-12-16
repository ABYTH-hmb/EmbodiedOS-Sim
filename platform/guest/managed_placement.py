"""Use the robot's observed tote offset to correct the horizontal part of a bilateral descent."""
import math

from .managed_gate import FrameRejected, authorize, log_after_dispatch

# The task requires a final radial error at most 5 mm. Limit a single correction to that distance.
MAX_CORRECTION_M = 0.005


def placement_targets(sdk, data, invocation, targets):
    expected = data.get("expected_object_pose")
    if data.get("purpose") != "place" or len(targets) != 2 or not expected:
        return targets
    backend = sdk.sensors.backend
    scene = sdk.state.scene_snapshot()
    objects = [item for item in scene.objects if item.source_id == data.get("object_ref")]
    regions = [item for item in scene.regions if item.source_id == data.get("target_ref")]
    if len(objects) != 1 or len(regions) != 1:
        raise FrameRejected("Placement feedback could not identify this tote and slot")
    observed = objects[0].pose
    goal = expected["position_m"]
    if not (expected["frame_id"] == observed.frame_id == scene.coordinate_frame
            and all(t.frame_id == observed.frame_id for t in targets.values())):
        raise FrameRejected("Placement feedback frame mismatch")
    dx, dy = goal[0]-observed.position[0], goal[1]-observed.position[1]
    horizontal = math.hypot(dx, dy)
    # The horizontal transfer to preplace and subsequent retreat use their original goals.
    # Only a predominantly downward move with a vertically aligned object is eligible.
    if not observed.position[2]-goal[2] > horizontal:
        return targets
    gate = authorize(backend,scene.generation,"placement-alignment",invocation+":alignment")
    try:
        # Reacquire the geometry after the depth observation. Bind it to the same scene,
        # generation, and validated frame. The SDK command still gets its own motion gate.
        current = sdk.state.scene_snapshot()
        tote, = [item for item in current.objects if item.source_id == data["object_ref"]]
        if (current.instance_id != gate["scene"] or current.generation != gate["generation"]
                or tote.pose.frame_id != observed.frame_id):
            raise FrameRejected("Placement scene changed after depth acquisition")
        dx, dy = goal[0]-tote.pose.position[0], goal[1]-tote.pose.position[1]
        if not all(math.isfinite(v) for v in (*goal,*tote.pose.position,dx,dy)):
            raise FrameRejected("Invalid live tote coordinates")
        measured = math.hypot(dx,dy)
        scale = min(1.0, MAX_CORRECTION_M / measured) if measured else 1.0
        dx, dy = scale*dx, scale*dy
        from .managed_gate import FRAME, FRAME_IOCTL
        from fcntl import ioctl
        request=bytearray(FRAME.pack(gate["capture_earliest_ns"],gate["capture_latest_ns"],current.generation,gate["sequence"],0,0))
        with open("/dev/embodied","r+b",buffering=0) as device:
            ioctl(device,FRAME_IOCTL,request)
        *_,stamp,permitted=FRAME.unpack(request)
        gate.update(alignment_final_check_ns=stamp,alignment_final_allowed=bool(permitted))
        if not permitted:
            raise FrameRejected("Placement depth expired before binding measured geometry")
        adjusted = {}
        for name, target in targets.items():
            values = target.model_dump()
            values["position"] = (target.position[0] + dx, target.position[1] + dy, target.position[2])
            adjusted[name] = type(target).model_validate(values)
        gate.update(object_ref=data["object_ref"],target_ref=data["target_ref"],observed_position=list(tote.pose.position),
                    expected_position=list(goal),correction_xy_m=[dx,dy],bound_m=MAX_CORRECTION_M,
                    original_targets={k:list(v.position) for k,v in targets.items()},
                    adjusted_targets={k:list(v.position) for k,v in adjusted.items()})
        return adjusted
    except Exception as exc:
        gate["alignment_error_type"] = type(exc).__name__
        backend.hold(backend.robot_id)
        gate["alignment_refused"]=True
        gate["hold_confirmed"]=bool(backend.state(backend.robot_id).in_hold)
        raise
    finally:
        log_after_dispatch(gate)
