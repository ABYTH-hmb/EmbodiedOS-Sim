"""Identify a submitted live-model failure occurring before creation of a workflow."""
import ast
import json
from math import dist


def read(path):
    return json.loads(path.read_text())


def model_failure(trial):
    result = read(trial / "transport/round-01/result.json")["s3_live_ai"]
    if result.get("status") != "error" or not result.get("prompt_submitted") or result.get("workflow_id"):
        return None
    prefix = "Agent run failed: "
    if not result["error"].startswith(prefix):
        raise ValueError("Missing terminal model event for submitted prompt")
    event = ast.literal_eval(result["error"][len(prefix):])
    timing = read(trial / "transport/round-01/visible-text-time.json")
    start = read(trial / "formal-start.json")
    end = read(trial / "formal-end-scene.json")
    boot = read(trial / "exp_a/boot-evidence.json")
    released = read(trial / "exp_a/scene-release.json")
    if not (event["status"] == "failed" and event["id"] == timing["run_id"]
            and event["conversation_id"] == timing["conversation_id"] == result["conversation_id"]
            and event["model"] == result["model"] == start["model"] and event["ended_at"]
            and not result.get("proposal_id") and not result["tasks"]
            and start["scene"] == end["instance_id"] == released["retired_scene"]
            and start["generation"] < end["generation"] and start["seed"] == end["seed"]
            and released["scene_released"] and released["guest_released"]
            and boot["stage"] == trial.name and boot["kernel_sha256"] == start["kernel"]
            and boot["mechanisms"] == start["mechanisms"] and boot["actual_embodied"]
            and start["resources"] == dict(vcpu=boot["guest_cpu"],mib=boot["guest_mib"],
                                           acceleration=boot["qemu_accel"],solver_wall_s=boot["solver_wall_budget_s"])):
        raise ValueError("Cannot match failed model request to boot, scene, or terminal event")
    count = contacts = 0
    base0 = tote0 = None
    base_motion = tote_motion = 0.
    with (trial / "transport/round-01/s3-trajectory.jsonl").open() as stream:
        for line in stream:
            sample = json.loads(line)
            if (sample["instance_id"], sample["generation"]) != (start["scene"], end["generation"]):
                raise ValueError("Unrelated scene in failed trial")
            count += 1
            contacts += int(bool(sample["left_contact"] and sample["right_contact"]))
            base = sample["base_pos"]
            if base0 is None:
                base0 = base
            base_motion = max(base_motion, dist(base0, base))
            if sample["tote_observed"]:
                tote = sample["tote_pos"]
                if tote0 is None:
                    tote0 = tote
                tote_motion = max(tote_motion, dist(tote0, tote))
    if not count or tote0 is None:
        raise ValueError("Missing physical observations for failed request")
    return dict(model_run=event["id"], conversation=event["conversation_id"], provider_trace=event["trace_id"],
                model_status=event["status"], provider_http_status=503 if "503 Service Unavailable" in event["error"] else None,
                started=event["started_at"], ended=event["ended_at"], elapsed_s=result["elapsed_s"],
                raw_status=result["status"], sample_count=count, dual_contact_samples=contacts,
                max_base_displacement_mm=base_motion*1000, max_tote_displacement_mm=tote_motion*1000,
                business_execution_count=0, workflow=None, placement_error_mm=None,
                group="Opt1+Opt2" if "periodic-control-accounting" in start["mechanisms"] else "Opt2")
