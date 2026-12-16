"""Compare model readiness, first physical movement and completion for archived two-box trials."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def optional(path):
    return read(path) if path.is_file() else {}


def records(path):
    if path.is_file():
        with path.open() as file:
            yield from (json.loads(line) for line in file if line.strip())


def box_timing(directory, chain):
    box = read(directory/"box-result.json")
    data = directory/"transport/round-01"
    raw = read(data/"result.json")["s3_live_ai"]
    submitted = read(data/"s3-submitted.json")
    approved = optional(data/"s3-approved.json")
    visible = optional(data/"visible-text-time.json")
    if raw["conversation_id"] != submitted["conversation"] or raw["model"] != submitted["model"]:
        raise ValueError("Unmatched submission: " + str(directory))
    if approved and (approved["conversation"] != submitted["conversation"] or
                     approved["workflow"] != box["workflow"] or approved["proposal"] != raw["proposal_id"]):
        raise ValueError("Unmatched approval: " + str(directory))
    visible_conversation = visible.get("conversation_id") if visible.get("status")=="measured" else visible.get("conversation_id",visible.get("session"))
    if visible and visible_conversation != submitted["conversation"]:
        raise ValueError("Unmatched visible text: " + str(directory))

    ready, motion, end = (raw.get(key) for key in ("ttfp_s","ttfm_s","e2e_wct_s"))
    valid_plan = bool(approved and raw.get("proposal_id"))
    sections = {}
    if valid_plan and motion is not None and end is not None and 0 <= ready <= motion <= end:
        sections = dict(start_to_ready_s=ready, ready_to_first_motion_s=motion-ready,
                        first_motion_to_workflow_terminal_s=end-motion)
    if box["physical_success"] and not sections:
        raise ValueError("No consistent timing for physically successful box: " + str(directory))

    owned = {row["invocation_id"] for row in records(directory/"ability-invocations.jsonl")
             if row.get("workflow") == box.get("workflow") and row.get("execution") in box["execution_ids"]}
    commands = [row for row in records(directory/"host-command-receipts.jsonl")
                if row["command"].split(":",1)[0] in owned]
    if any(row["scene"] not in box["scene_ids"] or row["generation"] not in box["generations"] for row in commands):
        raise ValueError("Action from another scene: " + str(directory))
    first_command = min((row["received_ns"] for row in commands),default=None)
    after_approval = (first_command-approved["monotonic_ns"])/1e9 if first_command is not None and approved else None
    if after_approval is not None and after_approval < 0:
        raise ValueError("Command preceded approval receipt: " + str(directory))
    if box["physical_success"] and after_approval is None:
        raise ValueError("No correlated host command: " + str(directory))
    return dict(directory=str(directory),group=chain["group"],pair=chain["pair"],attempt=chain["attempt"],
                formal=chain["formal"],box=box["box_in_chain"],scene=box["scene_ids"],generation=box["generations"],
                workflow=box["workflow"],executions=box["execution_ids"],status=raw["status"],
                physical_success=box["physical_success"],has_approved_plan=valid_plan,
                start_to_ready_s=ready if valid_plan else None, start_to_first_motion_s=motion,
                observed_workflow_end_s=end, measured_application_wait_s=box.get("application_elapsed_s"),
                first_visible_plan_text_s=visible.get("server_visible_text_latency_s")
                    if valid_plan and visible.get("status")=="measured" else None,
                submitted_ack_to_approved_ack_s=(approved["monotonic_ns"]-submitted["monotonic_ns"])/1e9 if approved else None,
                approved_ack_to_first_host_command_s=after_approval,linked_commands=len(commands),
                sections_from_same_timer=sections,all_model_calls=box["model_calls"],all_model_tokens=box["tokens"])


def collect(work):
    expected = {item["directory"] for item in read(work/"chain-idle-order.json")["runs"]}
    rows = []
    for path in sorted(work.parent.glob("D2-formal-chain-idle-*/chain-result.json")):
        chain = read(path)
        if chain["directory"] != path.parent.name or bool(chain["formal"]) != (path.parent.name in expected):
            raise ValueError("Trial does not match enrollment: " + str(path))
        boxes = sorted(path.parent.glob("box-??/box-result.json"))
        if chain["boxes_measured"] != len(boxes):
            raise ValueError("Individual and chain box counts differ: " + str(path))
        rows.extend(box_timing(p.parent,chain) for p in boxes)
    return dict(scope="Archived, submitted boxes; formal and repeats identified individually. No imputation.",
                timer="start precedes conversation creation; readiness includes scope checks when enabled; motion uses original sampler thresholds; end is the observed workflow terminal before post-run metering.",
                rows=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    report=collect(args.work)
    if args.save:
        dest=args.work/"chain-timing.json"
        temp=dest.with_suffix(".timing.tmp")
        temp.write_text(json.dumps(report,indent=2)+"\n")
        temp.replace(dest)
    print(json.dumps(report))
