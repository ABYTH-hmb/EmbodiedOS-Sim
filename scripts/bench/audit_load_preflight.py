"""Correlate a load preflight with its actual tools, execution and transport timings."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def replayed_load_terminal(rows, feedback, invocation, box):
    """Recover the original VerifyToolLoad receipt only for an archived failed box.

    Skill retries can publish action.started with a cached terminal status.
    Require a single real start, a single sensor stream and exactly identical
    start/terminal pairs thereafter. Never combine measurements or fix a verdict.
    """
    failed = box / "design-box.json"
    if not failed.is_file() or read(failed).get("passed") is not False:
        raise ValueError("Repeated load receipts on unconfirmed or successful trial")
    if (len(rows) < 4 or len(rows) % 2 or
            sum(x.get("invocation") == invocation for x in feedback if x.get("loop") == "tool_load") != 1):
        raise ValueError("Ambiguous load receipt or sensor stream")
    start, end = rows[:2]
    ids = ("workflow", "execution", "invocation_id", "action_id", "framework_task_id")
    if (not all(start.get(k) for k in ids) or start["invocation_id"] != invocation
            or start.get("ability_task") != "VerifyToolLoad" or start.get("status") != "running"
            or start.get("skill") != "place-object" or start.get("error_code") is not None
            or end.get("status") != "succeeded" or end.get("error_code") is not None):
        raise ValueError("Unsafe repeated sensor invocation")
    archived = read(failed)
    if start["workflow"] != archived["workflow"] or start["execution"] not in archived["execution_ids"]:
        raise ValueError("Wrong execution for load receipt")
    # Replay copies can change the sequence and event type, never the identity or result.
    prior = -1
    for index, row in enumerate(rows):
        seq = row.get("sequence")
        if not isinstance(seq, int) or seq <= prior:
            raise ValueError("Invalid receipt sequence")
        expected = dict(start, sequence=seq, event=("action.started" if index % 2 == 0 else "action.terminal"),
                        status="succeeded" if index else "running")
        if row != expected:
            raise ValueError("Divergent receipt in replay")
        prior = seq
    return end


def audit(box):
    events = [json.loads(s) for s in (box/"ability-invocations.jsonl").read_text().splitlines()]
    feedback = read(box/"feedback-window.json")
    jobs = read(box/"scheduler-window.json")
    joint = "ability-scheduler" in read(box.parent/"formal-start.json")["mechanisms"]
    if not joint and jobs:
        raise ValueError("Unexpected reservation on independent guest")
    checks = []
    previous = None
    for row in feedback:
        if row["loop"] != "tool_load":
            continue
        invocation = row["invocation"]
        terminal = [z for z in events if z["invocation_id"] == invocation and z["status"] != "running"]
        replay_count = 0
        if len(terminal) > 1:
            group = [z for z in events if z["invocation_id"] == invocation]
            terminal = [replayed_load_terminal(group, feedback, invocation, box)]
            replay_count = len(group) // 2 - 1
        if len(terminal) != 1 or terminal[0]["ability_task"] != row["task"]:
            raise ValueError("Unmatched sensor invocation")
        samples = row["samples"]
        recorded = row.get("load_samples", [])
        if not samples or len(recorded) != len(samples):
            raise ValueError("Missing sensor detail for " + invocation)
        policy = row["load_policy"]
        if policy != dict(stable_duration_s=0.50 if row["task"] == "VerifyGrasp" else 0.12,
                          acquisition_timeout_s=1.5, sample_interval_s=0.02,
                          minimum_hook_force_n=1.0, minimum_clamp_force_n=2.0,
                          minimum_support_ratio=0.60, maximum_tangential_speed_m_s=0.05,
                          maximum_force_ratio=1.0):
            raise ValueError("Load policy differs")
        reasons = Counter()
        consecutive = None
        last_ms = 0
        for feedback_sample, snapshot in zip(samples, recorded):
            t = snapshot["sample_start_ns"]
            start, end = feedback_sample["start_ns"], feedback_sample["finish_ns"]
            if not start <= t <= end:
                raise ValueError("Load sample outside feedback interval")
            matched = [j for j in jobs if j["scope"] == "control_period" and j["tid"] == row["tid"]
                       and j["invocation"] == invocation and j["start_ns"] <= start <= end <= j["end_ns"]]
            if len(matched) != int(joint):
                raise ValueError("Unmatched scheduler period")
            signals = snapshot["tools"]
            if row["task"] == "LiftHeldObject":
                expected = bool(signals) and not snapshot["sensor_fault"] and not snapshot["overloaded"]
                for tool in signals.values():
                    expected = expected and bool(tool and tool["hook_contact"] and tool["clamp_contact"]
                        and not tool["sensor_fault"] and tool["hook_force_n"] >= policy["minimum_hook_force_n"]
                        and tool["clamp_force_n"] >= policy["minimum_clamp_force_n"])
                if bool(expected) != snapshot["accepted"]:
                    raise ValueError("Preflight decision inconsistent with sensor values")
            if snapshot["accepted"]:
                if consecutive is None:
                    consecutive = t
                last_ms = (t-consecutive)/1e6
            else:
                consecutive = None
                last_ms = 0
                reasons.update(snapshot["reasons"])
        e = terminal[0]
        record = dict(task=row["task"], tid=row["tid"], invocation=invocation, execution=e["execution"],
                      status=e["status"], error=e["error_code"], readings=len(samples),
                      matched_jobs=len(samples) if joint else 0, policy=policy,
                      accepted=[v["accepted"] for v in recorded], last_contiguous_ms=last_ms,
                      stable_at_end=last_ms >= policy["stable_duration_s"]*1000, rejection_reasons=dict(reasons),
                      read_span_ms=(samples[-1]["finish_ns"]-samples[0]["start_ns"])/1e6,
                      last_start_ms=(recorded[-1]["sample_start_ns"]-recorded[0]["sample_start_ns"])/1e6,
                      last=recorded[-1], started_ns=samples[0]["start_ns"], finished_ns=samples[-1]["finish_ns"],
                      sample_wall_ms=[(v["finish_ns"]-v["start_ns"])/1e6 for v in samples])
        if replay_count:
            record.update(cached_terminal_replays=replay_count, original_terminal_sequence=e["sequence"])
        if "load_deadline_ns" in row:
            observed = row["last_load_read_ns"]
            if not (samples[-1]["start_ns"] <= observed <= samples[-1]["finish_ns"]):
                raise ValueError("Read completion outside its real feedback interval")
            record["before_deadline"] = observed < row["load_deadline_ns"]
            record["remaining_ms"] = (row["load_deadline_ns"]-observed)/1e6
            window = record["stable_at_end"] and record["before_deadline"]
            if "load_confirmed_ms" in row:
                record["confirmed_ms"] = row["load_confirmed_ms"]
                if record["confirmed_ms"] > 0 and (not window or abs(record["confirmed_ms"]-last_ms) > 0.501):
                    raise ValueError("Window confirmation inconsistent with observations")
                window = window and record["confirmed_ms"] >= policy["stable_duration_s"]*1000
                if "load_state_times" in row:
                    from datetime import datetime
                    times = [datetime.fromisoformat(z.replace("Z", "+00:00")) for z in row["load_state_times"]]
                    if len(times) != len(recorded):
                        raise ValueError("Missing load state timestamps")
                    if row["task"] == "LiftHeldObject" and row["load_state_times"] != [
                            x["observed_at"] for x in row["lift_state_reads"]]:
                        raise ValueError("Load state times disagree with the lift transport")
                    first = max((i for i, x in enumerate(recorded) if not x["accepted"]), default=-1) + 1
                    ordered = (all(t.tzinfo is not None for t in times)
                               and all(a < b for a, b in zip(times, times[1:])))
                    span = (times[-1]-times[first]).total_seconds() if ordered and first < len(times) else 0
                    record["state_span_ms"] = span * 1000
                    record["state_ordered"] = ordered
                    record["state_window"] = ordered and span >= policy["stable_duration_s"]
                    if record["confirmed_ms"] > 0 and not record["state_window"]:
                        raise ValueError("Confirmed load lacks a continuous sensor window")
                    window = window and record["state_window"]
                record["confirmed_window"] = window
            if row["task"] == "LiftHeldObject":
                record["safe_admission"] = window and len(recorded[-1]["tools"]) == 2
        if (previous and previous["task"] == "VerifyToolLoad" and record["task"] == "LiftHeldObject"
                and previous["execution"] == record["execution"]):
            record["recheck_gap_s"] = (record["started_ns"]-previous["finished_ns"])/1e9
        if "verify_state_reads" in row:
            reads = row["verify_state_reads"]
            if row["task"] != "VerifyToolLoad" or len(reads) != len(samples):
                raise ValueError("Incorrect VerifyToolLoad read count")
            identity = read(box/"before.json")
            if [r["observed_at"] for r in reads] != row["load_state_times"]:
                raise ValueError("State timestamps differ from VerifyToolLoad responses")
            fresh = all(
                v["status"] == 200 and v["generation"] == identity["generation"]
                and v["robot"] == "r1_pro_tote_gripper-1"
                and t["start_ns"] <= v["request_ns"] < v["received_ns"] <= t["finish_ns"]
                and (i == 0 or reads[i-1]["received_ns"] < v["request_ns"])
                for i, (t, v) in enumerate(zip(samples, reads)))
            reused = [v["same_connection"] for v in reads]
            record["verify_transport"] = dict(
                fresh=fresh, reused=sum(reused), reads=len(reads),
                elapsed_ms=[(v["received_ns"]-v["request_ns"])/1e6 for v in reads],
                verified=bool(fresh and record.get("state_ordered") and not reused[0] and all(reused[1:])))
        checks.append(record)
        previous = record
    return dict(trial=box.parent.name, box=box.name, joint=joint, checked=bool(checks),
                preflights=[v for v in checks if v["task"]=="LiftHeldObject"], observations=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    result = audit(args.box)
    if args.save:
        if args.save.exists():
            if read(args.save) != result:
                raise ValueError("Existing audit differs")
        else:
            with args.save.open("x") as stream:
                json.dump(result, stream, indent=2)
    print(json.dumps(result))
