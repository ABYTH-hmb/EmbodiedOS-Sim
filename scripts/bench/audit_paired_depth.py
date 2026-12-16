"""Check both native capture instants and actual command arrival on the simulator clock."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def audit(trial):
    gates = read(trial/"gate-during-transport.json")
    arms = read(trial/"grasp-dispatch-during-transport.json")
    hosts = {r["command"]:r for r in map(json.loads,(trial/"host-command-receipts.jsonl").read_text().splitlines())}
    records = []
    for a in arms:
        if not a.get("revalidated"):
            continue
        related = [g for g in gates if g["reference"]==a["command"] and g["invocation"]==a["invocation"]]
        first, = [g for g in related if g["boundary"]=="motion"]
        second, = [g for g in related if g["boundary"]=="clearance-reobservation"]
        host = hosts.get(a["command"],{})
        arrival = host.get("received_ns",0)
        ages = [arrival - g["host_capture_ns"] for g in (first,second)]
        verified = bool(first.get("paired_depth") and a.get("paired_depth") and first.get("runtime_ack")
                        and host.get("scene")==a["scene"] and host.get("generation")==a["generation"]
                        and first["host_request_ns"]==second["host_request_ns"]
                        and first["host_request_ns"]<=first["host_capture_ns"]<second["host_capture_ns"]
                        <= first["host_serve_ns"]==second["host_serve_ns"]<=arrival
                        and first["clearance_hold_confirmed_ns"]<=first["guest_request_ns"]==second["guest_request_ns"]
                        and first["guest_receive_ns"]==second["guest_receive_ns"] and all(0<=v<=1_500_000_000 for v in ages))
        records.append(dict(verified=verified,command=a["command"],invocation=a["invocation"],
                            sequences=[first["sequence"],second["sequence"]],host_ages_at_command_ms=[v/1e6 for v in ages],
                            guest_upper_bounds_at_dispatch_ms=[a["safety_final_age_upper_ns"]/1e6,a["new_final_age_upper_ns"]/1e6]))
    return dict(verified=bool(records and all(r["verified"] for r in records)
                              and read(trial/"hold-first-audit.json")["verified"]
                              and read(trial/"direct-frame-audit.json")["verified"]),pairs=records)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial",type=Path)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    result=audit(args.trial)
    if args.save:
        (args.trial/"paired-depth-audit.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
