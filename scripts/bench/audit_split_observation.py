"""Verify a completed upload before the independent camera request and preserve original IK diagnostics."""
import argparse
import json
from pathlib import Path


def audit(trial):
    def read(name):
        return json.loads((trial / name).read_text())
    ik = read("ik-stop-during-transport.json")
    gates = read("gate-during-transport.json")
    accepted = [g for g in gates if g.get("paired_depth") and g["boundary"] == "motion" and g.get("runtime_ack")]
    commits = {r["command"]:r for r in read("staged-clearance-audit.json")["commits"]}
    rows = []
    for g in accepted:
        proof = commits.get(g["reference"],{})
        ordered = 0 < g["upload_begin_ns"] <= g["upload_ack_ns"] <= g["guest_request_ns"] < g["guest_receive_ns"]
        valid = bool(ordered and proof.get("verified") and proof["staged_body_bytes"] == g["uploaded_bytes"])
        rows.append(dict(command=g["reference"],verified=valid,body_bytes=g["uploaded_bytes"],
                         upload_ms=(g["upload_ack_ns"]-g["upload_begin_ns"])/1e6,
                         observation_roundtrip_ms=(g["guest_receive_ns"]-g["guest_request_ns"])/1e6,
                         host_service_ms=(g["host_serve_ns"]-g["host_request_ns"])/1e6,
                         actual_accept_ages_ms=proof.get("host_ages_at_commit_ms")))
    start=read("formal-start.json")
    original=read("seed-storage.json")["original_solver_sha256"]
    records=ik["rows"]
    solver_ok=bool(records and ik["source_sha256"]==original and ik["budget_s"]==3
                   and start["resources"]["solver_wall_s"]==3 and all(r["version"]==1 and r["starts"]>=0 for r in records))
    return dict(verified=bool(rows and all(r["verified"] for r in rows) and solver_ok), pairs=rows,
                original_solver_verified=solver_ok, solver_rows=len(records),
                solver_failures=sum(r["result"]=="no_convergence" for r in records))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=audit(args.trial)
    if args.save:
        (args.trial/"split-observation-audit.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
