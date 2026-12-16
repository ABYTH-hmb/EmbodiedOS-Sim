"""Read the two navigation legs of a measured native S4 fixed transport."""
import argparse
import json
from pathlib import Path

from common import TrajectorySampler, percentile


def read(path):
    return json.loads(path.read_text())


def summarize(trial):
    raw = read(trial / "result.json")["loads"]["S4"]["rounds"][0]
    proof = read(trial / "s4-overlap.json")
    if not proof["strict_s4_verified"]:
        raise ValueError("Missing verified four-load overlap")
    trace_path = trial / "trajectories" / Path(raw["trajectory_file"]).name
    with trace_path.open() as log:
        trace = [json.loads(line) for line in log]
    if not trace or {s["generation"] for s in trace} != {raw["generation"]}:
        raise ValueError("Trace does not belong to a single measured generation")
    sim_scene = read(trial / "formal-start.json")["scene"]
    if {s["instance_id"] for s in trace} != {sim_scene}:
        raise ValueError("Scene identity mismatch")
    if any(a["t_ns"] >= b["t_ns"] for a, b in zip(trace, trace[1:])):
        raise ValueError("Non-monotonic trajectory")
    legs = [s for s in raw["steps"] if s["skill_name"] == "semantic-navigation"]
    if len(legs) != 2 or len(raw["nav_errors_mm"]) != 2:
        raise ValueError("Expected one empty and one loaded navigation")
    rows = []
    for index, (step, error) in enumerate(zip(legs, raw["nav_errors_mm"])):
        lo, hi = step["submit_monotonic_ns"], step["terminal_observed_monotonic_ns"]
        samples = [s for s in trace if lo <= s["t_ns"] <= hi]
        if len(samples) < 4 or step["status"] != "completed":
            raise ValueError("Incomplete navigation trace")
        # Only the existing offline metric calculation is used. No service request is made.
        sampler = TrajectorySampler(client=None)
        sampler.samples = samples
        metrics = sampler.compute_metrics(t_submit_ns=lo)
        intervals = sorted((b["t_ns"] - a["t_ns"]) / 1e6 for a, b in zip(samples, samples[1:]))
        contact = sum(bool(s["left_contact"] and s["right_contact"]) for s in samples)
        rows.append(dict(leg="carry" if index else "empty", execution=step["execution_id"],
                         window_ns=[lo, hi], samples=len(samples), observed_hz=(len(samples)-1)/metrics["duration_s"],
                         interval_p99_ms=percentile(intervals, 99), interval_max_ms=intervals[-1],
                         both_grippers_contact_samples=contact, path_length_m=metrics["path_length_m"],
                         rms_base_jerk_mps3=metrics["rms_jerk_mps3"], navigation_error_mm=error))
    return dict(trial=trial.name, scope="two legs within a fixed transport", scene=sim_scene,
                generation=raw["generation"], source=str(trace_path.relative_to(trial)), legs=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    data = summarize(args.trial)
    if args.save:
        with (args.trial / "navigation-leg-measurements.json").open("x") as output:
            json.dump(data, output, indent=2)
    print(json.dumps(data, indent=2))
