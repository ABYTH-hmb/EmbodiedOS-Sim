"""Check real scene clock progression against host monotonic time without changing samples."""
import argparse
import json
from datetime import datetime
from pathlib import Path


def inspect(path):
    count = 0
    previous = None
    jumps = []
    longest = 0
    with path.open() as f:
        for line in f:
            if not line.endswith("\n"):
                raise ValueError("Incomplete trajectory")
            sample = json.loads(line)
            ns = sample["t_ns"]
            observed = datetime.fromisoformat(sample["observed_at"].replace("Z", "+00:00"))
            if observed.tzinfo is None:
                raise ValueError("Missing clock zone")
            if previous is None:
                first = (ns, observed)
            else:
                gap = (ns-previous[0])/1e9
                if gap <= 0:
                    raise ValueError("Non-increasing monotonic clock")
                longest = max(longest, gap)
                wall = (observed-previous[1]).total_seconds()
                # Flag large clock disagreements for inspection, without assuming a cause.
                if abs(wall-gap) >= 1.0:
                    jumps.append(dict(before_line=count, after_line=count+1, monotonic_s=gap,
                                      before=previous[1].isoformat(), after=observed.isoformat(),
                                      scene_s=wall, difference_s=wall-gap))
            previous = (ns, observed)
            count += 1
    if count < 2:
        raise ValueError("Need at least two samples")
    span = (previous[0]-first[0])/1e9
    hz = (count-1)/span
    return dict(samples=count, monotonic_span_s=span, scene_span_s=(previous[1]-first[1]).total_seconds(),
                actual_hz=hz, rate_in_range=20 <= hz <= 50, max_monotonic_gap_s=longest,
                clock_anomalies=jumps, requires_review=bool(jumps or not 20 <= hz <= 50))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for box in sorted(args.trial.glob("box-??")):
        path = box/"transport/round-01/s3-trajectory.jsonl"
        if args.save and not (path.parent/"result.json").is_file():
            raise ValueError("Archive only closed trajectories")
        record = dict(trial=args.trial.name, box=box.name, **inspect(path))
        if args.save:
            folder = args.trial.parent/"D2-opt2-integration/ce-validation/reviews"
            dest = folder/(args.trial.name+"-"+box.name+"-clock.json")
            if dest.exists():
                if json.loads(dest.read_text()) != record:
                    raise ValueError("Evidence changed")
            else:
                with dest.open("x") as out:
                    json.dump(record, out, indent=2)
        print(json.dumps(record))
