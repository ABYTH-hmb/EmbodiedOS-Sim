"""Separate command-to-settle distance from physical drift after first sampled confirmed hold."""
import json, math, sys
from pathlib import Path
from statistics import median

for arg in sys.argv[1:]:
    p=Path(arg)
    trials=json.loads((p/"result.json").read_text())["rounds"]
    rows=[]
    for r in trials:
        file=p/f'motion-{r["round"]:02}.jsonl'
        if not file.exists() or not r.get("clock",{}).get("request_ns"):continue
        samples=[json.loads(s) for s in file.open()];t=r["clock"]["request_ns"]
        at_or_after=[s for s in samples if s["t_ns"]>=t]
        pre=[s for s in samples if s["t_ns"]<t]
        hold=next((s for s in at_or_after if s["in_hold"]),None)
        outcomes=r.get("stop_outcomes",[])
        confirmed=bool(outcomes and outcomes[-1].get("safe") is True and outcomes[-1].get("physical_state")=="hold")
        distance=r.get("stopping_distance_mm")
        row={"round":r["round"],"sampled_motion_before_request":bool(pre and not pre[-1]["in_hold"]),"request_to_settle_mm":distance,
            "command_to_first_sampled_hold_ms":(hold["t_ns"]-t)/1e6 if hold else None,
            "first_sampled_hold_to_settle_xy_mm":math.dist(hold["base_pos"][:2],r["pos_after_settle"][:2])*1000 if hold and r.get("pos_after_settle") else None,
            "hold_confirmed_by_skill":confirmed,"strict_request_to_settle_pass":bool(r.get("motion_started_before_stop") and confirmed and distance is not None and distance<5),
            "n_samples_after_request":len(at_or_after)}
        rows.append(row)
    (p/"hold-metrics.json").write_text(json.dumps(rows,indent=2))
    print(p, len(rows),sum(row["hold_confirmed_by_skill"] for row in rows),sum(row["strict_request_to_settle_pass"] for row in rows))
