"""Read-only physical and action audit of a released S4 expiry or carry trial.

Results are computed from the trial files. Never change the queue verdict.
"""
import argparse
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def records(path):
    if not path.exists():
        return []
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def pick(row, fields):
    return {k: row.get(k) for k in fields.split()}


def hold_window(commit, commands, rows, gates, events):
    rejected = commit["command"]
    checked = commit.get("checked_ns", commit["arrival_ns"])
    next_command = min((c for c in commands if c["received_ns"] >= checked),
                       key=lambda c: c["received_ns"], default=None)
    end = next_command["received_ns"] if next_command else math.inf
    samples = [r for r in rows if checked <= r["t_ns"] < end]
    result = dict(command=rejected, checked_ns=commit.get("checked_ns"),
                  arrival_age_ms=(commit["arrival_ns"]-min(commit["capture_ns"]))/1e6,
                  checked_age_ms=(checked-min(commit["capture_ns"]))/1e6 if "checked_ns" in commit else None,
                  absent_from_physics=not any(c["command"] == rejected for c in commands),
                  next_command=next_command["command"] if next_command else None,
                  next_s=(end-checked)/1e9 if next_command else None,
                  samples=len(samples), held=sum(bool(r["in_hold"]) for r in samples),
                  contact=sum(bool(r["left_contact"] or r["right_contact"]) for r in samples))
    if samples:
        for key in ("base_pos", "tote_pos"):
            if all(r.get(key) for r in samples):
                result[key+"_max_delta_mm"] = max(
                    math.dist(s[key], samples[0][key]) for s in samples)*1000
    result["gate"] = [pick(r, "sequence allowed guest_allowed runtime_rejected submitted "
                           "age_upper_ns hold_confirmed host_checked_ns buffer_released")
                      for r in gates if r.get("reference") == rejected and r.get("boundary") == "motion"]
    action = next((e for e in events if e["invocation_id"]+":command" == rejected), None)
    if action:
        result["action"] = pick(action, "execution sequence action_id status error_code framework_task_id")
        result["following"] = []
        for e in events:
            if e["execution"] != action["execution"] or e["sequence"] <= action["sequence"]:
                continue
            result["following"].append(pick(e, "sequence ability_task invocation_id status error_code"))
            if e["ability_task"] == "MoveEndEffector" and e.get("status") == "succeeded":
                break
    return result


def audit_box(box, host, commits, job):
    rd = box/"transport/round-01"
    qual = read(box/("design-box.json" if job["formal"] else "design-qualification.json"))
    out = pick(qual, "model model_calls tokens workflow execution_ids terminal elapsed_s "
                     "held_s max_lift_m settled_s final_xy_mm counts generations physical_success")
    user = read(rd/"studio-user-input.json")
    out["input_verified"] = bool(user.get("verified") and user.get("expected_sha256") == job["prompt_sha256"])
    approval = read(rd/"s3-approved.json")
    if approval:
        out["approval_s"] = (approval["monotonic_ns"]-read(rd/"s3-submitted.json")["monotonic_ns"])/1e9
    events = [e for e in records(box/"ability-invocations.jsonl") if e["event"] == "action.terminal"]
    out["failed_actions"] = [pick(e, "execution sequence ability_task error_code load_blockers")
                             for e in events if e.get("status") == "failed"]
    gates = read(box/"gate-window.json")
    rows = records(rd/"s3-trajectory.jsonl")
    seen = [s for s in rows if s.get("tote_observed") and s.get("tote_pos")]
    if not seen:
        out["unobserved"] = True
        return out
    generations = {s["generation"] for s in seen}
    commands = [c for c in host if c["generation"] in generations]
    contacts = [s for s in seen if s["left_contact"] and s["right_contact"]]
    z0 = seen[0]["tote_pos"][2]
    duration = (seen[-1]["t_ns"]-seen[0]["t_ns"])/1e9
    out.update(samples=len(seen), hz=(len(seen)-1)/duration if duration else None,
               peak_lift_m=max(s["tote_pos"][2] for s in seen)-z0,
               dual_contact=len(contacts),
               dual_above_80mm=sum(s["tote_pos"][2]-z0 >= .08 for s in contacts),
               both_clear_after_last_dual=sum(not s["left_contact"] and not s["right_contact"]
                   and s["t_ns"] > contacts[-1]["t_ns"] for s in seen) if contacts else 0,
               last_xyz=seen[-1]["tote_pos"], physical_commands=len(commands))
    out["rejections"] = [hold_window(c, commands, rows, gates, events)
                         for c in commits if not c["accepted"] and c["generation"] in generations]
    out["closures"] = []
    if job.get("release_depth"):
        out["releases"] = []
    for gate in gates:
        release = gate["task"] == "Release" and job.get("release_depth")
        if (gate["task"] != "CloseUntilContact" and not release) or gate["boundary"] != "motion":
            continue
        row = pick(gate, "invocation sequence age_upper_ns allowed post_request_motion hold_confirmed")
        row["host_age_ms"] = [(c["received_ns"]-gate["host_capture_ns"])/1e6 for c in commands
                              if c["command"] == gate["reference"] and "host_capture_ns" in gate]
        out["releases" if release else "closures"].append(row)
    after = read(box/"after.json")
    before = read(box/"before.json").get("counters", {})
    out["delta"] = {k: after[k]-before[k] for k in ("vision_frame_accepts", "vision_frame_rejects",
                    "buffer_imported_objects", "accel_worker_grants", "accel_worker_finishes", "accel_terminal")
                    if k in before and k in after}
    box_audit = read(box/"s4-box-audit.json")
    out["audit"] = box_audit.get("checks")
    out["loads_by_step"] = [e.get("verified") for e in box_audit.get("windows", [])]
    return out


def audit(root):
    q = root.parent/"D2-opt2-integration/ce-validation"
    job = read(q/"jobs"/(root.name+".json"))
    assert job["kind"] in ("expiry","carry") and job["directory"] == root.name
    if job["formal"]:
        from run_matched_s4_carry import check
        assert check(q.parent, job)
    result = read(root/"measurement.json")
    receipt = read(q/"runs"/(root.name+".json"))
    assert receipt and read(root/"exp_a/scene-release.json")["guest_released"]
    assert receipt["passed"] == result["passed"]
    host = records(root/"host-command-receipts.jsonl")
    commits = records(root/"clearance-commit-receipts.jsonl")
    out = pick(result, "directory revision group passed checks kernel_counts foreground background")
    out["injected"] = sum(c.get("injected_ms") == 1600 for c in commits)
    out["boxes"] = [audit_box(box, host, commits, job) for box in sorted(root.glob("box-??"))]
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = audit(args.trial)
    if args.save:
        dst = args.trial.parent/"D2-opt2-integration/ce-validation/reviews"/(args.trial.name+"-physical.json")
        if dst.exists():
            assert read(dst) == result
        else:
            with dst.open("x") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
