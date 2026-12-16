"""Trace the first candidate plan and first approach command in a real S3 grasp."""
import argparse
import json
from pathlib import Path


def unique(items, label):
    if len(items) != 1:
        raise ValueError(f"Expected one {label}, found {len(items)}")
    return items[0]


def read_rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def trace(trial):
    run = json.loads((trial / "transport/round-01/result.json").read_text())["s3_live_ai"]
    grasp = unique([s for t in run["tasks"] for s in t["subtasks"]
                    if s["skill_name"] == "grasp-object"], "grasp skill")
    workflow = run["workflow_id"]
    execution = grasp["execution_id"]
    events = [e for e in read_rows(trial / "ability-invocations.jsonl")
              if e["workflow"] == workflow and e["execution"] == execution]
    observations = [o for o in read_rows(trial / "observation-lineage.jsonl")
                    if o["workflow"] == workflow and o["execution"] == execution
                    and o["event"] == "observation.recorded"]
    starts = sorted((e for e in events if e["event"] == "action.started"),
                    key=lambda e: e["sequence"])
    candidate = next(e for e in starts if e["ability_task"] == "GenerateCandidates")
    terminal = unique([e for e in events if e["event"] == "action.terminal"
                       and e["invocation_id"] == candidate["invocation_id"]], "candidate terminal")
    revision = unique([value for o in observations
                       if candidate["sequence"] < o["sequence"] < terminal["sequence"]
                       for key, value in o["refs"] if key == "target_revision"], "planned target revision")
    gates = json.loads((trial / "gate-during-transport.json").read_text())
    earlier = {e["invocation_id"] for e in starts if e["ability_task"] == "LocateObject"
               and e["sequence"] < candidate["sequence"]}
    source = unique([g for g in gates if g["boundary"] == "locate" and g["reference"] == revision
                     and g["invocation"] in earlier], "locating frame for candidate")
    workers = json.loads((trial / "worker-during-transport.json").read_text())
    worker = unique([j for j in workers if j["invocation"] == candidate["invocation_id"]
                     and j["task"] == "GenerateCandidates"], "candidate worker")
    arm = next(e for e in starts if e["sequence"] > terminal["sequence"]
               and e["ability_task"] == "MoveEndEffector" and e["action_key"].startswith("grasp:approach:"))
    gate = unique([g for g in gates if g["invocation"] == arm["invocation_id"]
                   and g["boundary"] == "motion"], "first approach gate")
    host = unique([c for c in read_rows(trial / "host-command-receipts.jsonl")
                   if c["command"] == gate["reference"]], "host receipt")
    if not (gate["allowed"] and source["allowed"] and gate["runtime_ack"]
            and gate["scene"] == source["scene"] == host["scene"]
            and gate["generation"] == source["generation"] == host["generation"]
            and gate["robot"] == source["robot"] == host["robot"]):
        raise ValueError("Mismatched command, scene, robot or generation")
    received = host["received_ns"]
    def frame(g):
        return {k: g[k] for k in ("invocation", "sequence", "sha256", "host_capture_ns",
                                  "capture_earliest_ns", "capture_latest_ns")}
    def age_bounds(guest_time):
        return [(guest_time - source[k]) / 1e9 for k in ("capture_latest_ns", "capture_earliest_ns")]
    return dict(workflow=workflow, execution=execution, scene=host["scene"], generation=host["generation"],
                target_revision=revision, locate_frame=frame(source), candidate=worker["invocation"],
                callback_start_ns=worker["callback_start_ns"], callback_end_ns=worker["callback_end_ns"],
                locate_age_at_candidate_start_s=age_bounds(worker["callback_start_ns"]),
                locate_age_at_candidate_end_s=age_bounds(worker["callback_end_ns"]),
                approach_key=arm["action_key"], command=host["command"], command_received_ns=received,
                approach_frame=frame(gate), locate_to_command_s=(received-source["host_capture_ns"])/1e9,
                approach_frame_to_command_s=(received-gate["host_capture_ns"])/1e9,
                locate_age_at_approach_gate_s=age_bounds(gate["check_ns"]),
                approach_gate_age_upper_s=gate["age_upper_ns"]/1e9)


def audit_formal(work):
    from statistics import median
    from common import percentile
    ledger = json.loads((work/"formal-live-idle-summary.json").read_text())
    result = {}
    for group, cohort in ledger["groups"].items():
        rows, skipped = [], []
        for entry in cohort["rows"]:
            if not entry["workflow"]:
                skipped.append(dict(trial=entry["directory"],reason="model failed before workflow"))
                continue
            try:
                record = trace(work.parent/entry["directory"])
            except (ValueError,KeyError,StopIteration,FileNotFoundError) as error:
                skipped.append(dict(trial=entry["directory"],reason=type(error).__name__+": "+str(error)[:100]))
                continue
            if record["workflow"] != entry["workflow"] or not all(record[k]["sha256"] for k in ("locate_frame","approach_frame")):
                raise ValueError("Unmatched workflow or frame identity")
            rows.append(dict(directory=entry["directory"],formal_pair=entry["pair"],physical=entry["passed"],**record))
        def stale(key, side=0):
            return sum(r[key][side]>1.5 for r in rows)
        def distribution(key):
            values=sorted(r[key] for r in rows)
            if not values:
                return None
            return dict(min=values[0],median=median(values),p99=percentile(values,99),max=values[-1])
        result[group]=dict(n=len(rows),skipped=skipped,
            original_definitely_stale_at_candidate_start=stale("locate_age_at_candidate_start_s"),
            original_possibly_stale_at_candidate_start=stale("locate_age_at_candidate_start_s",1),
            original_definitely_stale_at_candidate_end=stale("locate_age_at_candidate_end_s"),
            original_definitely_stale_at_approach=stale("locate_age_at_approach_gate_s"),
            original_host_age_s=distribution("locate_to_command_s"),
            new_safety_host_age_s=distribution("approach_frame_to_command_s"),rows=rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path, help="Individual trial, or integration directory with --formal-ledger")
    parser.add_argument("--formal-ledger", action="store_true",help="Trace the first approach in all enrolled idle single-box workflows")
    args = parser.parse_args()
    print(json.dumps(audit_formal(args.trial) if args.formal_ledger else trace(args.trial), indent=2))
