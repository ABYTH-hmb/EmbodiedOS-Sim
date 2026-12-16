"""Scope fresh state transport to one post-lift verification, never to a whole trial."""
import ast
import argparse
import json
from datetime import datetime
from pathlib import Path


def instrument(source):
    before = '    if trace.info["task"] not in ("LiftHeldObject", "VerifyToolLoad"):'
    after = '    if trace.info["task"] not in ("LiftHeldObject", "VerifyToolLoad", "VerifyGrasp"):'
    field = '    receipts = trace.info[field] = []'
    if source.count(before) != 1 or source.count(field) != 1:
        raise ValueError("Unexpected state reader implementation")
    modified = source.replace(before, after).replace(
        field, '    if trace.info["task"] == "VerifyGrasp":\n        field = "grasp_state_reads"\n' + field)
    ast.parse(modified)
    # Time limits, accepted loads, real state timestamps and termination must not change.
    if modified.split('def _wait_for_tool_load(')[1] != source.split('def _wait_for_tool_load(')[1]:
        raise ValueError("Changed stability checks")
    return modified


def audit(feedback, generation):
    result = []
    for row in feedback:
        if row["task"] != "VerifyGrasp":
            continue
        gets = row.get("grasp_state_reads", [])
        samples = row["samples"]
        states = row["load_samples"]
        policy = row["load_policy"]
        n = len(samples)
        valid = (n >= 2 and n == len(gets) == len(states) == len(row["load_state_times"])
                 and policy["stable_duration_s"] == .5 and policy["acquisition_timeout_s"] == 1.5
                 and policy["sample_interval_s"] == .02 and row["load_confirmed_ms"] >= 500
                 and row["last_load_read_ns"] < row["load_deadline_ns"])
        previous = None
        start = None
        for i, (x, state, cycle) in enumerate(zip(gets, states, samples)):
            stamp = datetime.fromisoformat(x["observed_at"])
            valid &= (x["status"] == 200 and x["generation"] == generation
                      and x["robot"] == "r1_pro_tote_gripper-1" and x["same_connection"] == (i > 0)
                      and x["observed_at"] == row["load_state_times"][i] and stamp.tzinfo is not None
                      and cycle["start_ns"] <= x["request_ns"] < x["received_ns"] <= cycle["finish_ns"]
                      and x["received_ns"] <= row["last_load_read_ns"]
                      and (i == 0 or (stamp > previous and gets[i-1]["received_ns"] < x["request_ns"])))
            previous = stamp
            if not state["accepted"]:
                start = None
            elif start is None:
                start = (stamp, state["sample_start_ns"])
        host_span = (previous-start[0]).total_seconds()*1000 if start else 0
        guest_span = (states[-1]["sample_start_ns"]-start[1])/1e6 if start else 0
        valid &= min(host_span,guest_span) >= 500
        result.append(dict(invocation=row["invocation"],reads=len(gets),
                           reused=sum(x["same_connection"] for x in gets), verified=bool(valid),
                           response_ms=[(x["received_ns"]-x["request_ns"])/1e6 for x in gets],
                           guest_stable_ms=guest_span, host_stable_ms=host_span,
                           remaining_ms=(row["load_deadline_ns"]-row["last_load_read_ns"])/1e6))
    return dict(verified=len(result)>=2 and all(z["verified"] for z in result), checks=result)


if __name__ == "__main__":
    from audit_carry_windows import persist
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    root = args.trial
    result = audit(json.loads((root/"feedback-during-transport.json").read_text()),
                   json.loads((root/"fixed-result.json").read_text())["generation"])
    if args.save:
        persist(root/"grasp-stream-audit.json", result)
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
