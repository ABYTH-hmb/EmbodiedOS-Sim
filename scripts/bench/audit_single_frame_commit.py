"""Match ordinary arm motions, including retreat, to immutable uploads and a native one-use single-frame commit."""
import argparse
import json
from pathlib import Path


def audit(trial):
    gates=json.loads((trial/"gate-during-transport.json").read_text())
    host=[json.loads(s) for s in (trial/"clearance-commit-receipts.jsonl").read_text().splitlines()]
    releases=[g["check_ns"] for g in gates if g["task"]=="Release" and g.get("runtime_ack")]
    motions=[g for g in gates if g["task"]=="MoveEndEffector" and g["boundary"]=="motion" and g.get("post_request_motion")]
    rows=[]
    for gate in motions:
        receipts=[r for r in host if r["command"]==gate["reference"] and r["accepted"]]
        age=None
        valid=bool(gate["single_staged"] and gate["upload_begin_ns"]<=gate["upload_ack_ns"]<=gate["guest_request_ns"])
        if gate.get("runtime_ack"):
            valid=valid and len(receipts)==1
            if len(receipts)==1:
                r=receipts[0]
                age=(r["arrival_ns"]-gate["host_capture_ns"])/1e6
                valid=bool(valid and gate.get("staged_body_bytes",0)>0 and r["reused_tcp"] and r["scene"]==gate["scene"]
                           and r["generation"]==gate["generation"] and r["robot"]==gate["robot"] and
                           r["capture_ns"]==[gate["host_capture_ns"]] and 0<=age<=1500.0
                           and gate["check_ns"]<gate["commit_begin_ns"]<=gate["commit_replied_ns"])
        else:
            valid=valid and not receipts and not gate["allowed"] and gate.get("hold_confirmed")
        rows.append(dict(verified=bool(valid),command=gate["reference"],host_age_ms=age,body_bytes=gate.get("staged_body_bytes"),
                         after_release=len(releases)>=2 and gate["check_ns"]>max(releases)))
    return dict(verified=bool(rows and all(r["verified"] for r in rows)
                               and any(r["after_release"] and r["host_age_ms"] is not None for r in rows)),motions=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    result=audit(args.trial)
    if args.save:(args.trial/"single-frame-commit-audit.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
