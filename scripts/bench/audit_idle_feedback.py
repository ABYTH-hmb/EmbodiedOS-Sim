"""Audit application feedback timing and native budget receipts in the enrolled idle single-box runs."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from common import percentile


def read(path):
    return json.loads(path.read_text())


def summarize(values):
    return dict(n=len(values), median=percentile(sorted(values), 50) if values else None,
                p99=percentile(sorted(values), 99) if values else None)


def inspect(trial, row, group):
    raw = read(trial / "transport/round-01/result.json")["s3_live_ai"]
    gate = read(trial / "transport-mechanisms.json")
    before, after = gate["before"], gate["after"]
    delta = {key: after[key] - before[key] for key in ("jobs_completed","jobs_cpu_caliber","jobs_over_budget",
             "accel_worker_grants","accel_worker_finishes","buffer_imported_objects","vision_frame_rejects",
             "vision_frame_accepts","registered","registration_rejects","mode_switches")}
    if raw["workflow_id"] != (row["workflow"] or "") or raw["status"] != row["status"]:
        raise ValueError(f"Different formal identity in {trial}")
    invocations = defaultdict(set)
    executed = set(row["executions"])
    with (trial / "ability-invocations.jsonl").open() as source:
        for line in source:
            event = json.loads(line)
            if event.get("workflow") == row["workflow"] and event.get("execution") in executed:
                invocations[event["invocation_id"]].add(event["execution"])
    burst_rows = read(trial / "feedback-during-transport.json")
    wake, wall, cpu, lateness = [], [], [], []
    samples = 0
    for burst in burst_rows:
        if len(invocations[burst["invocation"]]) != 1 or burst["interval_ns"] != 20_000_000:
            raise ValueError(f"Unmatched feedback interval in {trial}")
        previous = None
        for sample in burst["samples"]:
            start, end, release = sample["start_ns"], sample["finish_ns"], sample["release_ns"]
            if end < start or (previous is None) != (release is None):
                raise ValueError("Invalid feedback sample or release")
            if release is not None:
                if not previous <= release <= start:
                    raise ValueError("Actual callback has an inconsistent release clock")
                wake.append((start-release)/1e6)
                lateness.append((end-release-burst["interval_ns"])/1e6)
            wall.append((end-start)/1e6)
            cpu.append(sample["thread_cpu_ns"]/1e6)
            previous = end
            samples += 1
    workers = read(trial / "worker-during-transport.json")
    if any(len(invocations[v["invocation"]]) != 1 for v in workers):
        raise ValueError("Unmatched worker callback")
    counts = Counter(v["task"] for v in workers if v["terminal"] == 3 and v["reaped"])
    budgets = []
    reservations = []
    if group == "Opt1+Opt2" and row["workflow"]:
        checks = read(trial / "control-period-verification.json")
        if not (checks["verified"] and checks["workflow"] == row["workflow"] and
                checks["matched"] == samples == delta["jobs_completed"]):
            raise ValueError("Missing one-to-one native control-period accounting")
        budgets = [record["exhaustions"] for record in checks["data"]]
        reservations = [r for r in read(trial/"scheduler-during-transport.json") if r["scope"]=="reservation"]
    elif delta["jobs_completed"] != 0:
        raise ValueError("Unexpected native control-period jobs")
    # Callback wall durations include device waits. They are not periodic deadline misses.
    whole = defaultdict(list)
    for r in reservations:
        if not r["registered"] or not r["unregistered"] or len(invocations[r["invocation"]]) != 1:
            raise ValueError("Incomplete whole-callback reservation")
        cls = str(r["task_class"])
        whole[cls].append(dict(task=r["task"], wall_ms=(r["end_ns"]-r["start_ns"])/1e6,
            cpu_ms=(r["after_cpu_ns"]-r["before_cpu_ns"])/1e6,
            exhaustions=r["after_cbs_exhaustions"]-r["before_cbs_exhaustions"]))
    return dict(directory=trial.name,pair=row["pair"],workflow=row["workflow"],model_run=row.get("model_run"),
                passed=bool(row["physical"] and row["mechanism_verified"]),abi_before=before["abi_version"],
                abi_after=after["abi_version"],deltas=delta,finished_workers=dict(counts),cycles=samples,
                timed_releases=len(wake),missed_release_plus_period=sum(v>0 for v in lateness),
                first_samples_without_release=samples-len(wake),native_period_exhaustions=sum(budgets) if budgets else None,
                native_periods_with_exhaustions=sum(v>0 for v in budgets) if budgets else None,
                whole_reservations={cls:dict(n=len(rows),wall_ms=summarize([r["wall_ms"] for r in rows]),
                      cpu_ms=summarize([r["cpu_ms"] for r in rows]),exhaustions=sum(r["exhaustions"] for r in rows))
                      for cls,rows in whole.items()},
                wake_lag_ms=summarize(wake),cycle_wall_ms=summarize(wall),cycle_cpu_ms=summarize(cpu))


def audit(work):
    matrix = read(work/"formal-matrix.json")
    groups = {}
    for cell in matrix["formal_cells"]:
        if (cell["experiment"],cell["scenario"],cell["load"]) != ("A","S3","idle"):
            continue
        group = cell["group"]
        rows = [inspect(work.parent/r["directory"],r,group) for r in cell["trials"]]
        success = [r for r in rows if r["passed"]]
        counts = {key:sum(r[key] for r in success) for key in ("cycles","timed_releases","missed_release_plus_period",
                                                               "first_samples_without_release")}
        counters = {k:sum(r["deltas"][k] for r in success) for k in rows[0]["deltas"]}
        counts.update(counters)
        for key in ("native_period_exhaustions","native_periods_with_exhaustions"):
            counts[key] = sum(r[key] for r in success) if success and all(r[key] is not None for r in success) else None
        counts["successful_workflows"] = len(success)
        counts["wake_lag_ms_trial_median"] = summarize([r["wake_lag_ms"]["median"] for r in success])
        counts["whole_reservation_count"] = sum(sum(v["n"] for v in r["whole_reservations"].values()) for r in success)
        counts["whole_reservation_exhaustions"] = (sum(sum(v["exhaustions"] for v in r["whole_reservations"].values())
                                                       for r in success) if counts["whole_reservation_count"] else None)
        groups[group] = dict(formal=len(rows), successful_totals=counts, rows=rows)
    return groups


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    print(json.dumps(audit(parser.parse_args().work),indent=2,allow_nan=False))
