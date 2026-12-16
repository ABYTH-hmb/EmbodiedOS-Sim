"""Join gripper and lift actions to live frame, dispatch, commit and simulator receipts by command."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def events(path):
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def audit(box, task="CloseUntilContact"):
    if task not in ("CloseUntilContact", "SetOpening", "Release", "LiftHeldObject"):
        raise ValueError("Unknown gripper action")
    root = box.parent
    box_receipt = "design-box.json" if root.name.startswith(("D2-formal-pilotdrop-v1-","D2-formal-design-chain-s4-")) else "design-qualification.json"
    start = read(root/"formal-start.json")
    commits = events(root/"clearance-commit-receipts.jsonl")
    host = events(root/"host-command-receipts.jsonl")
    gates = read(box/"gate-window.json")
    actions = events(box/"ability-invocations.jsonl")
    closes = [r for r in gates if r["task"]==task and r["boundary"]=="motion"]
    limit = 1_500_000_000
    result = []
    for r in closes:
        name = r["reference"]
        matches = [z for z in actions if z["event"]=="action.terminal" and
                   z["ability_task"]==task and z["invocation_id"]==r["invocation"]]
        def owned(t):
            return (t["command"]==name and t["scene"]==r["scene"]==start["scene"] and
                    t["generation"]==r["generation"] and t["robot"]==r["robot"])
        tx = [t for t in commits if owned(t)]
        performed = [t for t in host if owned(t)]
        same = len(tx)==1 and tx[0]["reused_tcp"] and tx[0]["capture_ns"]==[r["host_capture_ns"]]
        upload = bool(r.get("single_staged") and r.get("post_request_motion") and
                      0 < r["upload_begin_ns"] <= r["upload_ack_ns"] <= r["guest_request_ns"] <= r["guest_receive_ns"]
                      and 0 < r["host_request_ns"] <= r["host_capture_ns"] <= r["host_serve_ns"])
        timely = (len(performed)==1 and 0 <= performed[0]["received_ns"]-r["host_capture_ns"] <= limit)
        accepted = bool(r["allowed"] and r.get("runtime_ack") and 0<=r["age_upper_ns"]<=limit and same and
                        tx[0]["accepted"] and timely and tx[0]["arrival_ns"] <= performed[0]["received_ns"])
        blocked = bool(not r["allowed"] and r.get("hold_confirmed") and not performed and
                       (not tx or (same and not tx[0]["accepted"] and tx[0].get("submitted") is False and
                                   tx[0]["reason"]=="expired_before_submit" and r.get("runtime_rejected")
                                   and tx[0]["checked_ns"] - r["host_capture_ns"] > limit)))
        result.append(dict(command=name, execution=matches[0]["execution"] if len(matches)==1 else None,
                           invocation=r["invocation"], frame=r.get("sequence"), accepted=accepted,
                           unsubmitted_hold=blocked, staged_before_capture=upload, commit_count=len(tx),
                           physical_count=len(performed), bound_frame=bool(same), age_upper_ms=r["age_upper_ns"]/1e6,
                           host_age_ms=[(t["received_ns"]-r["host_capture_ns"])/1e6 for t in performed],
                           verified=upload and len(matches)==1 and (accepted or blocked)))
    distinct = len(set(v["command"] for v in result))==len(result)
    if task == "LiftHeldObject":
        from audit_load_preflight import audit as audit_load
        meta = read(box/box_receipt)
        execution = meta["execution_ids"][1] if len(meta["execution_ids"]) >= 2 else None
        preflights = audit_load(box)["preflights"]
        terminal = [e for e in actions if e["event"] == "action.terminal" and e["ability_task"] == task]
        invocations = []
        for event in terminal:
            inv = event["invocation_id"]
            rows = [v for v in result if v["invocation"] == inv]
            pre = [v for v in preflights if v["invocation"] == inv]
            gates_for_action = [v for v in closes if v["invocation"] == inv]
            bound = (len(rows) == len(pre) == 1 and rows[0]["command"] == inv+":command"
                     and event["execution"] == execution == pre[0]["execution"] and execution
                     and event["skill"] == "grasp-object" and event["workflow"] == meta["workflow"])
            gate = gates_for_action[0] if len(gates_for_action) == 1 else {}
            ordered = bool(bound and gate.get("mode") == "kernel"
                           and gate["generation"] in meta["generations"] and gate["scene"] in meta["scene_ids"]
                           and pre[0]["finished_ns"] <= gate.get("upload_begin_ns", -1)
                           and gate["guest_receive_ns"] <= gate["check_ns"])
            passed = bool(ordered and rows[0]["accepted"] and rows[0]["verified"]
                          and event["status"] == "succeeded" and pre[0].get("safe_admission")
                          and pre[0].get("confirmed_window") and pre[0].get("state_window"))
            invocations.append(dict(invocation=inv, execution=event["execution"], sequence=event["sequence"],
                                    status=event["status"], error=event["error_code"], preflight_ordered=ordered,
                                    confirmed_ms=pre[0].get("confirmed_ms") if len(pre)==1 else None, verified=passed))
        ordered = bool(len(closes) == len(terminal) == len(preflights) == 2 and distinct
                       and [g["invocation"] for g in closes] == [e["invocation_id"] for e in terminal]
                       and terminal[0]["sequence"] < terminal[1]["sequence"]
                       and closes[0]["host_capture_ns"] < closes[1]["host_capture_ns"]
                       and closes[0]["sequence"] < closes[1]["sequence"] and closes[0]["robot"] == closes[1]["robot"])
        return dict(trial=root.name, box=box.name, task=task, logical_commands=len(closes),
                    results=result, invocations=invocations, ordered=ordered,
                    verified=bool(ordered and all(v["verified"] for v in invocations)))
    if task == "Release":
        # Release runs in two separate invocations. Each starts numbering at 0.
        meta = read(box/box_receipt)
        execution = meta["execution_ids"][3] if len(meta["execution_ids"]) == 4 else None
        terminal = [e for e in actions if e["event"] == "action.terminal" and e["ability_task"] == task]
        by_invocation = []
        for event in terminal:
            inv = event["invocation_id"]
            rows = [v for v in result if v["invocation"] == inv]
            exact = (len(rows) == 1 and rows[0]["command"] == inv+":tool:0")
            owned_action = (execution and event["execution"] == execution and event["skill"] == "place-object"
                            and event["workflow"] == meta["workflow"])
            by_invocation.append(dict(invocation=inv, execution=event["execution"], sequence=event["sequence"],
                status=event["status"], error=event["error_code"], complete=exact,
                physical_count=sum(v["physical_count"] for v in rows),
                verified=bool(exact and owned_action and event["status"] == "succeeded"
                              and rows[0]["accepted"] and rows[0]["verified"])))
        ordered = bool(len(closes) == len(terminal) == 2 and distinct
                       and [g["invocation"] for g in closes] == [e["invocation_id"] for e in terminal]
                       and terminal[0]["sequence"] < terminal[1]["sequence"]
                       and closes[0]["host_capture_ns"] < closes[1]["host_capture_ns"]
                       and closes[0]["sequence"] < closes[1]["sequence"]
                       and len({r["robot"] for r in closes}) == 1
                       and all(g["mode"] == "kernel" and g["generation"] in meta["generations"]
                               and g["scene"] in meta["scene_ids"] for g in closes))
        submitted = sum(v["physical_count"] for v in result)
        return dict(trial=root.name, box=box.name, task=task, logical_commands=len(closes),
                    results=result, invocations=by_invocation, ordered=ordered,
                    physical_count=submitted, partial=submitted == 1,
                    verified=bool(ordered and submitted == 2 and all(v["verified"] for v in by_invocation)))
    if task == "SetOpening":
        by_invocation = []
        for event in actions:
            if event["event"] != "action.terminal" or event["ability_task"] != task:
                continue
            pairs = [v for v in result if v["invocation"] == event["invocation_id"]]
            expected = {event["invocation_id"] + ":tool:" + side for side in ("0", "1")}
            success = event["status"] == "succeeded"
            complete = (len(pairs) == 2 and {v["command"] for v in pairs} == expected)
            submitted = sum(v["physical_count"] for v in pairs)
            by_invocation.append(dict(invocation=event["invocation_id"], execution=event["execution"],
                sequence=event["sequence"], status=event["status"], error=event["error_code"],
                complete=complete, physical_count=submitted, partial=submitted == 1,
                verified=bool(complete and success and submitted == 2 and
                              all(v["accepted"] and v["verified"] for v in pairs))))
        return dict(trial=root.name, box=box.name, task=task, logical_commands=len(closes),
                    results=result, invocations=by_invocation,
                    verified=bool(distinct and by_invocation and all(v["verified"] for v in by_invocation)
                                  and len(result) == 2 * len(by_invocation)))
    both = {v["command"].rsplit(":",1)[-1] for v in result if v["accepted"]} == {"0","1"}
    return dict(trial=root.name, box=box.name, logical_commands=len(closes), results=result,
                verified=bool(result and distinct and both and all(v["verified"] for v in result)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box", type=Path)
    parser.add_argument("--save", action="store_true")
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--opening", action="store_true")
    selector.add_argument("--release", action="store_true")
    selector.add_argument("--lift", action="store_true")
    args = parser.parse_args()
    val = audit(args.box, "LiftHeldObject" if args.lift else "Release" if args.release else "SetOpening" if args.opening else "CloseUntilContact")
    if args.save:
        path = args.box.parent.parent/"D2-opt2-integration/ce-validation/reviews"/(val["trial"]+"-"+val["box"]+("-lift-motion.json" if args.lift else "-release.json" if args.release else "-opening.json" if args.opening else "-jaw.json"))
        if path.exists():
            if read(path)!=val:
                raise ValueError("Existing evidence differs")
        else:
            with path.open("x") as f:
                json.dump(val,f,indent=2)
    print(json.dumps(val))
