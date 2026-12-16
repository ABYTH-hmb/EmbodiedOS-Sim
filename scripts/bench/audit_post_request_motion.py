"""Verify newly published depth, the original kernel limit and native acceptance for each arm motion."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    gates = read(trial / "gate-during-transport.json")
    host = [json.loads(line) for line in (trial / "host-command-receipts.jsonl").read_text().splitlines()]
    relevant = [r for r in gates if r["task"] == "MoveEndEffector" and r["boundary"] == "motion" and not r.get("paired_depth")]
    releases = [r["check_ns"] for r in gates if r["task"] == "Release" and r.get("runtime_ack")]
    rows = []
    for gate in relevant:
        command = gate["reference"]
        arrivals = [r["received_ns"] for r in host if r["command"] == command and r["scene"] == gate["scene"]
                    and r["generation"] == gate["generation"] and r["robot"] == gate["robot"]]
        age = arrivals[0] - gate["host_capture_ns"] if len(arrivals) == 1 else None
        accepted = bool(gate["allowed"] and gate.get("runtime_ack") and age is not None and 0 <= age <= 1_500_000_000)
        refused = bool(not gate["allowed"] and gate.get("hold_confirmed") and not arrivals)
        proof = bool(gate.get("post_request_motion") and gate["host_request_ns"] <= gate["host_capture_ns"] <= gate["host_serve_ns"]
                     and gate["mode"] == "kernel" and gate.get("buffer_released") and gate.get("size",0) > 0
                     and (accepted or refused) and (not accepted or 0 <= gate["age_upper_ns"] <= 1_500_000_000))
        rows.append(dict(command=command, sequence=gate["sequence"], accepted=accepted, verified=proof,
                         after_release=bool(len(releases) >= 2 and gate["check_ns"] > max(releases)),
                         host_accept_age_ms=age / 1e6 if age is not None else None, kernel_upper_ms=gate["age_upper_ns"] / 1e6))
    return dict(verified=bool(rows and all(r["verified"] for r in rows)
                              and any(r["accepted"] and r["after_release"] for r in rows)), motions=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    result = audit(args.trial)
    if args.save:
        (args.trial / "post-request-motion-audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
