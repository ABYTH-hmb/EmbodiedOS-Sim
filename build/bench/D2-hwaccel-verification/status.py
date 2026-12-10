"""Summarize completed artifacts and last line for each active suite without exposing credentials."""
from pathlib import Path
import datetime,json
print(datetime.datetime.now().astimezone().isoformat())
base=Path("build/bench")
for name in ["D2-opt1-KVM-design-short","D2-fair-KVM-waypoint3-r1","D2-fair-KVM-waypoint3-suite-r1","D2-fair-KVM-design-short","L0-KVM-comparison-S3","L0-KVM-comparison-suite-r1","L0-design-short","D2-opt1-KVM-waypoint3-r1"]:
    d=base/name
    if not d.exists():continue
    selected=sorted(d.glob("round-*"))[-1:] if "short" in name else [d/"exp_a"] if "-suite" not in name else [d]
    for p in selected:
        f=p/"result.json"
        if f.is_file() and "s3_live_ai" in (j:=json.loads(f.read_text())):
            r=j["s3_live_ai"] or {}; print(name,p.name,r.get("status"),r.get("e2e_wct_s"),(r.get("physical") or {}).get("end_place_err_xy_mm"),r.get("error"),flush=True)
        else:
            logs=list(p.glob("*.log"))
            if logs:
                l=max(logs,key=lambda x:x.stat().st_mtime)
                lines=l.read_text(errors="replace").splitlines()
                print(name,p.name,l.name,lines[-1][:196] if lines else "starting")
