"""Read original and repeat chain approvals without pooling policies or treating static boxes as placed."""
import argparse
import json
from pathlib import Path
import tempfile

def read(p):
    return json.loads(p.read_text())

def box_evidence(folder,row,guarded):
    rd=folder/"transport/round-01"
    first=read(rd/"first-ready-proposal.json") if (rd/"first-ready-proposal.json").is_file() else {}
    approved=read(rd/"s3-approved.json") if (rd/"s3-approved.json").is_file() else {}
    checks=[read(f) for f in sorted(rd.glob("scope-check-*.json"))]
    if checks:
        if not first or checks[0]["proposal"]!=first["proposal"] or checks[0]["revision"]!=first["revision"]:
            raise ValueError("First checked revision differs from original: "+str(folder))
        if any(c["conversation"]!=first["conversation"] for c in checks) or len(checks)>2:
            raise ValueError("Scope checks belong to different plans: "+str(folder))
    matched=bool(approved and checks and checks[-1]["proposal"]==approved["proposal"] and
                 checks[-1]["revision"]==approved["revision"] and checks[-1]["conversation"]==approved["conversation"] and
                 approved["workflow"]==row.get("workflow") and checks[-1]["model_matches"])
    replacement=bool(matched and len(checks)==2 and not checks[0]["model_matches"] and
                     checks[0]["proposal"]!=checks[1]["proposal"])
    if guarded and approved and (not matched or row.get("approval_checked")!=matched or row.get("replacement_approved")!=replacement):
        raise ValueError("Unverified approval linkage for "+str(folder))
    return dict(box=row["box_in_chain"],workflow=row.get("workflow"),checks=len(checks),
                scope_model=checks[0]["device_model"] if checks else None,first_model_compatible=checks[0]["model_matches"] if checks else None,
                submitted=row["submitted"],approved=bool(approved),checked_and_approved=matched,replacement_approved=replacement,
                executed_steps=len(set(x for x in row["execution_ids"] if x)),physical_pass=row["physical_success"],
                e2e_s=row.get("elapsed_s"),successful_placement_error_mm=row["final_xy_mm"] if row["physical_success"] else None)

def summarize(work):
    trials=[]
    for spec in read(work/"chain-idle-order.json")["runs"]:
        roots=[work.parent/spec["directory"],*sorted(work.parent.glob(spec["directory"]+"-a[0-9]*"))]
        for trial in roots:
            path=trial/"chain-result.json"
            if not path.exists():continue
            res=read(path)
            assert res["group"]==spec["group"] and res["pair"]==spec["pair"] and (res["attempt"]==1)==res["formal"]
            guarded=res.get("approval_policy")=="live_scope_and_task_model_v2"
            boxes=[box_evidence(work.parent/r["box_directory"],r,guarded) for r in res["rounds"]]
            trials.append(dict(pair=spec["pair"],group=spec["group"],attempt=res["attempt"],formal=res["formal"],passed=res["passed"],
                               approval_policy=res.get("approval_policy","original"),directory=trial.name,boxes=boxes))
    return trials

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    result=summarize(args.work)
    if args.save:
        with tempfile.NamedTemporaryFile("w",dir=args.work,delete=False) as out:
            json.dump(result,out,indent=2,ensure_ascii=False);out.write("\n")
        Path(out.name).replace(args.work/"chain-approval-audit.json")
    print(json.dumps([dict(group=t["group"],pair=t["pair"],attempt=t["attempt"],passed=t["passed"],
                           approved_replacements=sum(b["replacement_approved"] for b in t["boxes"])) for t in result]))
