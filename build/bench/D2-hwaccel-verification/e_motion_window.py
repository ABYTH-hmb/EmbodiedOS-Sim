"""Compare whole-trial and moving-base jerk in the original Exp-E trajectories."""
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, "scripts/bench")
import common


def window(record):
    path = Path(record["trajectory_file"])
    with path.open() as stream:
        samples = [json.loads(line) for line in stream]
    first, last = samples[0], samples[-1]
    start_xy, end_xy = first["base_pos"][:2], last["base_pos"][:2]
    if math.dist(start_xy, end_xy) < .02:
        return {"round": record["round"], "status": "insufficient_net_motion"}
    start = next(i for i, s in enumerate(samples) if math.dist(s["base_pos"][:2], start_xy) > .001)
    end = max(i for i, s in enumerate(samples) if math.dist(s["base_pos"][:2], end_xy) > .001)
    moving = samples[start-1:end+2]
    if len(moving) < 5:
        return {"round": record["round"], "status": "insufficient_samples"}
    sampler = common.TrajectorySampler(None)
    sampler.samples = moving
    stats = sampler.compute_metrics()
    return dict(round=record["round"], status="measured", source=str(path), samples=len(samples),
                moving_samples=len(moving), trial_s=record["total_s"],
                whole_jerk=record["rms_jerk_mps3"], moving_jerk=stats["rms_jerk_mps3"],
                motion_window_s=stats["duration_s"], distance_m=stats["path_length_m"],
                before_motion_s=(moving[0]["t_ns"]-first["t_ns"])/1e9,
                after_arrival_s=(last["t_ns"]-moving[-1]["t_ns"])/1e9,
                p99_interval_ms=record["sample_interval_ms"]["p99"])


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        p = Path(arg)
        rows = [window(record) for record in json.loads(p.read_text())["loads"]["idle"]["rounds"]]
        measured = [row for row in rows if row["status"] == "measured"]
        metrics = ["trial_s", "whole_jerk", "moving_jerk", "motion_window_s", "distance_m",
                   "before_motion_s", "after_arrival_s", "p99_interval_ms"]
        medians = {key: statistics.median(row[key] for row in measured) for key in metrics} if measured else {}
        p.with_name("physical-motion-window.json").write_text(json.dumps(dict(
            submitted=len(rows), measured=len(measured), displacement_threshold_m=.001,
            medians=medians, rounds=rows), indent=2))
        print(p.parent, len(measured), medians)
