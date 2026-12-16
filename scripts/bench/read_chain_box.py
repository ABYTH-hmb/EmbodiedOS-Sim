"""Read one measured Exp-B S3 box. Calculate physical success independently of mechanism evidence."""
import json
import math
from pathlib import Path
import sys

def read(path):
    return json.loads(path.read_text())

def optional(path):
    return read(path) if path.is_file() else {}

def box_result(box):
    sys.path.insert(0, str(Path("build/bench/D2-hwaccel-verification").resolve()))
    from settling import calculate
    round_dir = box / "transport/round-01"
    raw = optional(round_dir / "result.json").get("s3_live_ai", {})
    physical = raw.get("physical") or {}
    submitted = optional(round_dir / "s3-submitted.json")
    approved=optional(round_dir/"s3-approved.json")
    metering=raw.get("metering") or {}
    live_plan=bool(raw.get("model")=="deepseek-flash" and raw.get("base_url")=="https://api.deepseek.com/v1" and
                   submitted.get("model")=="deepseek-flash" and submitted.get("conversation") and
                   submitted.get("conversation")==raw.get("conversation_id")==approved.get("conversation") and
                   raw.get("workflow_id") and approved.get("workflow")==raw["workflow_id"] and
                   approved.get("proposal")==raw.get("proposal_id") and approved.get("model")=="deepseek-flash")
    events_path = box / "ability-invocations.jsonl"
    events = [json.loads(x) for x in events_path.read_text().splitlines()] if events_path.is_file() else []
    trajectory = round_dir / "s3-trajectory.jsonl"
    trace = [json.loads(x) for x in trajectory.read_text().splitlines()] if trajectory.is_file() else []
    settling = calculate(trajectory) if trace else {}
    tasks = raw.get("tasks", [])
    all_steps = [step for task in tasks for step in task["subtasks"]]
    steps = [step for step in all_steps if step.get("skill_name") or step.get("execution_id")]
    auxiliary = [step for step in all_steps if not step.get("skill_name") and not step.get("execution_id")]
    skills = [s.get("skill_name") for s in steps]
    ids = [s.get("execution_id") for s in steps]
    lifted = physical.get("max_tote_lift_m")
    error = settling.get("final_xy_mm")
    robot_complete = bool(skills ==
                           ["semantic-navigation","grasp-object","semantic-navigation","place-object"] and
                           all(s["status"]=="completed" for s in steps) and len(set(ids))==4 and all(ids)
                           and lifted is not None and lifted>=.08 and error is not None and error<=5
                           and settling.get("lifted_dual_contact_at_least_1s") and settling.get("released_for_at_least_1s")
                           and physical.get("end_grippers_released"))
    strict_physical = bool(robot_complete and raw.get("status") == "completed" and
                           all(t.get("status") == "completed" for t in tasks) and
                           all(s.get("status") == "completed" for s in auxiliary))
    verification = optional(box / "grasp-reobservation-verification.json")
    mechanism = bool(verification.get("all_dispatches_verified") and verification.get("workflow")==raw.get("workflow_id"))
    prefix = 0
    for step in steps[:4]:
        if step["status"] != "completed":
            break
        prefix += 1
    if prefix==4 and not robot_complete:
        prefix=3
    expected_skills=["semantic-navigation","grasp-object","semantic-navigation","place-object"]
    achieved=[i for i,step in enumerate(steps[:4]) if step.get("skill_name")==expected_skills[i] and step["status"]=="completed"
              and (i!=3 or robot_complete)]
    legs = []
    for step in steps:
        if step.get("skill_name") != "semantic-navigation":
            continue
        completed = [e["resolved_route"] for e in events if e["execution"]==step.get("execution_id")
                     and e.get("workflow")==raw.get("workflow_id") and e.get("resolved_route", {}).get("route_ref")]
        if completed:
            route = completed[-1]
            pose = route.get("pose")
            if isinstance(pose, dict):
                route = dict(route, frame=pose.get("frame_id"), position_m=pose.get("position_m"))
            legs.append(route)
    proper = (len(legs)==2 and [r.get("target_ref") for r in legs]==["tote-large-smoke","pallet-b-slot-r1-c1"] and
              all(r.get("frame")=="world" and len(r.get("position_m") or [])==3 for r in legs))
    ideal = None
    if proper and trace:
        p0, p1, p2 = trace[0]["base_pos"][:2], legs[0]["position_m"][:2],legs[1]["position_m"][:2]
        ideal = math.dist(p0,p1)+math.dist(p1,p2)
    measured = physical.get("path_length_m")
    spl = ideal/max(ideal, measured) if strict_physical and ideal and measured is not None else (0.0 if raw and not strict_physical else None)
    generations=sorted({r["generation"] for r in trace})
    scene_ids=sorted({r["instance_id"] for r in trace})
    return dict(submitted=bool(submitted or raw.get("prompt_submitted")), model=(submitted or {}).get("model") or raw.get("model"),
                live_plan_verified=live_plan,model_calls=metering.get("calls"),tokens=metering.get("total_tokens"),
                conversation=raw.get("conversation_id"),workflow=raw.get("workflow_id"),terminal=raw.get("observed_workflow_status") or raw.get("status"),
                elapsed_s=raw.get("e2e_wct_s"),execution_ids=ids,steps=[s["status"] for s in steps],completed_prefix=prefix,achieved_subgoals=len(achieved),
                physical_success=strict_physical,robot_transport_complete=robot_complete,auxiliary_steps=[s["status"] for s in auxiliary],mechanisms_verified=mechanism,first_arm_revalidated=verification.get("first_arm_revalidated"),
                kernel_accepts=verification.get("check_accepts"),kernel_rejects=verification.get("check_rejects"),
                final_xy_mm=error if any(step.get("skill_name")=="place-object" and step.get("status")=="completed" for step in steps) else None,
                terminal_distance_to_slot_mm=error,application_elapsed_s=raw.get("elapsed_s"),max_lift_m=lifted,held_s=settling.get("lifted_dual_contact_s"),settled_s=settling.get("settled_observed_s"),
                scene_ids=scene_ids,generations=generations,trajectory_samples=len(trace),planned_goals=legs,
                ideal_route_m=ideal,path_length_m=measured,spl=spl,model_status=raw.get("status"))

if __name__ == "__main__":
    print(json.dumps(box_result(Path(sys.argv[1])),ensure_ascii=False,indent=2))
