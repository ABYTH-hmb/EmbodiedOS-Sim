"""Read fixed S4 navigation from its actual host command and per-execution native receipts."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path

from common import TrajectorySampler


def read(p):
    return json.loads(p.read_text())


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def p99(values):
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * .99
    return ordered[int(index)] + (ordered[math.ceil(index)] - ordered[int(index)]) * (index % 1)


def nav_metrics(trial, *, qualification_steps=None):
    fixed = read(trial / "fixed-result.json")
    if qualification_steps is None:
        overlap = read(trial / "s4-overlap.json")
        assert overlap["strict_s4_verified"]
    else:
        assert fixed.get("kind")=="navigation" and not fixed["formal"]
        assert len(qualification_steps)==4 and all(step["verified"] for step in qualification_steps)
        overlap = dict(steps=qualification_steps)
    terminal = read(trial / "motion-terminals.json")
    assert fixed["physical_pass"] and len(fixed["executions"]) == 4
    trajectory, = (trial / "trajectories").glob("*.jsonl")
    with trajectory.open() as src:
        trace = [json.loads(line) for line in src]
    assert all((x["instance_id"], x["generation"]) == (fixed["scene"], fixed["generation"]) for x in trace)
    assert all(a["t_ns"] < b["t_ns"] for a, b in zip(trace, trace[1:]))
    native = read(trial / "scheduler-during-transport.json")
    feedback = read(trial / "feedback-during-transport.json")
    rows = []
    for step in (1, 3):
        execution = fixed["executions"][step-1]
        stage = overlap["steps"][step-1]
        assert stage["execution"] == execution and stage["skill"] == "semantic-navigation" and stage["verified"]
        action, = [a for a in terminal["actions"] if a["task"] == "FollowRoute" and a["execution"] == execution]
        cmd, = [c for c in terminal["host_commands"] if c["command"] == action["invocation"] + ":command"]
        assert action["status"] == cmd["status"] == "succeeded" and cmd["type"] == "base_trajectory"
        window = [x for x in trace if stage["step_ns"][0] <= x["t_ns"] <= stage["step_ns"][1]]
        # Use the same absolute UTC clock for the simulation observation and command start/end.
        first, last = utc(cmd["started_at"]), utc(cmd["finished_at"] or cmd["updated_at"])
        samples = [x for x in window if first <= utc(x["observed_at"]) <= last and x["t_ns"] >= cmd["received_ns"]]
        assert len(samples) >= 5 and utc(window[-1]["observed_at"]) >= last
        sampler = TrajectorySampler(None)
        sampler.samples = samples
        metrics = sampler.compute_metrics(t_submit_ns=samples[0]["t_ns"])
        gaps = [(y["t_ns"] - x["t_ns"])/1e6 for x, y in zip(samples, samples[1:])]
        hz = 1000 * len(gaps) / sum(gaps)
        submission = read(trial / f"step-{step:02}-submitted.json")
        target = submission["requested_navigation_goal"]
        resolved = fixed["route_goals"][(step-1)//2]
        assert target["target_ref"] == resolved["target_ref"] and target["pose"]["frame_id"] == resolved["pose"]["frame_id"] == "world"
        asked_xy = target["pose"]["position_m"][:2]
        plan_xy = resolved["pose"]["position_m"][:2]
        end_xy = window[-1]["base_pos"][:2]
        start_xy = samples[0]["base_pos"][:2]
        distance = math.dist(plan_xy,start_xy)
        unit = [(z-a)/distance for z,a in zip(plan_xy,start_xy)]
        overshoot = max(0, max(sum((z-a)*d for z,a,d in zip(x["base_pos"][:2],plan_xy,unit)) for x in samples))
        held = [x["left_contact"] and x["right_contact"] for x in samples]
        expected_contact = all(held) if step == 3 else all(not x["left_contact"] and not x["right_contact"] for x in samples)
        sched = [x for x in native if x["invocation"] == action["invocation"]]
        reservations = [x for x in sched if x["scope"] == "reservation"]
        periods = [x for x in sched if x["scope"] == "control_period" and x["begun"] and x["ended"]]
        loops = [x for x in feedback if x["invocation"] == action["invocation"]]
        rows.append(dict(step=step, execution=execution, invocation=action["invocation"], command=cmd["command"],
                         command_start=cmd["started_at"], command_terminal=last.isoformat(), samples=len(samples),
                         observed_hz=hz, host_sample_interval_p99_ms=p99(gaps), max_sample_gap_ms=max(gaps),
                         rms_jerk_xy_mps3=metrics["rms_jerk_mps3"], path_length_m=metrics["path_length_m"],
                         requested_xy=asked_xy, resolved_xy=plan_xy, end_xy=end_xy,
                         submitted_goal_xy_error_mm=1000*math.dist(asked_xy,end_xy),
                         resolved_goal_xy_error_mm=1000*math.dist(plan_xy,end_xy),
                         goal_difference_mm=1000*math.dist(asked_xy,plan_xy), along_route_overshoot_mm=1000*overshoot,
                         both_contacts=sum(held), contact_verified=expected_contact,
                         reservation_count=len(reservations), native_period_count=len(periods),
                         feedback_loop_count=len(loops), four_loads_verified=stage["verified"],
                         physical_window_verified=expected_contact and 20<=hz<=50,
                         scheduler_wakeup_p99_ms=None if not periods else p99([(r["start_ns"]-r["release_ns"])/1e6
                               for r in periods if r.get("release_ns") is not None])))
    return dict(directory=trial.name, group=fixed["group"], application=fixed["clearance_repair"], scene=fixed["scene"],
                generation=fixed["generation"], navigation=rows, total_kernel_periods=sum(r["scope"]=="control_period" for r in native),
                formal_exp_e=False, source="existing fixed S4 transport, independent analysis of recorded command windows")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args=parser.parse_args()
    result=nav_metrics(args.trial)
    if args.save:
        path=args.trial / "navigation-control-audit.json"
        if path.exists():
            assert read(path)==result
        else:
            with path.open("x") as output:
                json.dump(result,output,indent=2,ensure_ascii=False)
    print(json.dumps(result,ensure_ascii=False))
