"""Read the real simulation map and match its current tote pose to the physics snapshot."""
import json
import math
from visible_token import moment
import time


def mapinfo(client, project):
    value = client.api("GET", f"/api/v1/projects/{project}/maps/simulation_map")["map_snapshot"]
    assert value["project_id"] == project and value["slot"] == "simulation_map"
    tote = next(e for e in value["entities"] if e.get("properties", {}).get("source_id") == "tote-large-smoke")
    xyz = tote["pose"]["position"]
    return dict(map_id=value["map_id"], slot=value["slot"], generation=value["generation"],
                revision=value["revision"], reason=value.get("generation_view", {}).get("reason"),
                updated_at=value["updated_at"], object_id=tote["id"], object_source_time=tote.get("source_timestamp"),
                object_evidence=tote.get("evidence",[]), object_revision=tote.get("revision"),
                position_m=[xyz[k] for k in ("x", "y", "z")])


def outcome(client, project, before):
    deadline = time.monotonic()+12
    while True:
        after = mapinfo(client, project)
        advanced = after["generation"] == before["generation"] and after["revision"] > before["revision"]
        if advanced or after["generation"] != before["generation"] or time.monotonic() >= deadline:
            break
        time.sleep(.5)
    physics = client.get_mujoco_snapshot()
    tote = next(o for o in physics["objects"] if o["source_id"] == "tote-large-smoke")
    distance = math.dist(after["position_m"], tote["pose"]["position"])*1000
    return dict(map_after=after, map_revision_advanced=advanced,
                physics_generation=physics.get("generation"), live_snapshot_time=physics.get("observed_at"),
                live_map_to_physics_mm=distance, map_to_physics_tote_xyz_mm=distance,
                map_tote_within_5mm=advanced and distance <= 5)

def verify_checkpoint_trace(row, path):
    """Compare the map with the two physical samples bracketing the map object's source timestamp."""
    after = row.get("map_after") or {}
    before = row.get("map_before") or {}
    source = after.get("object_source_time")
    scene = row.get("scene_instance_id")
    row["map_tote_within_5mm"] = False
    row["grasp_checkpoint_correlated"] = False
    row["map_to_physics_tote_xyz_mm"] = None
    if not source or not scene or not path.exists():
        row["alignment_status"] = "missing_timestamp_scene_or_trajectory"
        return
    if "scene-snapshot:"+scene not in after.get("object_evidence",[]):
        row["alignment_status"] = "map_entity_belongs_to_other_scene"
        return
    if not row.get("map_revision_advanced") or before.get("object_source_time")==source:
        row["alignment_status"] = "no_new_tote_checkpoint"
        return
    anchor = moment(source)
    left = right = None
    initial_z = None
    with path.open() as trace:
        for line in trace:
            point = json.loads(line)
            if (not point.get("tote_observed") or not point.get("observed_at") or point.get("instance_id") != scene
                    or point.get("generation") != row.get("generation")):
                continue
            if initial_z is None:
                initial_z = point["tote_pos"][2]
            delta = (moment(point["observed_at"])-anchor).total_seconds()
            if delta<=0 and (left is None or delta>left[0]):
                left = (delta,point)
            if delta>=0 and (right is None or delta<right[0]):
                right = (delta,point)
    if not left or not right:
        row["alignment_status"] = "checkpoint_outside_trace"
        return
    gaps = [-left[0]*1000, right[0]*1000]
    distances = [1000*math.dist(after["position_m"],x[1]["tote_pos"]) for x in (left,right)]
    row.update(checkpoint_sample_gaps_ms=gaps, checkpoint_xyz_errors_mm=distances)
    if max(gaps)>100:
        row["alignment_status"] = "source_samples_more_than_100ms_away"
        return
    lifted = all(p.get("left_contact") and p.get("right_contact") and p["tote_pos"][2]-initial_z>=.08
                 for _,p in (left,right))
    row.update(alignment_status="bracketed", map_to_physics_tote_xyz_mm=max(distances),
               map_tote_within_5mm=max(distances)<=5, lifted_dual_contact_at_checkpoint=bool(lifted),
               grasp_checkpoint_correlated=bool(lifted and max(distances)<=5 and row.get("final_status")=="completed"))
