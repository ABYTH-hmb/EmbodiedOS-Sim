import sys
sys.path.insert(0,"scripts/bench")
"""Bind the pre-descent correction to its own depth, live tote pose, arm command and physical release."""
import argparse
import json
import math
from pathlib import Path


def audit(trial):
    def read(name):
        return json.loads((trial/name).read_text())
    gates=read("gate-during-transport.json")
    placement=read("placement-timeline.json")
    invocation={r["invocation_id"]:r for r in (json.loads(l) for l in (trial/"ability-invocations.jsonl").read_text().splitlines())
                if r["event"]=="action.terminal" and r["skill"]=="place-object"}
    corrections=[]
    for g in gates:
        if g["boundary"]!="placement-alignment":continue
        item=invocation.get(g["invocation"],{})
        moves=[r for r in placement.get("place_commands",[]) if r["command"].startswith(g["invocation"]+":") and r["ability"]=="MoveEndEffector"]
        if not g.get("alignment_final_allowed") or not moves:
            corrections.append(dict(verified=False,invocation=g["invocation"]))
            continue
        dx,dy=g["correction_xy_m"]
        before,after=g["original_targets"],g["adjusted_targets"]
        delta=[g["expected_position"][i]-g["observed_position"][i] for i in (0,1)]
        norm=math.hypot(*delta)
        scale=min(1.0,0.005/norm) if norm else 1.0
        consistent=all(abs(v-scale*d)<1e-9 for v,d in zip((dx,dy),delta))
        unchanged_z=all(before[k][2]==after[k][2] and abs(after[k][0]-before[k][0]-dx)<1e-9 and abs(after[k][1]-before[k][1]-dy)<1e-9 for k in before)
        ok=bool(item.get("execution")==placement["execution"] and g["generation"]==placement["generation"] and g["scene"]==placement["scene"]
                and g["mode"]=="kernel" and g["allowed"] and g["buffer_released"] and g["post_request_motion"]
                and g["bound_m"]==0.005 and math.hypot(dx,dy)<=0.005000000001 and consistent
                and len(before)==len(after)==2 and unchanged_z and moves[0]["host_ns"]<placement["release_commands"][0]["host_ns"])
        storage = trial/"seed-storage.json"
        if storage.is_file() and (read(storage.name).get("pair_revision")=="fixed-locate-channel-v92" or read(storage.name).get("revision") in ("placement-alignment-v8","grasp-stream-v9")):
            reads = g.get("alignment_http", [])
            ok = bool(ok and [r["kind"] for r in reads]==["depth","snapshot"]
                      and not reads[0]["reused"] and reads[1]["reused"]
                      and reads[0]["bytes"]==g["size"] and reads[1]["bytes"]>0
                      and all(0 < r["start_ns"]<=r["sent_ns"]<=r["headers_ns"]<=r["body_ns"] for r in reads)
                      and g["guest_request_ns"]<=reads[0]["start_ns"]<=reads[0]["body_ns"]<=g["guest_receive_ns"]
                      and g["guest_receive_ns"]<=g["check_ns"]<=reads[1]["start_ns"]<=reads[1]["body_ns"]
                      and reads[1]["body_ns"]<=g["alignment_final_check_ns"]<=g["capture_earliest_ns"]+1500000000)
        corrections.append(dict(verified=ok,command=moves[0]["command"],sequence=g["sequence"],corrected_xy_mm=[dx*1000,dy*1000],
                                measured_xy_mm=[d*1000 for d in delta]))
    return dict(verified=bool(placement["physical_pass"] and corrections and all(r["verified"] for r in corrections)),
                corrections=corrections,pre_release_error_mm=placement.get("before_first_request",{}).get("radial_error_mm"),
                final_mm=placement.get("final",{}).get("radial_error_mm"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=audit(args.trial)
    if args.save:(args.trial/"placement-feedback-audit.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["verified"] else 1)
