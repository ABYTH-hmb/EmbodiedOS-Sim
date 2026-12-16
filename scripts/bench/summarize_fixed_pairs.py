"""Reconcile the two formal S2 cells with their original skill and physical receipts."""
import argparse
import json
import statistics
import sys
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def summarize(work):
    sys.path.insert(0,str(work.parent/"D2-hwaccel-verification"))
    from fixed_verdict import audit
    order=read(work/"fixed-idle-order.json")["runs"]
    cells=[c for c in read(work/"formal-matrix.json")["formal_cells"]
           if c["scenario"]=="S2" and c["experiment"]=="A/B" and c["load"]=="idle"]
    groups=[]
    for cell in cells:
        plans={s["pair"]:s for s in order if s["group"]==cell["group"]}
        rows=[]
        assert len(plans)==cell["target"] and len(cell["trials"])==cell["attempted"]
        for saved in cell["trials"]:
            trial=work.parent/saved["directory"]
            result=read(trial/"fixed-result.json")
            assert result==saved and all(result[k]==v for k,v in plans[result["pair"]].items())
            sent=sorted(trial.glob("step-??-submitted.json"))
            assert sent and result["submitted"]
            raw_path=trial/"result.json"
            if raw_path.exists():
                raw=read(raw_path)["loads"]["idle"]["rounds"][0]
                physical=audit(raw_path)
                assert result["physical_pass"]==bool(physical and physical["strict_pass"])
                steps=raw["steps"]
                ids=[s["execution_id"] for s in steps if s.get("execution_id")]
                assert ids==result["executions"] and result["elapsed_s"]==raw["wct_s"]
                if result["passed"]:
                    assert len(steps)==len(set(ids))==len(sent)==4 and all(s["status"]=="completed" for s in steps)
                    assert result["queue_verified"] and result["gate_verified"] and result["vision_verified"]
                    assert result["posture_command_linked"] and result["scheduler_verified"]
                    assert result["physical_pass"] and result["mechanism_pass"]
                    assert all(read(trial/f"step-{i:02}-response.json")["execution"]==eid for i,eid in enumerate(ids,1))
                    if cell["group"]=="Opt1+Opt2":
                        cyc=read(trial/"control-period-verification.json")
                        assert cyc["verified"] and cyc["native_jobs"]==cyc["matched"]==result["matched_periods"]
            else:
                assert not result["passed"]
            rows.append({k:result.get(k) for k in ("directory","pair","passed","physical_pass","elapsed_s","ttfm_s",
                        "goal_completion","spl","final_xy_mm","held_s","settled_s","worker_jobs","matched_periods","review_reason")})
        passed=[r for r in rows if r["passed"]]
        assert (len(passed),len(rows)-len(passed),cell["target"]-len(rows))==(cell["passed"],cell["failed"],cell["missing"])
        groups.append(dict(group=cell["group"],target=cell["target"],attempted=len(rows),passed=len(passed),failed=cell["failed"],
                           missing=cell["missing"],passed_median_s=statistics.median(r["elapsed_s"] for r in passed) if passed else None,
                           trials=rows))
    return groups


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    groups=summarize(args.work)
    if args.save:
        path=args.work/"fixed-idle-summary.json"
        temp=path.with_suffix(".tmp")
        temp.write_text(json.dumps(groups,ensure_ascii=False,indent=2)+"\n")
        temp.replace(path)
    print(json.dumps([{k:v for k,v in group.items() if k!="trials"} for group in groups],ensure_ascii=False))
