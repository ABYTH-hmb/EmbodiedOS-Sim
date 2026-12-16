"""Offline Exp-A milestones from real Studio S3 trials, with separate clock origins."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def distance_exceeded(ref, sample):
    linear = math.dist(sample["base_pos"][:2], ref["base_pos"][:2])
    yaw = (sample["base_yaw"] - ref["base_yaw"] + math.pi) % (2 * math.pi) - math.pi
    # Only angular joints. The base translations and clamp slides use metres.
    angular = [k for k in ref["joints"] if k.startswith(("torso_joint","left_arm_joint","right_arm_joint"))]
    return linear > .001 or abs(yaw) > .005 or any(
        abs(sample["joints"][k] - ref["joints"][k]) > .005 for k in angular)


def first_motion(rd, approved_ns):
    first = prev = reference = None
    with (rd / "s3-trajectory.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if first is None:
                first = row
            assert (row["instance_id"], row["generation"]) == (first["instance_id"], first["generation"])
            assert prev is None or row["t_ns"] > prev["t_ns"]
            if row["t_ns"] <= approved_ns:
                prev = row
                continue
            if not prev:
                return {"missing": "no_sample_at_approval"}
            if reference is None:
                reference = prev
            if distance_exceeded(reference, row):
                return dict(scene=row["instance_id"], generation=row["generation"],
                            approval_to_motion_s=(row["t_ns"]-approved_ns)/1e9,
                            last_below_s=max(0, prev["t_ns"]-approved_ns)/1e9,
                            reference_lead_ms=(approved_ns-reference["t_ns"])/1e6,
                            sample_interval_ms=(row["t_ns"]-prev["t_ns"])/1e6)
            prev = row
    return {"missing": "no_threshold_crossing"}


def audit(trial, box):
    work = trial.parent/"D2-opt2-integration"
    rd = box/"transport/round-01"
    raw = read(rd/"result.json")["s3_live_ai"]
    start, ack = read(rd/"s3-submitted.json"), read(rd/"s3-approved.json")
    usr, visible = read(rd/"studio-user-input.json"), read(rd/"visible-text-time.json")
    plan = read(rd/"first-ready-proposal.json")
    spec = read(trial/"measurement.json") or read(trial/"natural-result.json") or read(trial/"design-qualification.json") or read(trial/"design-formal.json")
    assert spec and (not spec.get("formal") or trial.name.startswith("D2-formal-"))
    text = read(work/"s3-prompt-provenance.json")["design"]
    assert raw["model"] == start["model"] == "deepseek-flash"
    assert raw["prompt"] == text and usr["verified"] and usr["expected_sha256"] == hashlib.sha256(text.encode()).hexdigest()
    session = raw["conversation_id"]
    assert session == usr["conversation"] == start["conversation"] == ack["conversation"] == plan["conversation"]
    assert raw["workflow_id"] == ack["workflow"] and raw["proposal_id"] == ack["proposal"]
    ttft = None
    if visible.get("status") == "measured":
        assert visible["conversation_id"] == session
        ttft = visible["server_visible_text_latency_s"]
    motion = first_motion(rd, ack["monotonic_ns"])
    commands = trial/"host-command-receipts.jsonl"
    if commands.exists() and motion.get("scene"):
        with commands.open() as stream:
            hits = [v["received_ns"] for v in map(json.loads, stream)
                    if v["scene"] == motion["scene"] and v["generation"] == motion["generation"]]
        if hits:
            assert min(hits) >= ack["monotonic_ns"]
            motion["approval_to_command_s"] = (min(hits)-ack["monotonic_ns"])/1e9
            motion["command_precedes_motion"] = motion["approval_to_command_s"] <= motion["approval_to_motion_s"]
    scope = read(rd/"approved-plan-scope.json")
    if not scope and box.name == "box-01":
        scope = read(work/"ce-validation/reviews"/(trial.name+"-scope.json"))
    if scope:
        assert scope["conversation"] == session and scope["workflow"] == raw["workflow_id"]
    meter = raw.get("metering") or {}
    return dict(trial=trial.name, box=box.name, formal=spec["formal"], group=spec["group"], load=spec["load"],
                kind=spec.get("kind","single"), injection_ms=spec.get("test_delay_ms",0),
                workflow=raw["workflow_id"], status=raw["status"], trial_pass=spec["passed"],
                calls=meter.get("calls"), tokens=meter.get("total_tokens"), first_visible_s=ttft,
                input_to_ready_s=raw["ttfp_s"], submit_ack_to_approval_ack_s=(ack["monotonic_ns"]-start["monotonic_ns"])/1e9,
                legacy_input_to_motion_s=raw["ttfm_s"], motion=motion, end_s=raw["e2e_wct_s"],
                first_references={k: plan[k] for k in ("robot_ref","object_ref","slot_ref","crossed_entity_roles")},
                first_plan_approved=plan["proposal"] == ack["proposal"] and plan["revision"] == ack["revision"],
                assignment=scope.get("robot_tasks_assigned"), first_payload_matched=scope.get("first_payload_matched"),
                validity=scope.get("classification","missing_evidence"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path, nargs="+")
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    results = []
    for trial in args.trials:
        for box in sorted(trial.glob("box-??")) or [trial]:
            results.append(audit(trial, box))
    rendered = json.dumps(results, indent=2, ensure_ascii=False)
    if args.save:
        if args.save.exists():
            assert read(args.save) == results
        else:
            with args.save.open("x") as f:
                f.write(rendered+"\n")
    print(rendered)
