"""Read each finished four-step trial once, confirm its physical outcome, and retain its evidence."""
import json
import os
import sys
from pathlib import Path

from settling import calculate


def audit(result_path):
    source = Path(result_path)
    published = json.loads(source.read_text())
    rec = published["loads"][published.get("measured_load","idle")]["rounds"][0]
    trajectory = Path(rec["trajectory_file"])
    if not trajectory.is_file():
        return None
    cache_path = source.with_name("physical-outcome.json")
    signature = dict(bytes=trajectory.stat().st_size, mtime_ns=trajectory.stat().st_mtime_ns,
                     result_mtime_ns=source.stat().st_mtime_ns, criteria_version=1)
    if cache_path.exists():
        cached = json.loads(cache_path.read_text())
        if cached.get("signature") == signature:
            return cached
    physical = calculate(trajectory)
    if physical is None:
        return None
    steps = [v["status"] for v in rec["steps"]]
    checks = dict(four_steps=(steps==["completed"]*4 and rec["gc_stage"]==4),
                  lift_at_least_80mm=rec["lift_height_mm"]>=80,
                  dual_contact_for_1s=physical["lifted_dual_contact_at_least_1s"],
                  grippers_released=bool(rec.get("end_grippers_released")),
                  settled_for_1s=physical["released_for_at_least_1s"],
                  final_xy_at_most_5mm=physical["final_xy_mm"]<=5)
    receipt = dict(source=str(source), signature=signature, elapsed_s=rec["wct_s"],
                   xy_mm=physical["final_xy_mm"], checks=checks, strict_pass=all(checks.values()),
                   physical=physical, step_states=steps)
    tmp = cache_path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(receipt, indent=2))
    os.replace(tmp, cache_path)
    return receipt


if __name__=="__main__":
    for arg in sys.argv[1:]:
        receipt=audit(Path(arg))
        print(arg, "unmeasured" if receipt is None else ("pass" if receipt["strict_pass"] else "fail"))
