"""Summarize the enrolled StarryOS S3 idle pairs using their archived physical and kernel evidence."""
import argparse
from collections import Counter
from itertools import groupby
import json
from math import comb
from pathlib import Path
import random

from common import cliffs_delta, fisher_exact_2x2, percentile

GROUPS = ("Opt2", "Opt1+Opt2")
SEED = 20261206
REPLICATES = 10000


def read(path):
    return json.loads(path.read_text())


def summary(values, seed=SEED):
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    rng = random.Random(seed)
    medians, tails = [], []
    for _ in range(REPLICATES):
        sample = sorted(rng.choices(ordered, k=len(ordered)))
        medians.append(percentile(sample, 50))
        tails.append(percentile(sample, 99))
    def interval(replicates):
        replicates.sort()
        return [percentile(replicates, 2.5), percentile(replicates, 97.5)]
    return dict(n=len(ordered), p50=percentile(ordered, 50), p99=percentile(ordered, 99),
                p50_ci95=interval(medians), p99_ci95=interval(tails), minimum=ordered[0], maximum=ordered[-1])


def rank_test(first, second):
    """Exact label permutation of midrank sums, including ties, for these small cohorts."""
    ordered = sorted([(v, 0) for v in first] + [(v, 1) for v in second])
    ranks2 = []
    rank_sum2 = 0
    for _, members in groupby(ordered, key=lambda item: item[0]):
        items = list(members)
        midrank2 = 2 * len(ranks2) + len(items) + 1
        rank_sum2 += midrank2 * sum(group == 0 for _, group in items)
        ranks2.extend([midrank2] * len(items))
    n = len(first)
    counts = [Counter() for _ in range(n + 1)]
    counts[0][0] = 1
    for rank in ranks2:
        for width in range(n, 0, -1):
            for value, count in counts[width-1].items():
                counts[width][value + rank] += count
    lower = sum(c for r, c in counts[n].items() if r <= rank_sum2)
    upper = sum(c for r, c in counts[n].items() if r >= rank_sum2)
    p = min(1., 2 * min(lower, upper) / comb(len(ranks2), n))
    return dict(u_first=(rank_sum2-n*(n+1))/2, exact_two_sided_p=p, cliffs_delta=cliffs_delta(first, second))


def collect(work):
    matrix = read(work/"formal-matrix.json")
    cells = [c for c in matrix["formal_cells"] if c["experiment"]=="A" and c["scenario"]=="S3" and c["load"]=="idle"]
    if {c["group"] for c in cells} != set(GROUPS) or len(cells)!=2:
        raise ValueError("Missing or duplicate idle S3 cohort")
    seen = set()
    data = {}
    for cell in cells:
        group = cell["group"]
        rows = []
        for row in cell["trials"]:
            trial = work.parent / row["directory"]
            start = read(trial/"formal-start.json")
            end = read(trial/"formal-end-scene.json")
            result = read(trial/"transport/round-01/result.json")["s3_live_ai"]
            if row.get("model_run") and not row["workflow"]:
                from submitted_model_failure import model_failure
                failure = model_failure(trial)
                order = read(work/f"formal-live-idle-pair-{row['pair']:02}.json")["order"]
                if not (failure and failure == read(trial/"model-failure-evidence.json")
                        and failure["group"] == group == order[row["order_in_pair"]-1]
                        and row["model_run"] == failure["model_run"] and row["model_run"] not in seen
                        and row["seed"] == start["seed"] == end["seed"] == 7
                        and row["generation"] == end["generation"] and row["scene"] == start["scene"]
                        and row["status"] == result["status"] and row["measured_s"] == failure["elapsed_s"]
                        and not row["physical"] and not row["mechanism_verified"] and not row["executions"]):
                    raise ValueError(f"Submitted model failure identity mismatch in {trial.name}")
                seen.add(row["model_run"])
                rows.append(dict(group=group,pair=row["pair"],directory=trial.name,workflow=None,
                                 model_run=row["model_run"],passed=False,terminal=result["status"],
                                 terminal_s=failure["elapsed_s"],plan_s=None,first_motion_s=None,
                                 lift_mm=None,dual_contact_s=None,settled_s=None,placement_mm=None,
                                 kernel_jobs=None,matched_commands=None))
                continue
            validation = read(trial/"clock-workflow-validation.json")
            verdict = read(trial/"mechanism-combination.json")
            gate = read(trial/"frame-gate-workflow.json")
            order = read(work/f"formal-live-idle-pair-{row['pair']:02}.json")["order"]
            execution = {a["execution_id"] for t in result["tasks"] for a in t["subtasks"] if a.get("execution_id")}
            if not (row["workflow"]==result["workflow_id"]==verdict["workflow"]==gate["workflow"]==validation["workflow"]
                    and group==verdict["group"]==order[row["order_in_pair"]-1]
                    and row["status"]==result["status"] and row["seed"]==start["seed"]==end["seed"]==7
                    and row["scene"]==start["scene"]==end["instance_id"] and row["generation"]==end["generation"]
                    and end["generation"]>start["generation"] and start["start_mode"]==0 and start["load"]=="idle"
                    and start["resources"]=={"vcpu":1,"mib":4096,"acceleration":"kvm","solver_wall_s":3}
                    and set(verdict["executions"])==execution and row["workflow"] not in seen):
                raise ValueError(f"Mismatched formal evidence in {trial.name}")
            seen.add(row["workflow"])
            with (trial/"transport/round-01/s3-trajectory.jsonl").open() as frames:
                count = 0
                for line in frames:
                    frame = json.loads(line)
                    count += 1
                    if (frame["instance_id"],frame["generation"]) != (row["scene"],row["generation"]):
                        raise ValueError(f"Trajectory identity changed in {trial.name}")
            physics = result["physical"]
            settling = validation["settling"]
            passed = bool(verdict["passed"] and verdict["physical"])
            if count!=physics["sample_count"] or passed!=bool(row["mechanism_verified"] and row["physical"]):
                raise ValueError(f"Physical evidence differs for {trial.name}")
            if passed and not (len(execution)==4 and result["status"]=="completed" and physics["end_grippers_released"]
                               and settling["released_for_at_least_1s"] and settling["lifted_dual_contact_at_least_1s"]
                               and settling["final_xy_mm"]<=5):
                raise ValueError(f"Incomplete release evidence in {trial.name}")
            rows.append(dict(group=group,pair=row["pair"],directory=trial.name,workflow=row["workflow"],passed=passed,
                             terminal=result["status"],terminal_s=result["e2e_wct_s"],plan_s=result["ttfp_s"],
                             first_motion_s=result["ttfm_s"],lift_mm=1000*physics["max_tote_lift_m"],
                             dual_contact_s=settling["lifted_dual_contact_s"],
                             settled_s=settling["settled_observed_s"] if passed else None,
                             placement_mm=settling["final_xy_mm"] if passed else None,
                             kernel_jobs=gate["deltas"]["jobs_completed"],matched_commands=gate["host_motion_matches"]))
        if (len(rows)!=cell["attempted"] or sum(r["passed"] for r in rows)!=cell["passed"]
                or len({r["pair"] for r in rows})!=len(rows)):
            raise ValueError(f"Formal denominator differs for {group}")
        data[group]=rows
    return data


def analyze(data):
    per_group={}
    for group, rows in data.items():
        successes=[r for r in rows if r["passed"]]
        measurements={}
        for key in ("terminal_s","plan_s","first_motion_s"):
            measurements[key+"_all"]=summary([r[key] for r in rows if r[key] is not None])
        for key in ("terminal_s","placement_mm","lift_mm","dual_contact_s","settled_s"):
            measurements[key+"_success"]=summary([r[key] for r in successes])
        per_group[group]=dict(attempted=len(rows),passed=len(successes),failed=len(rows)-len(successes),
                              measurements=measurements,rows=rows)
    first,second=(per_group[g] for g in GROUPS)
    comparisons={}
    for key in ("terminal_s","placement_mm"):
        a,b=({r["pair"]:r[key] for r in v["rows"] if r["passed"]} for v in (first,second))
        if not (a and b):
            continue
        test=rank_test(list(b.values()),list(a.values()))
        pairs=sorted(a.keys()&b.keys())
        differences=[b[i]-a[i] for i in pairs]
        nz=[d for d in differences if d]
        k=min(sum(d>0 for d in nz),sum(d<0 for d in nz))
        sign_p=min(1., 2*sum(comb(len(nz),j) for j in range(k+1))/2**len(nz)) if nz else 1.
        comparisons[key]=dict(rank=test,matched_pairs=pairs,matched_differences=differences,
                              paired_difference=summary(differences),exact_sign_p=sign_p)
    # Holm correction within the two designated continuous endpoint tests.
    ranked=sorted(comparisons.values(),key=lambda body:body["rank"]["exact_two_sided_p"])
    adjusted=0.
    for i,body in enumerate(ranked):
        adjusted=max(adjusted,min(1.,(len(ranked)-i)*body["rank"]["exact_two_sided_p"]))
        body["rank"]["holm_p"]=adjusted
    success_p=fisher_exact_2x2(first["passed"],first["failed"],second["passed"],second["failed"])
    return dict(groups=per_group,success_rate_fisher_p=min(1.,success_p),successful_endpoint_comparisons=comparisons,
                direction="Opt1+Opt2 minus Opt2",bootstrap_replicates=REPLICATES,bootstrap_seed=SEED,
                scope="First formal attempts reaching model submission in the idle pair ledger. Diagnostic retries excluded.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    args=parser.parse_args()
    print(json.dumps(analyze(collect(args.work)),indent=2,allow_nan=False))
