"""Match same-socket one-use clearance commits with the exact native motion and two image timestamps."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    checked=read(trial/"paired-depth-audit.json")
    gates=read(trial/"gate-during-transport.json")
    commits=[json.loads(line) for line in (trial/"clearance-commit-receipts.jsonl").read_text().splitlines()]
    rows=[]
    for pair in checked["pairs"]:
        command=pair["command"]
        gate,=[x for x in gates if x["reference"]==command and x["boundary"]=="motion"]
        receipt,=[x for x in commits if x["command"]==command]
        ages=[receipt["arrival_ns"]-c for c in receipt["capture_ns"]]
        valid=bool(pair["verified"] and gate.get("runtime_ack") and gate.get("staged_body_bytes",0)>0
                   and gate["check_ns"]<gate["commit_begin_ns"]<=gate["commit_replied_ns"]
                   and receipt["accepted"] and receipt["reused_tcp"] and receipt["scene"]==gate["scene"]
                   and receipt["generation"]==gate["generation"] and receipt["robot"]==gate["robot"]
                   and receipt["capture_ns"][0]==gate["host_capture_ns"] and all(0<=a<=1_500_000_000 for a in ages))
        rows.append(dict(verified=valid,command=command,staged_body_bytes=gate["staged_body_bytes"],
                         host_ages_at_commit_ms=[a/1e6 for a in ages]))
    return dict(verified=bool(checked["verified"] and rows and all(x["verified"] for x in rows)),commits=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    result=audit(args.trial)
    if args.save:
        (args.trial/"staged-clearance-audit.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
