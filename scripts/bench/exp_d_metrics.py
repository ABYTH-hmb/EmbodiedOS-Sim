"""Separate mixed API budgets from foreground ACC_QUERY deadlines in Exp-D."""
import argparse
from collections import Counter
import json
from pathlib import Path


# managed_accel.PROFILES and StarryOS embodied/abi.rs.
PROFILES = {"PlanRoute": 2, "GenerateCandidates": 2, "MoveToPosture": 0}
TERMINALS = {3: "COMPLETED", 4: "CANCELED", 5: "EXPIRED", 6: "FAILED"}


def mixed_rates(total, misses):
    """A mixed API call includes transport overhead and may have no queue job."""
    if not isinstance(total, int) or not isinstance(misses, int) or not 0 <= misses <= total:
        raise ValueError("Invalid mixed API call counts")
    return {"mixed_call_hit_rate": (total - misses) / total if total else None,
            "mixed_call_miss_rate": misses / total if total else None}


def mixed_summary(result):
    if not result:
        return {}
    # Historical ai_dhr actually counted the fraction of late/failed mixed calls.
    out = {k: v for k, v in result.items() if k not in ("ai_dhr", "samples")}
    if "total_calls" in result and "deadline_misses" in result:
        out.update(mixed_rates(result["total_calls"], result["deadline_misses"]))
    return out


def foreground_metrics(receipts, events):
    """One guest and one transport window. Reject missing or duplicate evidence."""
    actions = {}
    for event in events:
        if event.get("ability_task") not in PROFILES or event.get("event") not in ("action.started", "action.terminal"):
            continue
        inv = event["invocation_id"]
        identity = (event["execution"], event["ability_task"])
        record = actions.setdefault(inv, {"identity": identity, "events": set()})
        if not inv or not identity[0] or record["identity"] != identity or event["event"] in record["events"]:
            raise ValueError("Incomplete or ambiguous action identity")
        record["events"].add(event["event"])
    if any(len(a["events"]) != 2 for a in actions.values()):
        raise ValueError("Missing start or terminal event")
    if Counter(x["invocation"] for x in receipts) != Counter(actions.keys()):
        raise ValueError("Expected exactly one foreground worker receipt per invocation")
    jobs, rejected, seen = [], [], set()
    for row in receipts:
        execution, task = actions[row["invocation"]]["identity"]
        if row["task"] != task or row["task_class"] != PROFILES[task]:
            raise ValueError("Mismatched ability or task class")
        link = dict(execution=execution, invocation=row["invocation"], task=task, task_class=row["task_class"])
        if not row.get("job") and row.get("admission_errno"):
            rejected.append(dict(link, errno=row["admission_errno"]))
            continue
        job = row.get("job")
        state = row.get("terminal")
        if not job or job in seen or state not in TERMINALS or row.get("reaped") is not True:
            raise ValueError("Invalid job identity, terminal or reap receipt")
        seen.add(job)
        start, end, budget = (row.get(k) for k in ("submitted_ns", "finished_ns", "deadline_ns"))
        if not all(isinstance(t, int) and t > 0 for t in (start, end, budget)) or end < start:
            raise ValueError("Invalid ACC_QUERY timestamp or relative deadline")
        jobs.append(dict(link, job=job, submitted_ns=start, finished_ns=end, elapsed_ns=end-start,
                         deadline_ns=budget, terminal=TERMINALS[state], hit=state == 3 and end-start <= budget))

    def stats(group):
        hits = sum(j["hit"] for j in group)
        return dict(submitted=len(group), hits=hits, deadline_hit_rate=hits / len(group) if group else None)

    return dict(scope="foreground_acc_query_only", jobs=jobs, rejected_before_submission=rejected,
                all_foreground=stats(jobs), ai=stats([j for j in jobs if j["task_class"] == 2]),
                hc=stats([j for j in jobs if j["task_class"] == 0]))


def audit(folder):
    candidates = [folder / x for x in ("worker-during-transport.json", "accel-window.json") if (folder / x).is_file()]
    if len(candidates) != 1:
        raise ValueError("Expected one fixed or natural transport window")
    with (folder / "ability-invocations.jsonl").open() as f:
        metrics = foreground_metrics(json.loads(candidates[0].read_text()), map(json.loads, f))
    return dict(source=str(folder), **metrics)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", nargs="+", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    results = [audit(folder) for folder in args.window]
    encoded = json.dumps(results, indent=2, ensure_ascii=False)
    if args.save:
        with args.save.open("x") as f:
            f.write(encoded + "\n")
    print(encoded)
