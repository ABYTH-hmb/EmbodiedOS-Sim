"""Calculate E navigation motion metrics from the two fixed, time-stamped navigation stages inside each B round."""
import json,math,sys
from pathlib import Path
sys.path.insert(0,"scripts/bench")
import common
nav_targets={s["id"]:s["input"]["target"]["pose"]["position_m"][:2] for s in common.fixed_skill_steps() if s["skill_name"]=="semantic-navigation"}
for arg in sys.argv[1:]:
    p=Path(arg);res=json.loads(p.read_text());windows=[]
    for condition,group in res["loads"].items():
        for row in group["rounds"]:
            file=Path(row["trajectory_file"])
            samples=[json.loads(l) for l in file.open()]
            for step in row["steps"]:
                if step["id"] not in {"source-navigation","carry-navigation"} or "submit_monotonic_ns" not in step:continue
                start=step["submit_monotonic_ns"];end=step["terminal_observed_monotonic_ns"]
                obs=[s for s in samples if start<=s["t_ns"]<=end]
                if not obs:continue
                sample=common.TrajectorySampler(None,hz=25);sample.samples=obs
                target=nav_targets[step["id"]]
                m=sample.compute_metrics(t_submit_ns=start)
                pos=step["base_pos_after"]
                windows.append(dict(load=condition,execution_id=step["execution_id"],phase=step["id"],status=step["status"],sample_count=len(obs),
                   submit_to_terminal_s=(end-start)/1e9,first_motion_s=m.get("ttfm_s"),rms_jerk_mps3=m.get("rms_jerk_mps3"),
                   path_length_m=m.get("path_length_m"),endpoint_xy_mm=1000*math.dist(pos[:2],target),
                   two_contact_fraction=sum(s["left_contact"] and s["right_contact"] for s in obs)/len(obs),
                   max_gap_ms=max((b["t_ns"]-a["t_ns"])/1e6 for a,b in zip(obs,obs[1:])) if len(obs)>1 else None))
    p.with_name("navigation-windows.json").write_text(json.dumps(windows,indent=2))
    from fixed_verdict import audit
    verdict=audit(p)
    print(len(windows),"observed navigation segments; physical acceptance",verdict["strict_pass"] if verdict else None,flush=True)
    if p.parent.parent.parent.name in {"L0-formal","D2-fair-formal","D2-opt1-formal"}:
        import subprocess
        result=subprocess.run([sys.executable,str(Path(__file__).with_name("formal_report.py"))])
        if result.returncode:
            print("Report refresh requires review; immutable measurements are saved",flush=True)
