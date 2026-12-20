import sys
sys.path.insert(0,"scripts/bench")
"""Relate fixed-workflow executions, physical commands and StarryOS frame checks on their own clocks."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def audit(trial):
    result = read(trial / "fixed-result.json")
    recorded = read(trial / "result.json")
    raw = recorded["loads"][result["load"]]["rounds"][0]
    scene = read(trial / "formal-start.json")["scene"]
    generation = raw["generation"]
    events = lines(trial / "ability-invocations.jsonl")
    starts = {e["invocation_id"]: e for e in events if e["event"] == "action.started"}
    terminal = {e["invocation_id"]: e for e in events if e["event"] == "action.terminal"}
    gates = read(trial / "gate-during-transport.json")
    arms = read(trial / "grasp-dispatch-during-transport.json")
    jobs = read(trial / "worker-during-transport.json")
    hosts = [h for h in lines(trial / "host-command-receipts.jsonl")
             if h["scene"] == scene and h["generation"] == generation]
    counters = read(trial / "transport-mechanisms.json")
    motion = [g for g in gates if g["boundary"] == "motion" and g["allowed"]]
    used = Counter(g["reference"] for g in motion)
    received = Counter(h["command"] for h in hosts)
    steps = {s["execution_id"]: s for s in raw["steps"] if s.get("execution_id")}
    rows = []
    by_command = {g["reference"]: g for g in motion}
    for h in hosts:
        gate = by_command.get(h["command"], {})
        inv = gate.get("invocation")
        begin = starts.get(inv, {})
        end = terminal.get(inv, {})
        eid = begin.get("execution")
        step = steps.get(eid, {})
        age = h["received_ns"] - gate["host_capture_ns"] if gate else None
        match = bool(step and begin.get("ability_task") == gate["task"] and end.get("execution") == eid
                     and end["sequence"] > begin["sequence"] and gate["mode"] == "kernel"
                     and gate["scene"] == scene and gate["generation"] == generation
                     and gate["buffer_released"] and 0 <= gate["age_upper_ns"] <= 1_500_000_000
                     and 0 <= age <= 1_500_000_000 and step["submit_monotonic_ns"] <= h["received_ns"]
                     <= step["terminal_observed_monotonic_ns"])
        rows.append(dict(command=h["command"], execution=eid, invocation=inv, skill=begin.get("skill"),
                         task=gate.get("task"), frame=gate.get("sequence"), host_age_ns=age,
                         matched=match, host_received_ns=h["received_ns"]))
    # The v5 fixed-sequence image stages every individual jaw command and lift.
    # A single post-upload publication must be the one bound at host acceptance.
    storage = trial / "seed-storage.json"
    if storage.is_file() and (read(storage).get("pair_revision")=="fixed-locate-channel-v92" or read(storage).get("revision") in ("placement-jaw-v5","placement-load-v6","placement-posture-v7","placement-alignment-v8","grasp-stream-v9")):
        commits = lines(trial / "clearance-commit-receipts.jsonl")
        by_task = Counter()
        for row in rows:
            name = row["task"]
            if name == "MoveToPosture" and (read(storage).get("pair_revision")=="fixed-locate-channel-v92" or read(storage).get("revision") in ("placement-posture-v7","placement-alignment-v8","grasp-stream-v9",)):
                gate = by_command[row["command"]]
                fresh = bool(gate.get("posture_depth_request")==row["command"]==gate["invocation"]+":command"
                             and gate.get("post_request_motion") and gate.get("runtime_ack")
                             and 0 < gate["host_request_ns"] <= gate["host_capture_ns"]
                             <= gate["host_serve_ns"] <= row["host_received_ns"])
                row["post_request_posture"] = fresh
                row["matched"] = bool(row["matched"] and fresh)
            if name not in ("SetOpening", "CloseUntilContact", "LiftHeldObject", "Release"):
                continue
            by_task[name] += 1
            gate = by_command[row["command"]]
            bound = [r for r in commits if r["command"] == row["command"]]
            ok = bool(len(bound) == 1 and bound[0]["accepted"] and bound[0]["reused_tcp"]
                      and all(bound[0][k] == gate[k] for k in ("scene", "generation", "robot"))
                      and bound[0]["capture_ns"] == [gate["host_capture_ns"]]
                      and gate.get("single_staged") and gate.get("post_request_motion") and gate.get("runtime_ack")
                      and 0 < gate["upload_begin_ns"] <= gate["upload_ack_ns"] <= gate["guest_request_ns"]
                      <= gate["guest_receive_ns"] <= gate["check_ns"] <= gate["commit_begin_ns"] <= gate["commit_replied_ns"]
                      and 0 < gate["host_request_ns"] <= gate["host_capture_ns"] <= gate["host_serve_ns"]
                      <= bound[0]["arrival_ns"] <= row["host_received_ns"])
            row["unique_staged_commit"] = ok
            row["matched"] = bool(row["matched"] and ok)
        # Keep the original fixed two-handed sequence, including both releases.
        tools_complete = by_task == Counter(SetOpening=2, CloseUntilContact=2, LiftHeldObject=2, Release=2)
    else:
        tools_complete = True
    unique = bool(rows and used == received and all(n == 1 for n in used.values()))
    tracked = {r["command"]: r for r in rows if r["matched"]}
    clearances = []
    for arm in arms:
        sent = tracked.get(arm["command"], {})
        evidence = dict(command=arm["command"], old_frame=arm["source_sequence"], safety_frame=arm["safety_sequence"],
                        old_refused=arm["kernel_allowed"] is False, new_frame=arm.get("new_sequence"))
        original = starts.get(arm["locate_invocation"], {})
        candidate = starts.get(arm["candidate_invocation"], {})
        mover = starts.get(arm["invocation"], {})
        same_execution = bool(sent and sent["execution"] == original.get("execution") == candidate.get("execution")
                              == mover.get("execution") and sent["skill"] == "grasp-object"
                              and original["sequence"] < candidate["sequence"] < mover["sequence"]
                              and [r.get("ability_task") for r in (original,candidate,mover)] ==
                                  ["LocateObject","GenerateCandidates","MoveEndEffector"])
        if sent and arm.get("revalidated"):
            fresh = [g for g in gates if g["boundary"] == "clearance-reobservation"
                     and g["invocation"] == arm["invocation"] and g["sequence"] == arm["new_sequence"]
                     and g["scene"] == scene and g["generation"] == generation and g["allowed"] and g["buffer_released"]]
            old_age = sent["host_received_ns"] - arm["source_host_capture_ns"]
            new_age = sent["host_received_ns"] - arm["new_host_capture_ns"]
            max_change = max([arm["base_delta_m"], *arm["locate_geometry_deltas_m"].values(),
                              *arm["planning_geometry_deltas_m"].values()])
            valid = (arm["recovery_hold_confirmed"] and arm["kernel_allowed"] is False and old_age > 1_500_000_000
                     and len(fresh) == 1 and fresh[0]["sha256"] == arm["new_sha256"]
                     and arm["admitted_source_sequence"] == arm["new_sequence"] > max(arm["safety_sequence"],arm["source_sequence"])
                     and arm["safety_sequence"] == sent["frame"] and 0 <= new_age <= 1_500_000_000
                     and 0 <= max_change <= arm["geometry_limit_m"] == 0.0001)
            evidence.update(old_host_age_ns=old_age,new_host_age_ns=new_age,max_geometry_change_m=max_change)
        else:
            valid = bool(sent and arm["kernel_allowed"] and arm["age_upper_ns"] <= 1_500_000_000)
        evidence["matched"] = bool(same_execution and valid)
        clearances.append(evidence)
    accepts = sum(g["allowed"] for g in gates) + sum(a["kernel_allowed"] is True for a in arms)
    accepts += sum(g.get("alignment_final_allowed") is True for g in gates)
    accepts += 2 * sum(bool(a.get("revalidated")) for a in arms)
    rejects = sum(not g["allowed"] for g in gates) + sum(a["kernel_allowed"] is False for a in arms)
    rejects += sum(g.get("alignment_final_allowed") is False for g in gates)
    def change(key):
        return counters["after"][key] - counters["before"][key]
    balance = (accepts,rejects) == (change("vision_frame_accepts"),change("vision_frame_rejects"))
    breakdown = []
    for eid, step in steps.items():
        polls = [r for r in rows if r["execution"] == eid]
        work = [j for j in jobs if starts.get(j["invocation"],{}).get("execution") == eid]
        breakdown.append(dict(skill=step["skill_name"], execution=eid, elapsed_s=(
            step["terminal_observed_monotonic_ns"]-step["submit_monotonic_ns"])/1e9,
            commands=len(polls),worker_job_ids=[j["job"] for j in work]))
    grasp = [r for r in rows if r["task"] == "MoveEndEffector" and r["skill"] == "grasp-object"]
    first_arm = bool(grasp and clearances and clearances[0]["command"] == grasp[0]["command"])
    passed = bool(tools_complete and len(steps)==4 and unique and all(r["matched"] for r in rows) and first_arm
                  and all(r["matched"] for r in clearances) and balance)
    return dict(directory=trial.name, group=result["group"], load=result["load"], scene=scene, generation=generation,
                verified=passed, command_bijection=unique, all_four_steps=len(steps)==4, steps=breakdown,
                kernel_match=balance, accepts=accepts, rejects=rejects, first_grasp_arm_linked=first_arm,
                clearance=clearances, commands=rows)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    data=audit(args.trial)
    if args.save:
        dest=args.trial/"fixed-dispatch-audit.json"
        tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2)+"\n")
        tmp.replace(dest)
    print(json.dumps({k:v for k,v in data.items() if k!="commands"}))
