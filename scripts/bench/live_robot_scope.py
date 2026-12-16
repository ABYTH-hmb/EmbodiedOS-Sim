"""Verify the single-robot S3 proposal against the live device before granting approval."""
import json
from urllib.parse import quote


def model_constraint(proposal, device, robot_id):
    scope = proposal.get("approved_scope") or {}
    model = device.get("model")
    if device.get("robot_id") != robot_id or not isinstance(model, str) or not model:
        raise ValueError("No device identity from Studio")

    def constraints(resources):
        models = resources.get("robot_models", [])
        ids = resources.get("robot_ids", [])
        if any(not isinstance(items, list) or any(not isinstance(v, str) for v in items)
               for items in (models, ids)):
            raise ValueError("Invalid robot identity constraints")
        if ids and robot_id not in ids:
            raise ValueError("Proposal excludes the requested robot ID")
        return models

    scope_models = constraints(scope)
    task_models = []
    for task in (proposal.get("structured_plan") or {}).get("tasks", []):
        models = constraints(task.get("resource_requirements") or {})
        task_models.append(dict(task=task.get("id"), models=models))
    return dict(proposal=proposal["id"], revision=proposal["revision"], conversation=proposal["conversation_id"],
                robot_id=robot_id, device_model=model, model_constraints=scope_models,
                task_model_constraints=task_models,
                model_matches=all(not models or model in models
                                  for models in [scope_models] + [row["models"] for row in task_models]))


def check_and_replan(client, proposal, conversation, original, directory, timeout, ignore_runs, ignore_interactions):
    """Leave an incompatible proposal unapproved. Ask for one replacement within the same conversation."""
    pid = client.resolve_project()
    robot_id = client.robot_id

    def inspect(candidate, n):
        if candidate.get("conversation_id") != conversation or candidate.get("status") != "ready":
            raise ValueError("Expected a ready proposal owned by this conversation")
        device = client.api("GET", "/api/v1/devices/"+quote(robot_id,safe=""))["device"]
        receipt = model_constraint(candidate,device,robot_id)
        with (directory/f"scope-check-{n:02}.json").open("x") as out:
            json.dump(receipt,out,indent=2)
        return receipt

    first = inspect(proposal,1)
    if first["model_matches"]:
        return proposal
    # This repair is restricted at the call site to the original S3 command
    # explicitly naming one robot, without any user-prescribed robot model.
    scope = proposal["approved_scope"]
    if scope.get("robot_ids") != [robot_id]:
        raise ValueError("A conflicting model on a multi-robot scope needs individual review")
    client.api("POST",f"/api/v1/projects/{pid}/plan-proposals/{first['proposal']}/discard",
               {"revision":proposal["revision"]})
    message = (f"设备目录核对：机器人 {robot_id} 的实际机型标识是 {first['device_model']}。"
               "上一份计划的机型限制与设备不符。请核对审批范围和每个任务的资源要求，只纠正机型标识、保留其他审批范围和安全约束，"
               "为原指令重新提交计划供审批。原指令：" + original)
    client.send_plan_message(conversation,message)
    kind, new = client.wait_ready_proposal_or_clarify(timeout=timeout,ignore_run_ids=ignore_runs,
                     ignore_proposal_ids=[proposal["id"]],ignore_interaction_ids=ignore_interactions)
    if kind != "proposal":
        raise ValueError("Replacement proposal requires clarification")
    second = inspect(new,2)
    after = new.get("approved_scope") or {}
    if not second["model_matches"] or after.get("robot_models") != [second["device_model"]]:
        raise ValueError("Replacement did not name the actual device model")
    # Never relax any scope element as part of repairing a model identifier.
    if {k:v for k,v in after.items() if k!="robot_models"} != {k:v for k,v in scope.items() if k!="robot_models"}:
        # The comparison above is unchanged. Retain only the categories of differences.
        # Never persist the scope contents, user input or unknown field names.
        known = {"robot_ids", "scene_id", "device_ids", "resource_ids", "allowed_skills",
                 "allowed_actions", "object_ids", "task_ids", "max_duration_ms",
                 "safety_constraints", "limits", "allowed_regions", "region_ids"}
        changes = []
        for field in sorted((set(scope) | set(after)) - {"robot_models"}):
            if field not in scope or field not in after or scope[field] != after[field]:
                kind = "added" if field not in scope else "removed" if field not in after else "changed"
                changes.append({"field": field if field in known else "other", "kind": kind})
        with (directory / "scope-change-rejected.json").open("x") as out:
            json.dump({"approved": False, "changes": changes}, out, indent=2)
        raise ValueError("Replacement changed other approval constraints; leave unapproved for review")
    return new
