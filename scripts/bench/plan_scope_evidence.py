"""Archive evidence for the S3 design's first-proposal validity, without storing model prose."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROBOT = "r1_pro_tote_gripper-1"
BOX = "tote-large-smoke"
SLOT = "pallet-b-slot-r1-c1"


def structured_values(obj):
    if isinstance(obj, dict):
        for value in obj.values():
            yield from structured_values(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from structured_values(value)
    elif isinstance(obj,str):
        yield obj


def proposal_record(proposal):
    scope = proposal.get("approved_scope") or {}
    plan = proposal.get("structured_plan") or {}
    tasks = plan.get("tasks") or []
    robot_values = set(structured_values(scope.get("robot_ids",[])))
    object_refs, slot_refs = set(), set()
    crossed_roles = False
    for task in tasks:
        resource = task.get("resource_requirements") or {}
        robot_values.update(structured_values(resource.get("robot_ids",[])))
        args = task.get("input") or {}
        if not isinstance(args,dict):
            continue
        objects={args[key] for key in ("object_ref","source_object_ref","tote_ref") if isinstance(args.get(key),str)}
        slots={args[key] for key in ("slot_ref","target_slot_ref","target_region_ref") if isinstance(args.get(key),str)}
        if args.get("target_ref")==SLOT:
            slots.add(SLOT)
        crossed_roles |= SLOT in objects or BOX in slots
        object_refs.update(objects)
        slot_refs.update(slots)
    sections = {"approved_scope":scope,"structured_plan":plan}
    digest = hashlib.sha256(json.dumps(sections,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(proposal=proposal["id"],conversation=proposal["conversation_id"],status=proposal["status"],
                revision=proposal["revision"],payload_sha256=digest,robot_ref=ROBOT in robot_values,
                object_ref=(BOX in set(structured_values(scope.get("objects",[]))) or BOX in object_refs),
                slot_ref=(SLOT in set(structured_values(scope.get("regions",[]))) or SLOT in slot_refs),
                crossed_entity_roles=crossed_roles)


def save_ready(directory, proposal, conversation):
    if proposal.get("conversation_id") != conversation or proposal.get("status") != "ready":
        return
    row=proposal_record(proposal)
    with (directory/"first-ready-proposal.json").open("x") as file:
        json.dump(row,file,indent=2)


def assess(client, proposal, directory, workflow, conversation):
    if proposal.get("conversation_id") != conversation:
        raise ValueError("Proposal belongs to a different model conversation")
    snapshot=client.get_mujoco_snapshot()
    device=client.api("GET","/api/v1/devices/"+quote(ROBOT,safe=""))["device"]
    project=client.resolve_project()
    view=client.api("GET",f"/api/v1/projects/{project}/workflows/{workflow}/view")["workflow_view"]
    wf=view["workflow"]
    if wf["id"]!=workflow or wf["conversation_id"]!=conversation or device["robot_id"]!=ROBOT:
        raise ValueError("Workflow or device identity mismatch")
    messages=client.api("GET",f"/api/v1/chat/sessions/{conversation}/messages?page_size=100")
    users=sum(m.get("role")=="user" for m in messages["messages"])
    complete=messages.get("total")==len(messages["messages"])
    scoped=proposal.get("approved_scope") or {}
    approved_models=scoped.get("robot_models") or []
    matched=(not approved_models or device["model"] in [v.strip() for v in approved_models])
    first_file=directory/"first-ready-proposal.json"
    first=json.loads(first_file.read_text()) if first_file.exists() else None
    approved=proposal_record(proposal)
    first_matches=bool(first and first["proposal"]==approved["proposal"] and
                       first["payload_sha256"]==approved["payload_sha256"] and first["conversation"]==conversation)
    scene_refs=(sum(r["robot_id"]==ROBOT for r in snapshot["robots"])==1 and
                sum(r["source_id"]==BOX for r in snapshot["objects"])==1 and
                sum(r["source_id"]==SLOT for r in snapshot["regions"])==1)
    def fits(values, observed):
        return not values or observed in [v.strip() for v in values]
    robots=[t for t in view.get("tasks",[]) if t.get("required_role")=="robot"]
    task_fit=bool(robots)
    for task in robots:
        req=task.get("resource_requirements") or {}
        task_fit &= (fits(req.get("robot_ids"),ROBOT) and fits(req.get("robot_models"),device["model"])
                     and fits(req.get("backends"),device["backend"]))
    assigned=bool(robots and all(r.get("assigned_robot_id")==ROBOT for r in robots))
    status="missing_evidence"
    if proposal["status"]=="approved" and scene_refs and wf["approved_scope"]==scoped:
        if not matched:
            status="incompatible_approved_robot_model"
        elif not task_fit and robots:
            status="incompatible_task_resource"
        elif approved["crossed_entity_roles"]:
            status="incorrect_entity_roles"
        elif complete and users>1:
            status="additional_user_turn"
        elif first and not first_matches:
            status="original_proposal_replaced"
        elif assigned and first_matches and complete and users==1 and all(approved[k] for k in ("robot_ref","object_ref","slot_ref")):
            status="first_proposal_verified"
    return dict(observed=datetime.now().astimezone().isoformat(),classification=status,
                references=approved,first_ready_available=bool(first),first_payload_matched=first_matches,
                model_eligible=matched,task_resources_match=task_fit,robot_tasks_assigned=assigned,workflow=workflow,workflow_status=wf["status"],conversation=conversation,
                user_messages=users,complete_message_page=complete,scene=snapshot["instance_id"],
                generation=snapshot["generation"],scene_refs_unique=scene_refs)


def save_terminal(client, result_file):
    result=json.loads(result_file.read_text())["s3_live_ai"]
    if not result.get("workflow_id") or not result.get("proposal_id"):
        return
    dest=result_file.with_name("approved-plan-scope.json")
    if dest.exists():
        return
    proposal=client.api("GET",f"/api/v1/projects/{client.resolve_project()}/plan-proposals/{result['proposal_id']}")["plan_proposal"]
    with (result_file.parent/"s3-trajectory.jsonl").open() as trajectory:
        first=json.loads(trajectory.readline())
    original_instance=client.instance_id
    try:
        client.instance_id=first["instance_id"]
        outcome=assess(client,proposal,result_file.parent,result["workflow_id"],result["conversation_id"])
    finally:
        client.instance_id=original_instance
    if (outcome["scene"],outcome["generation"])!=(first["instance_id"],first["generation"]):
        raise ValueError("Live scene identity differs from recorded trial")

    with dest.open("x") as f:
        json.dump(outcome,f,indent=2)
