"""Audit fresh geometry recovery at the first actual grasp arm clearance of a native workflow."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path
from verify_mechanism_trial import analyze

def read(p):
    return json.loads(p.read_text())
def lines(p):
    with p.open() as f:
        return [json.loads(line) for line in f]

def checked_pose(source):
    seen=source["located_pose"]
    requested=source["requested_pose"]
    a,b=seen["observed_at"],requested["observed_at"]
    def instant(v):
        return datetime.fromisoformat(v[:-1]+"+00:00" if v.endswith("Z") else v)
    left,right=instant(a),instant(b)
    equal=(left.tzinfo is not None and right.tzinfo is not None and left==right and seen.keys()==requested.keys()
           and all(seen[k]==requested[k] for k in seen if k!="observed_at")
           and source["located_extent"]==source["requested_extent"] and source["target_revision"]==requested["revision"])
    return dict(verified=equal,located_time=a,requested_time=b,identical_spelling=a==b)


def audit(trial, *, review_route_retry=False):
    base=analyze(trial)
    clock=read(trial/"clock-workflow-validation.json")
    gate=read(trial/"frame-gate-workflow.json")
    stats=read(trial/"transport-mechanisms.json")
    before,after=stats["before"],stats["after"]
    blocks=read(trial/"grasp-dispatch-transport.json")
    issued=read(trial/"issued-clearance-transport.json")
    host=lines(trial/"host-command-receipts.jsonl")
    events=lines(trial/"ability-invocations.jsonl")
    trace=lines(trial/"transport/round-01/s3-trajectory.jsonl")
    step={r["invocation_id"]:r for r in events if r["workflow"]==base["workflow"] and r["event"]=="action.started"}
    cmd=[r for r in gate["events"] if r["boundary"]=="motion"]
    rec=[r for r in gate["events"] if r["boundary"]=="clearance-reobservation"]
    accepted=[r for r in gate["events"] if r["allowed"]]
    rejected=[r for r in gate["events"] if not r["allowed"]]
    checks=[]
    for b in blocks:
        try:
            source,=[i["source"] for i in issued if i["source"]["invocation"]==b["candidate_invocation"]
                     and i["candidate"]==b["candidate"] and all(i["targets"].get(k)==v for k,v in b["targets"].items())]
            safety,=[m for m in cmd if m["invocation"]==b["invocation"] and m["reference"]==b["command"]]
            post,=[h for h in host if h["command"]==b["command"] and h["scene"]==b["scene"] and h["generation"]==b["generation"]]
            own=[step[i] for i in (b["locate_invocation"],b["candidate_invocation"],b["invocation"])]
            source_pose=checked_pose(source)
            linked=(source_pose["verified"] and len({o["execution"] for o in own})==1 and all(o["skill"]=="grasp-object" for o in own)
                    and [o["ability_task"] for o in own]==["LocateObject","GenerateCandidates","MoveEndEffector"]
                    and [o["sequence"] for o in own]==sorted(o["sequence"] for o in own)
                    and own[0]["execution"] in base["executions"] and source["scene"]==b["scene"]==safety["scene"]
                    and source["generation"]==b["generation"]==safety["generation"] and b["source_sha256"]==source["sha256"]
                    and b["safety_sha256"]==safety["sha256"] and safety.get("runtime_ack") and safety["allowed"]
                    and b["allowed"] and b["mode"]=="reobserve")
            review=dict(invocation=b["invocation"],execution=own[0]["execution"],command=b["command"],linked=bool(linked),source_pose=source_pose)
            if b.get("revalidated"):
                frame,=[r for r in rec if r["invocation"]==b["invocation"] and r["reference"]==b["command"]]
                age_new=(post["received_ns"]-frame["host_capture_ns"])/1e9
                age_safety=(post["received_ns"]-safety["host_capture_ns"])/1e9
                age_old=(post["received_ns"]-source["host_capture_ns"])/1e9
                geo=b["new_geometry"]
                orig,plan=source["original_geometry"],source["planning_geometry"]
                same_identity=all(v["scene"]==b["scene"] and v["generation"]==b["generation"] for v in (geo,orig,plan))
                delta=max([b["base_delta_m"],*b["locate_geometry_deltas_m"].values(),*b["planning_geometry_deltas_m"].values()])
                shape=(set(geo["objects"])==set(orig["objects"])==set(plan["objects"])==set(b["locate_geometry_deltas_m"])==set(b["planning_geometry_deltas_m"])
                       and "object/"+source["scene_source_id"] in geo["objects"])
                verified=(linked and same_identity and shape and b["kernel_allowed"] is False and b["recovery_hold_confirmed"]
                          and b["age_lower_ns"]>1_500_000_000 and b["new_sequence"]==frame["sequence"]==b["admitted_source_sequence"]
                          and b["new_sequence"]>max(b["source_sequence"],b["safety_sequence"]) and frame["allowed"] and frame["buffer_released"]
                          and b["new_sha256"]==frame["sha256"] and 0<=delta<=b["geometry_limit_m"]==.0001
                          and 0<=age_new<=1.5 and 0<=age_safety<=1.5 and age_old>1.5
                          and all(0<=b[k]<=1_500_000_000 for k in ("new_final_age_upper_ns","safety_final_age_upper_ns")))
                review.update(verified=bool(verified),revalidated=True,original_age_at_host_s=age_old,new_age_at_host_s=age_new,
                              safety_age_at_host_s=age_safety,max_geometry_delta_m=delta,new_source=frame["sha256"],
                              geometric_objects=len(geo["objects"]))
            else:
                review.update(verified=bool(linked and b["kernel_allowed"] and b["age_upper_ns"]<=1_500_000_000),revalidated=False)
        except (ValueError,KeyError,TypeError) as exc:
            review=dict(verified=False,invocation=b.get("invocation"),error=str(exc)[:150])
        checks.append(review)
    rebound=sum(b.get("revalidated",False) for b in blocks)
    check_accepts=len(accepted)+sum(b.get("kernel_allowed") is True for b in blocks)+2*rebound
    check_rejects=len(rejected)+sum(b.get("kernel_allowed") is False for b in blocks)
    balanced=(check_accepts==after["vision_frame_accepts"]-before["vision_frame_accepts"] and
              check_rejects==after["vision_frame_rejects"]-before["vision_frame_rejects"])
    first_arm=next((r for r in cmd if r["task"]=="MoveEndEffector" and step.get(r["invocation"],{}).get("skill")=="grasp-object"),{})
    first=bool(checks and checks[0]["invocation"]==first_arm.get("invocation") and checks[0].get("revalidated"))
    boot=read(trial/"exp_a/boot-evidence.json")
    expected_group="Opt1+Opt2" if "periodic-control-accounting" in boot["mechanisms"] else "Opt2"
    first_admitted=bool(checks and checks[0]["invocation"]==first_arm.get("invocation") and checks[0].get("verified"))
    strict_gate = bool(gate["unique_host_commands"] and len(host)==len(cmd)==gate["host_motion_matches"]
                       and not rejected and all(g["allowed"] and g["buffer_released"] for g in gate["events"]))
    route_review = None
    if review_route_retry and rejected:
        from audit_chain_route_retry import audit_route_retry
        route_review = audit_route_retry(gate["events"],host,trace)
    admitted=bool(base["group"]==expected_group and base["physical"] and base["scheduler_condition"] and base["buffer"] and base["queue"]
                  and (strict_gate or route_review and route_review["verified"])
                  and all(c["verified"] for c in checks) and first_admitted and rebound==len(rec) and balanced
                  and len({(r["instance_id"],r["generation"]) for r in trace})==1
                  and len(base["executions"])==4 and base["task_statuses"]==["completed"]*4)
    return dict(verified=bool(admitted and first),all_dispatches_verified=admitted,strict_gate=strict_gate,route_retry_review=route_review,group=expected_group,workflow=base["workflow"],executions=base["executions"],physical=base["physical"],
                elapsed_s=base["elapsed_s"],final_xy_mm=base["final_xy_mm"],settling=clock["settling"],queue=base["queue"],
                buffer=base["buffer"],dedicated_schedule_enabled=(expected_group=="Opt1+Opt2"),scheduler_condition=base["scheduler_condition"],first_arm_revalidated=first,
                check_accepts=check_accepts,check_rejects=check_rejects,counters_match=balanced,actions=checks)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--chain",action="store_true",help="Accept a fresh original first frame or a fully verified re-observation")
    parser.add_argument("--review-route-retry", action="store_true",help="Also audit an actual rejected-and-held navigation command in a separate diagnostic")
    args=parser.parse_args()
    v=audit(args.trial, review_route_retry=args.review_route_retry)
    if args.out:
        with args.out.open("x") as f:json.dump(v,f,indent=2)
    print(json.dumps({k:v[k] for k in ("verified","physical","elapsed_s","final_xy_mm","first_arm_revalidated","counters_match")}))
    raise SystemExit(0 if v["all_dispatches_verified" if args.chain else "verified"] else 1)
