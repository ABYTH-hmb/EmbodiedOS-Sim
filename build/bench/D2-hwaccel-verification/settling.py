"""Verify continuous released-box stability in the terminal part of the saved physical trajectory."""
import json,math,sys
from pathlib import Path
def calculate(path):
    with path.open() as f:samples=[json.loads(l) for l in f if l.strip()]
    if not samples:return None
    end=samples[-1];g=end["generation"];pos=end["tote_pos"];first=end;latest=end
    count=0
    for sample in reversed(samples):
        if sample["generation"]!=g or sample["left_contact"] or sample["right_contact"]:break
        if latest["t_ns"]-sample["t_ns"]>500_000_000:break
        if max(abs(a-b) for a,b in zip(sample["tote_pos"],pos))>.001:break
        first=sample;latest=sample;count+=1
    secs=(end["t_ns"]-first["t_ns"])/1e9
    in_generation=[r for r in samples if r["generation"]==g]
    initial=in_generation[0]
    lifted_start=prior=None
    held_s=None if initial["left_contact"] or initial["right_contact"] else 0.0
    if held_s is not None:
        for row in in_generation:
            now=row["t_ns"]
            if not (row["left_contact"] and row["right_contact"] and row["tote_pos"][2]-initial["tote_pos"][2]>=.08):
                lifted_start=prior=None
                continue
            if prior is None or now-prior>500_000_000 or now<prior:lifted_start=now
            held_s=max(held_s,(now-lifted_start)/1e9);prior=now
    return {"lifted_dual_contact_s":held_s,"lifted_dual_contact_at_least_1s":held_s is not None and held_s>=1.0,"lift_threshold_m":.08,"settled_observed_s":secs,"settled_samples":count,"released_for_at_least_1s":secs>=1,
            "max_gap_s":.5,"axis_tolerance_mm":1,"final_xy_mm":1000*math.hypot(pos[0]-1.19,pos[1]-1.29),"source":str(path)}
if __name__=="__main__":
    for arg in sys.argv[1:]:
        p=Path(arg);record=calculate(p);p.with_suffix(".settling.json").write_text(json.dumps(record,indent=2))
        print(p.parent.name,record["settled_observed_s"],record["final_xy_mm"])
