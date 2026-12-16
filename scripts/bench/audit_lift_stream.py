"""Verify a fresh HTTP response and a distinct observed state for every lift read."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from audit_load_preflight import audit as audit_load


def read(f):
    return json.loads(f.read_text())


def audit(box):
    evidence = audit_load(box)
    source = read(box/"feedback-window.json")
    identity = read(box/"before.json")
    checks = []
    for row in source:
        if row["task"] != "LiftHeldObject" or row["loop"] != "tool_load":
            continue
        matches = [x for x in evidence["preflights"] if x["invocation"] == row["invocation"]]
        if len(matches) != 1:
            raise ValueError("Unmatched preflight")
        check = matches[0]
        samples = row["samples"]
        reads = row.get("lift_state_reads", [])
        fresh = []
        last = None
        for obs, feedback in zip(reads, samples):
            observed = datetime.fromisoformat(obs["observed_at"].replace("Z", "+00:00"))
            fresh.append((last is None or observed > last) and obs["status"] == 200 and
                         obs["generation"] == identity["generation"] and
                         feedback["start_ns"] <= obs["request_ns"] < obs["received_ns"] <= feedback["finish_ns"])
            last = observed
        verified = (len(reads)==len(samples)>1 and all(fresh) and len({x["robot"] for x in reads})==1
                    and not reads[0]["same_connection"] and all(x["same_connection"] for x in reads[1:]))
        checks.append(dict(invocation=check["invocation"], execution=check["execution"], readings=len(samples),
                           responses=len(reads), fresh=fresh, reused=sum(x["same_connection"] for x in reads),
                           elapsed_ms=[(x["received_ns"]-x["request_ns"])/1e6 for x in reads],
                           window_ms=check["last_contiguous_ms"], spent_ms=check["read_span_ms"],
                           remaining_ms=check.get("remaining_ms"), status=check["status"],
                           safe_admission=check.get("safe_admission",False), verified=verified))
    return dict(trial=box.parent.name, box=box.name, lifts=checks,
                transport_verified=bool(checks) and all(x["verified"] for x in checks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = audit(args.box)
    if args.save:
        reviews = args.box.parent.parent/"D2-opt2-integration/ce-validation/reviews"
        dest = reviews/(result["trial"]+"-"+result["box"]+"-lift-stream.json")
        if dest.exists():
            if read(dest)!=result:
                raise ValueError("Existing evidence differs")
        else:
            with dest.open("x") as stream:
                json.dump(result,stream,indent=2)
    print(json.dumps(result))
