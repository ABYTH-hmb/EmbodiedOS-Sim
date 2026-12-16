import argparse, json, math, random
from pathlib import Path
from statistics import median
p=argparse.ArgumentParser();p.add_argument("source",type=Path);a=p.parse_args()
rows=[]
for r in sorted(a.source.glob("round-*/result.json")):
    s=json.loads(r.read_text())["s3_live_ai"] or {}
    phys=s.get("physical") or {};steps=[st.get("status") for t in s.get("tasks",[]) for st in t.get("subtasks",[])]
    xy=phys.get("end_place_err_xy_mm");z=phys.get("max_tote_lift_m")
    passed=bool(s.get("status")=="completed" and steps==["completed"]*4 and xy is not None and xy<=5 and z is not None and z>=.08 and phys.get("end_grippers_released"))
    trajectory=r.parent/"s3-trajectory.jsonl"
    from settling import calculate
    stability=calculate(trajectory) if trajectory.is_file() else None
    rows.append(dict(round=r.parent.name,workflow=s.get("workflow_id"),status=s.get("status"),steps=steps,ttfp_s=s.get("ttfp_s"),ttfm_s=s.get("ttfm_s"),prompt_to_end_s=s.get("e2e_wct_s"),xy_mm=xy,lift_m=z,physical_samples=phys.get("sample_count"),strict_pass=passed,stability=stability,tokens=(s.get("metering") or {}).get("total_tokens"),error=s.get("error")))
def interval(key):
    vals=[r[key] for r in rows if r["status"]=="completed" and r[key] is not None]
    if not vals:return None
    rng=random.Random(7)
    med=sorted(median(rng.choices(vals,k=len(vals))) for _ in range(2000))
    return dict(n=len(vals),minimum=min(vals),p50=median(vals),maximum=max(vals),median_bootstrap_95=[med[49],med[1949]])
summary=dict(attempts_with_result=len(rows),strict_passed=sum(r["strict_pass"] for r in rows),prompt_to_end_s=interval("prompt_to_end_s"),xy_mm=interval("xy_mm"),rows=rows)
(a.source/"summary.json").write_text(json.dumps(summary,indent=2))
print(a.source.name,summary["strict_passed"],len(rows),summary["prompt_to_end_s"],summary["xy_mm"])
