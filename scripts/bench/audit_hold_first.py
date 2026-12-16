"""Bind clearance recovery to a confirmed hold, two independent depth images and host motion."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    result = read(trial / "fixed-result.json")
    gates = read(trial / "gate-during-transport.json")
    arms = read(trial / "grasp-dispatch-during-transport.json")
    commands = {json.loads(line)["command"] for line in (trial / "host-command-receipts.jsonl").read_text().splitlines()}
    rows = []
    for arm in arms:
        if not arm.get("revalidated"):
            continue
        matches = [g for g in gates if g["invocation"] == arm["invocation"] and g["reference"] == arm["command"]]
        original, = [g for g in matches if g["boundary"] == "motion"]
        newer, = [g for g in matches if g["boundary"] == "clearance-reobservation"]
        held = original.get("clearance_hold_confirmed_ns", 0)
        linked = bool(0 < original.get("clearance_hold_begin_ns", 0) <= held <= original["guest_request_ns"]
                      and held == arm.get("recovery_hold_confirmed_ns") and arm["recovery_hold_confirmed"]
                      and original["sequence"] == arm["safety_sequence"] < newer["sequence"] == arm["new_sequence"]
                      and original["host_capture_ns"] < newer["host_capture_ns"] == arm["new_host_capture_ns"]
                      and arm["new_sha256"] == newer["sha256"] and arm["safety_sha256"] == original["sha256"]
                      and all(g["allowed"] and g["buffer_released"] and g["mode"] == "kernel" for g in matches)
                      and all(0 <= arm[k] <= 1_500_000_000 for k in ("new_final_age_upper_ns", "safety_final_age_upper_ns"))
                      and arm["command"] in commands and original.get("runtime_ack"))
        rows.append(dict(invocation=arm["invocation"], command=arm["command"], verified=linked, hold_confirmed_ns=held,
                         safety_sequence=original["sequence"], independent_sequence=newer["sequence"],
                         polls=arm["recovery_depth_poll_count"], ages_at_dispatch_ms=[arm[k]/1e6 for k in (
                             "safety_final_age_upper_ns", "new_final_age_upper_ns")]))
    return dict(verified=bool(result["physical_pass"] and read(trial/"fixed-dispatch-audit.json")["verified"]
                              and rows and all(r["verified"] for r in rows)), recoveries=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    evidence = audit(args.trial)
    if args.save:
        (args.trial / "hold-first-audit.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence))
    raise SystemExit(0 if evidence["verified"] else 1)
