"""Recheck historical two-box chains using archived physical trajectories and workflow receipts."""
import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "build/bench"
sys.path.insert(0, str(BENCH / "D2-hwaccel-verification"))
from pair_identity import same_platform
from settling import calculate

SKILLS = ["semantic-navigation", "grasp-object", "semantic-navigation", "place-object"]
SOURCES = {"Linux": "L0-S3-pairs", "Fair": "D2-fair-formal-pairs", "Opt1": "D2-opt1-formal-pairs"}


def read(path):
    return json.loads(path.read_text())


def box(folder):
    raw = read(folder / "result.json")["s3_live_ai"]
    trajectory = folder / "s3-trajectory.jsonl"
    steady = (calculate(trajectory) or {}) if trajectory.exists() else {}
    identity = set()
    generations = set()
    samples = missing_scene = 0
    initial_z = max_lift = None
    if trajectory.is_file():
        with trajectory.open() as stream:
            for line in stream:
                if not line.strip():
                    continue
                row = json.loads(line)
                samples += 1
                generations.add(row["generation"])
                if row.get("instance_id"):
                    identity.add(row["instance_id"])
                else:
                    missing_scene += 1
                z = row["tote_pos"][2]
                if initial_z is None:
                    initial_z = z
                max_lift = max(z - initial_z, max_lift or 0.0)
    tasks = [s for t in raw.get("tasks", []) for s in t.get("subtasks", [])]
    ids = [s.get("execution_id") for s in tasks]
    completed = [i for i,s in enumerate(tasks) if i < 4 and s.get("skill_name") == SKILLS[i]
                 and s.get("status") == "completed" and s.get("execution_id")]
    physical = raw.get("physical") or {}
    error = steady.get("final_xy_mm")
    success = bool(raw["status"] == "completed" and len(tasks) == 4 and completed == [0,1,2,3]
                   and len(set(ids)) == 4 and len(generations) == 1 and max_lift is not None and max_lift >= .08
                   and error is not None and error <= 5 and steady.get("lifted_dual_contact_at_least_1s")
                   and steady.get("released_for_at_least_1s") and physical.get("end_grippers_released"))
    achieved = [i for i in completed if i < 3 or success]
    prefix = next((i for i in range(4) if i not in achieved), 4)
    first = folder / "first-plan-validity.json"
    plan = read(first) if first.is_file() else {}
    return dict(directory=str(folder.relative_to(BENCH)), status=raw["status"], success=success, achieved=len(achieved),
                prefix=prefix, workflow=raw.get("workflow_id"), executions=ids, conversation=raw.get("conversation_id"),
                approved_proposal=raw.get("proposal_id"), model=raw.get("model"), metered_calls=(raw.get("metering") or {}).get("calls"),
                archived_approval_matches=bool(raw.get("proposal_id") and plan.get("approved_proposal_id")==raw["proposal_id"]
                                               and plan.get("conversation_id")==raw.get("conversation_id")),
                elapsed_s=raw.get("e2e_wct_s"), final_xy_mm=error, max_lift_m=max_lift,
                lifted_dual_contact_s=steady.get("lifted_dual_contact_s"), released_stable_s=steady.get("settled_observed_s"),
                samples=samples, generations=sorted(generations), scene_ids=sorted(identity), missing_scene_frames=missing_scene)


def cohort(group, load):
    directory = BENCH / (SOURCES[group] + "-" + load)
    register = read(directory / "result.json")
    pairs = []
    for old in register["pairs"]:
        p = old["pair"]
        rows = [box(directory / f"pair-{p:02d}" / f"round-{i:02d}") for i in (1,2)]
        before, after = old["identity_before"], old["identity_after"]
        same = same_platform(before, after)
        for_end = old.get("identities_at_measured_end") or []
        terminal_match = len(for_end)==2 and all(same_platform(before,t) for t in for_end)
        uninterrupted = bool((same or terminal_match) and not old.get("continued_on_new_platform"))
        measured_generations = [r["generations"] for r in rows]
        generation_match = (isinstance(before.get("generation"),int)
                            and measured_generations==[[before["generation"]+1],[before["generation"]+2]])
        all_ids = [exe for r in rows for exe in r["executions"] if exe]
        linked = (len(all_ids)==len(set(all_ids))==8 and all(r["workflow"] and r["conversation"] for r in rows)
                  and len({r["workflow"] for r in rows})==2 and len({r["conversation"] for r in rows})==2)
        both = all(r["success"] for r in rows)
        full_scene = bool(before.get("scene_id") and all(r["samples"] and not r["missing_scene_frames"]
                          and r["scene_ids"]==[before["scene_id"]] for r in rows))
        length = rows[0]["prefix"] + (rows[1]["prefix"] if rows[0]["prefix"]==4 and not old.get("continued_on_new_platform") else 0)
        pairs.append(dict(pair=p, platform_before=before.get("platform_id"), platform_after=after.get("platform_id"),
                          two_physical=both, distinct_executions=linked, platform_continuity=uninterrupted,
                          generation_match=generation_match, scene_in_every_frame=full_scene,
                          historical_chain_verified=both and linked and generation_match and uninterrupted,
                          formal_comparable=False, recorded_uninterrupted=old["uninterrupted"],
                          recorded_physical=[r.get("strict_success") for r in old["rounds"]],
                          consecutive_steps=length, completed_steps=sum(r["achieved"] for r in rows), boxes=rows))
    rows=[r for p in pairs for r in p["boxes"]]
    passed=[r for r in rows if r["success"]]
    return dict(group=group,load=load,directory=directory.name,pairs=pairs,summary=dict(
        archived_pairs=len(pairs), physical_boxes=len(passed), submitted_boxes=sum(bool(r["conversation"]) for r in rows),
        historical_chains=sum(p["historical_chain_verified"] for p in pairs),
        all_frame_scene_identified=sum(p["scene_in_every_frame"] for p in pairs),
        distinct_platforms_at_chain_start=len({p["platform_before"] for p in pairs if p["platform_before"] is not None}),
        achieved_steps=sum(p["completed_steps"] for p in pairs), mean_prefix=statistics.mean(p["consecutive_steps"] for p in pairs),
        successful_median_s=statistics.median(r["elapsed_s"] for r in passed) if passed else None,
        approved_conversations=sum(r["archived_approval_matches"] for r in rows),
        recorded_physical_disagreements=sum(r["success"]!=old for p in pairs for r,old in zip(p["boxes"],p["recorded_physical"])),
        recorded_platform_disagreements=sum(p["platform_continuity"]!=p["recorded_uninterrupted"] for p in pairs)))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    result=[cohort(group,load) for group in SOURCES for load in ("idle","s4")]
    if args.out:
        tmp=args.out.with_suffix(".history.tmp")
        tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
        tmp.replace(args.out)
    for row in result:
        print(row["group"],row["load"],json.dumps(row["summary"]))
