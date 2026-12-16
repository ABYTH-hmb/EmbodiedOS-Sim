"""Post-run checks for a refused or successful placement. Does not write to the trial."""
import json
from pathlib import Path
import math
import sys

def read(path):
    return json.loads(path.read_text())

def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def audit(box):
    gate = read(box/"gate-window.json")
    feedback = read(box/"feedback-window.json")
    commands = lines(box.parent/"host-command-receipts.jsonl")
    actions = [r for r in lines(box/"ability-invocations.jsonl")
               if r["skill"]=="place-object" and r["event"]=="action.terminal"]
    result = read(box/"design-qualification.json")
    rows = []
    for a in gate:
        if a["boundary"] != "placement-alignment":
            continue
        ident = a["invocation"]
        observed = [e for e in actions if e["invocation_id"] == ident]
        host = [r for r in commands if r["command"].startswith(ident+":")]
        motion = [g for g in gate if g["invocation"]==ident and g["boundary"]=="motion"]
        age = a["alignment_final_check_ns"]-a["capture_earliest_ns"] if "alignment_final_check_ns" in a else None
        r = dict(invocation=ident,frame=a["sequence"],generation=a["generation"],
                 host_capture=a.get("host_capture_ns"), first_ns=a.get("age_upper_ns"),
                 final_ns=age, approved=a.get("alignment_final_allowed", False),
                 hold=bool(a.get("hold_confirmed")), refused_before_submit=bool(a.get("alignment_expired_before_submit")),
                 terminal_count=len(observed), commands=len(host), dispatch_gates=len(motion),
                 action_index=observed[0]["sequence"] if observed else None,
                 execution=observed[0]["execution"] if observed else None,
                 matches=bool(observed and observed[0]["ability_task"]=="MoveEndEffector"
                              and observed[0]["execution"] in result["execution_ids"]),
                 fresh_source=bool(a["mode"]=="kernel" and a.get("post_request_motion") and
                       a.get("buffer_released") and a.get("sensor")=="camera.depth" and
                       a["generation"]==a["expected_generation"] and a["generation"] in result["generations"]
                       and 0<a["host_request_ns"]<=a["host_capture_ns"]<=a["host_serve_ns"]))
        if r["approved"]:
            delta = [v-u for u,v in zip(a["observed_position"][:2], a["expected_position"][:2])]
            scale = 0.005/max(0.005,math.hypot(*delta))
            r["correction_mm"] = 1000*math.hypot(*a["correction_xy_m"])
            r["verified"] = bool(r["matches"] and r["fresh_source"] and a["allowed"] and
                0<=age<=1_500_000_000 and len(motion)==len(host)==len(observed)==1 and
                observed[0]["status"]=="succeeded" and a["bound_m"]==0.005 and
                all(abs(u-scale*v)<1e-9 for u,v in zip(a["correction_xy_m"], delta)) and
                motion[0].get("allowed") and motion[0].get("runtime_ack") and
                motion[0]["generation"]==host[0]["generation"]==a["generation"] and
                motion[0]["scene"]==host[0]["scene"]==a["scene"] and
                motion[0]["reference"]==host[0]["command"] and
                motion[0]["sequence"]>a["sequence"] and
                motion[0]["host_capture_ns"]>a["host_capture_ns"] and
                0<=host[0]["received_ns"]-motion[0]["host_capture_ns"]<=1_500_000_000)
        else:
            r["verified"] = bool(r["matches"] and r["fresh_source"] and r["hold"] and
                not host and not motion and all(e["status"]=="failed" and
                e.get("error_code")=="VISION_REJECTED" for e in observed))
        rows.append(r)
    confirmed = False
    if len(rows)==2:
        x,y = rows
        if x["action_index"] and y["action_index"]:
            load = [a for a in actions if a["ability_task"]=="VerifyToolLoad" and
                    x["action_index"] < a["sequence"] < y["action_index"] and
                    a["execution"]==x["execution"] and a["status"]=="succeeded"]
            samples = [v for f in feedback for v in f["samples"] if f["task"]=="VerifyToolLoad" and
                       any(a["invocation_id"]==f["invocation"] for a in load)]
            confirmed = bool(x["refused_before_submit"] and x["terminal_count"]==1 and
                  x["final_ns"]>1_500_000_000 and x["verified"] and len(load)==1 and samples and
                  y["verified"] and y["approved"] and x["execution"]==y["execution"] and
                  x["generation"]==y["generation"] and x["invocation"]!=y["invocation"] and
                  x["host_capture"]<y["host_capture"] and x["frame"]<y["frame"])
    return dict(trial=box.parent.name,box=box.name,terminal=result["terminal"],
                alignment=rows,normal_descent=bool(len(rows)==1 and rows[0]["verified"]
                and rows[0]["approved"]),observed_recovery=confirmed)

if __name__=="__main__":
    print(json.dumps([audit(Path(p)) for p in sys.argv[1:]],indent=2))
