"""Join archived S4 carry evidence once, keeping all source windows and failures separate."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import audit_design_s3_milestones as stages
import audit_expiry_trial as motion
import audit_load_preflight as loads
import audit_model_phases as transport
import audit_s4_box_transition as transition
import exp_d_metrics as foreground


def read(path):
    return json.loads(path.read_text())


def persist(path, value):
    if path.exists():
        if read(path) != json.loads(json.dumps(value)):
            raise ValueError("Refusing to replace different evidence in " + path.name)
    else:
        with path.open("x") as h:
            json.dump(value, h, indent=2, ensure_ascii=False)


def fixed_periods_verified(box, receipt, feedback, jobs, counts, after):
    """Fixed calls have execution IDs but no natural-language workflow ID."""
    if box.name != "fixed-window" or receipt["workflow"] is not None:
        raise ValueError("Expected a fixed execution window")
    root = box.parent
    spec = read(root.parent/"D2-opt2-integration"/"ce-validation"/"jobs"/(root.name+".json"))
    if spec["kind"] != "mixed" or spec["group"] != "Opt1+Opt2" or spec["directory"] != root.name:
        raise ValueError("Fixed window registration mismatch")
    return fixed_trace_verified(root, spec["load"], receipt, feedback, jobs, counts, after)


def fixed_trace_verified(root, load, receipt, feedback, jobs, counts, after):
    """Cross-check physical execution, worker identity and one-to-one native periods for a known S2 root."""
    if receipt["workflow"] is not None:
        return False
    steps = read(root/"result.json")["loads"][load]["rounds"][0]["steps"]
    ids = [s["execution_id"] for s in steps if s.get("execution_id")]
    if not ids or len(ids) != len(set(ids)) or not receipt["balanced"]:
        return False
    with (root/"ability-invocations.jsonl").open() as stream:
        owners = {(e["execution"], e["invocation_id"], e["ability_task"])
                  for e in map(json.loads, stream) if e["execution"] in ids and e["event"] == "action.terminal"}
    samples = [(block, sample) for block in feedback for sample in block["samples"]]
    tasks = [v for v in jobs if v["scope"] == "control_period"]
    n = len(tasks)
    if not (n == len(samples) == len(receipt["data"]) == receipt["raw_feedback_cycles"]
            == receipt["native_jobs"] == receipt["matched"] == after["jobs_completed"]-counts["jobs_completed"]
            == after["jobs_cpu_caliber"]-counts["jobs_cpu_caliber"] > 0):
        return False
    used = set()
    for (block, sample), entry in zip(samples, receipt["data"]):
        key = (entry["execution"], entry["invocation"], entry["task"])
        if key not in owners or key[1:] != (block["invocation"], block["task"]):
            return False
        indices = [idx for idx, job in enumerate(tasks)
                   if job["tid"] == block["tid"] == entry["tid"] and job["pid"] == block["pid"]
                   and job["task"] == entry["task"] and job["invocation"] == entry["invocation"]
                   and job["begun"] and job["ended"] and job["period_ns"] == 20_000_000
                   and job["start_ns"] <= sample["start_ns"] == entry["start_ns"]
                   and entry["start_ns"] <= sample["finish_ns"] == entry["finish_ns"] <= job["end_ns"]
                   and job["release_ns"] == sample["release_ns"] == entry["release_ns"]
                   and job["after_cpu_ns"] >= job["before_cpu_ns"]]
        if len(indices) != 1 or indices[0] in used:
            return False
        used.add(indices[0])
    return len(used) == n


def periods(box, joint, *, fixed=False):
    feedback = read(box/"feedback-window.json")
    samples = [s for row in feedback for s in row["samples"]]
    jobs = read(box/"scheduler-window.json")
    verified = box/"control-period-verification.json"
    counts = read(box/"before.json")["counters"]
    after = read(box/"after.json")
    delta = {k: after[k]-counts[k] for k in ("jobs_completed", "jobs_over_budget", "mode_switches")}
    if joint:
        receipt = read(verified)
        matched = receipt["matched"]
        executed = (fixed_periods_verified(box, receipt, feedback, jobs, counts, after)
                    if fixed else receipt["executed_periods_verified"])
        ok = bool(receipt["verified"] and executed
                  and matched == receipt["native_jobs"] == len(samples) > 0)
    else:
        ok = bool(not jobs and not verified.exists() and delta["jobs_completed"] == 0 and samples)
        matched = 0
    explicit = [v for v in samples if v.get("release_ns") is not None]
    return dict(consistent=ok, feedback_count=len(samples), matched_jobs=matched, counters=delta,
                explicit_releases=len(explicit),
                elapsed_over_20ms=sum(s["finish_ns"]-s["release_ns"] > 20_000_000 for s in explicit),
                max_response_ms=max(((s["finish_ns"]-s["release_ns"])/1e6 for s in explicit), default=None))


def combine(root, save):
    folder = root.parent/"D2-opt2-integration/ce-validation"
    report = folder/"reviews"
    job = read(folder/"jobs"/(root.name+".json"))
    if job["kind"] != "carry" or job["test_delay_ms"] or job["load"] != "S4":
        raise ValueError("Expected an unmodified-delay S4 carry")
    if job["formal"]:
        from run_matched_s4_carry import check
        assert check(folder.parent, job)
        # The formal runner archives absolute source paths. Use the same identity on CLI replay.
        root = root.resolve(strict=True)
    physical = motion.audit(root)
    net = transport.audit(root)
    boxes = sorted(root.glob("box-??"))
    if len(boxes) != len(physical["boxes"]):
        raise ValueError("Missing physical receipt")
    cross = transition.boundaries(root) if len(boxes)==2 else None
    joint = job["group"] == "Opt1+Opt2"
    rows, times, metrics = [], [], []
    ids = []
    files = {"physical": physical, "transport": net}
    if cross:
        files["transition"] = cross
    for box, raw in zip(boxes, physical["boxes"]):
        item = read(box/("design-box.json" if job["formal"] else "design-qualification.json"))
        stamp = stages.audit(root, box)
        if stamp["workflow"] != raw["workflow"] or item["execution_ids"] != raw["execution_ids"]:
            raise ValueError("Workflow mismatch")
        times.append(stamp)
        d = foreground.audit(box)
        metrics.append(d)
        e = periods(box, joint)
        probe = "managed_tool_evidence" in read(root/"seed-storage.json")["modules"]
        load = loads.audit(box) if probe else None
        if load:
            files[box.name+"-preflight"] = load
        execution = raw["execution_ids"]
        ids.extend(v for v in execution if v)
        checks = dict(first_plan=stamp["validity"]=="first_proposal_verified", qualification=item["passed"], same_prompt=raw["input_verified"],
                      execution_ids=len(set(execution))==len(execution)==4 and all(execution),
                      physical=bool(raw["physical_success"] and raw["terminal"]=="completed"
                                    and raw["dual_above_80mm"] and raw["both_clear_after_last_dual"]
                                    and raw["final_xy_mm"] is not None),
                      four_loads=raw["loads_by_step"]==[True]*4,
                      timing=e["consistent"], sample_rate=20 <= raw["hz"] <= 50,
                      preflight_evidence=bool(load and load["preflights"] and all(
                          r["execution"] in execution and r.get("safe_admission", False)
                          for r in load["preflights"] if r["status"]=="succeeded")
                          and sum(r["status"]=="succeeded" for r in load["preflights"])>=2))
        if job["revision"] in ("load-span-v1", "placement-stream-v1", "opening-stage-v1", "verify-stream-v1", "release-stage-v1", "lift-stage-v1", "carry-grasp-v1", "carry-replan-v1"):
            checks["state_times"] = bool(load and load["observations"] and all(
                r.get("state_ordered", False) and (r["confirmed_ms"] == 0 or r["confirmed_window"])
                for r in load["observations"]))
        if job["revision"] in ("verify-stream-v1", "release-stage-v1", "lift-stage-v1", "carry-grasp-v1", "carry-replan-v1"):
            verified_reads = [r.get("verify_transport", {}) for r in (load or {}).get("observations", [])
                              if r["task"] == "VerifyToolLoad"]
            checks["verify_stream"] = bool(verified_reads and all(t.get("verified") for t in verified_reads)
                                           and any(t["reused"] > 0 for t in verified_reads))
        if job["revision"] in ("opening-stage-v1", "verify-stream-v1", "release-stage-v1", "lift-stage-v1", "carry-grasp-v1", "carry-replan-v1"):
            from audit_jaw_transport import audit as audit_jaw
            opened = audit_jaw(box, "SetOpening")
            files[box.name+"-opening"] = opened
            checks["opening"] = opened["verified"]
            if job["revision"] in ("release-stage-v1", "lift-stage-v1", "carry-grasp-v1", "carry-replan-v1"):
                released = audit_jaw(box, "Release")
                files[box.name+"-release"] = released
                checks["release"] = released["verified"]
                if job["revision"] in ("lift-stage-v1", "carry-grasp-v1", "carry-replan-v1"):
                    lifted = audit_jaw(box, "LiftHeldObject")
                    files[box.name+"-lift-motion"] = lifted
                    checks["lift_motion"] = lifted["verified"]
        if job["revision"] in ("carry-grasp-v1", "carry-replan-v1"):
            from audit_grasp_stream import audit as audit_grasp
            grasp = audit_grasp(read(box/"feedback-window.json"), read(box/"before.json")["generation"])
            files[box.name+"-grasp-stream"] = grasp
            checks["grasp_stream"] = grasp["verified"]
        rows.append(dict(box=box.name, workflow=raw["workflow"], execution_ids=execution,
                         checks=checks, end_s=stamp["end_s"], measured_hz=raw["hz"], first_plan=stamp["validity"],
                         elapsed_to_ready_s=stamp["input_to_ready_s"], peak_mm=raw["peak_lift_m"]*1000,
                         xy_mm=raw["final_xy_mm"], foreground=d["all_foreground"], feedback=e,
                         failed_actions=raw["failed_actions"]))
    summary = dict(trial=root.name, group=job["group"], revision=job["revision"], formal=job["formal"],
                   original_trial_pass=physical["passed"], boxes=rows,
                   cross_box=bool(cross and cross["verified"]), unique_executions=len(set(ids)),
                   headers=net["header_200"], retries=net["retries"], transport_errors=net["transport_errors"],
                    scope="Formal S4 pair. Auxiliary measurements do not add formal trials." if job["formal"] else
                    "Qualification diagnostics only. Do not credit formal, ablation, fault or standalone navigation rounds.")
    summary["verified_with_load_trace"] = bool(physical["passed"] and len(boxes)==2 and
        len(set(ids))==len(ids)==8 and summary["cross_box"] and all(all(v["checks"].values()) for v in rows))
    if save:
        for key, result in files.items():
            persist(report/(root.name+"-"+key+".json"),result)
        suffix = ("opt12" if joint else "opt2")+"-r"+str(job["index"])+".json"
        if job["formal"]:
            suffix = "formal-" + suffix
        persist(report/("exp-a-carry-"+suffix), times)
        persist(report/("exp-d-foreground-s3-"+suffix), metrics)
        persist(report/(root.name+"-joined.json"),summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    start = perf_counter()
    result = combine(args.trial, args.save)
    print(json.dumps({"analysis_s": perf_counter()-start, "summary":result}))
