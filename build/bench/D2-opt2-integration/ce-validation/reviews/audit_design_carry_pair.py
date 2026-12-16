"""Check matched design-verbatim carry qualifications using archived artifacts only.

Run with two trial directories after the per-trial transport, physical and (for
S4) transition audits. Acceptance of a chain is distinct from first-proposal
validity, deadline compliance and evidence of recovery after overload.
"""
import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def require(condition, label):
    if not condition:
        raise ValueError(label)


def proof(trial, group):
    ce = trial.parent / "D2-opt2-integration/ce-validation"
    reviews = ce / "reviews"
    job = read(ce / "jobs" / (trial.name + ".json"))
    receipt = read(ce / "runs" / (trial.name + ".json"))
    start = read(trial / "formal-start.json")
    result = read(trial / "measurement.json")
    seed = read(trial / "seed-storage.json")
    require(job["group"] == result["group"] == group, "group mismatch")
    require(job["directory"] == result["directory"] == receipt["directory"] == trial.name,
            "incorrect trial ID")
    require(not any(r["formal"] for r in (start, job, result)), "qualification only")
    require(receipt["phase"] == "verified" and receipt["returncode"] == 0 and
            receipt["passed"] and result["passed"] and all(result["checks"].values()),
            "trial not verified")
    release = read(trial / "exp_a/scene-release.json")
    require(release["guest_released"] and release["scene_released"] and
            start["guest_pid"] == release["guest_pid"], "release mismatch")
    digest = hashlib.sha256(read(ce.parent / "s3-prompt-provenance.json")["design"].encode()).hexdigest()
    require(start["input_condition"] == "design-verbatim" and
            start["prompt_sha256"] == job["prompt_sha256"] == digest, "design prompt mismatch")
    require(job["load"] == result["load"] == start["load"] in ("S4", "idle"), "load mismatch")
    loaded = start["load"] == "S4"
    require(start["strict_s4_requested"] == loaded and
            job["kind"] == ("carry" if loaded else "idlecarry"), "wrong runner")
    require(start["ablation"] == start["start_mode"] == start["delay_ms"] ==
            start["commit_delay_ms"] == job["test_delay_ms"] == 0, "injection or ablation")
    require(start["resources"] == job["resources"] == dict(vcpu=1, mib=4096,
            acceleration="kvm", solver_wall_s=3), "resource mismatch")
    require(seed["kernel"] == job["kernel"] == start["kernel"] and
            seed["verified"] and seed["top_sha256"] == job["seed_image"] and
            seed["measurement_revision"] == job["revision"], "unmatched image")
    require(job.get("https_mss") == 1200, "different transport profile")
    network = read(trial / "https-mss.json")
    require(network["bytes"] == job["https_mss"] and network["source"] ==
            job["https_mss_source_sha256"], "transport profile mismatch")
    transport = read(reviews / (trial.name + "-transport.json"))
    physical = read(reviews / (trial.name + "-physical.json"))
    require(physical["directory"] == trial.name and physical["passed"] and
            not physical["injected"] and len(physical["boxes"]) == 2, "missing physical proof")
    if loaded:
        trans = read(reviews / (trial.name + "-transition.json"))
        require(trans["verified"] and trans["guest_pid"] == start["guest_pid"] and
                trans["common"]["verified"] and result["background"] > 0, "discontinuous loads")
    else:
        require(not any(trial.glob("background-*")) and result["background"] == 0 and
                result["checks"]["no_interference"], "background jobs in idle")
    joint = group == "Opt1+Opt2"
    first = read(trial / "box-01/identity-before.json")
    require(first["platform"]["pilot_processes"], "no active pilot")
    rows = []
    for n, phys in enumerate(physical["boxes"], 1):
        box = trial / f"box-{n:02d}"
        rd = box / "transport/round-01"
        expected = start["generation"] + n
        for event in ("before", "after"):
            snap = read(box / ("identity-" + event + ".json"))
            require(all(snap[k] == first[k] for k in ("boot","qemu_start","physics_pid",
                    "physics_start","kernel")) and all(snap["platform"][k] == first["platform"][k]
                    for k in ("pilot_processes","pilot_id","scene_id","platform_id")) and
                    snap["platform"]["generation"] == expected, "guest, pilot or reset mismatch")
        result_box = read(box / "design-qualification.json")
        overlap = read(box / ("s4-box-audit.json" if loaded else "idle-box-audit.json"))
        cfg = read(rd / "result.json")["config"]
        scope = read(rd / "approved-plan-scope.json")
        require(cfg["load"] == start["load"].lower() and cfg["mode"] == "live-ai" and
                cfg["via"] == "pilot" and start["model"] == "deepseek-flash", "wrong model path")
        require(phys["input_verified"] and phys["physical_success"] and phys["dual_above_80mm"]
                and phys["both_clear_after_last_dual"] and phys["settled_s"] > 0 and
                phys["generations"] == [expected] and phys["terminal"] == "completed" and
                result_box["passed"] and all(result_box["checks"].values()), "incomplete box")
        require(phys["workflow"] == scope["workflow"] == result_box["workflow"] and
                len(phys["execution_ids"]) == 4 and phys["execution_ids"] == result_box["execution_ids"],
                "workflow mismatch")
        require(overlap["verified"] and all(overlap["checks"].values()) and
                phys["loads_by_step"] == ([True]*4 if loaded else []), "wrong overlap")
        counts = read(box / "after.json")
        before = read(box / "before.json")["counters"]
        jobs = counts["jobs_completed"] - before["jobs_completed"]
        samples = sum(len(r["samples"]) for r in read(box / "feedback-window.json"))
        window = read(box / "scheduler-window.json")
        require(samples > 0, "feedback not observed")
        if joint:
            checks = read(box / "control-period-verification.json")
            require(checks["verified"] and checks["matched"] == jobs == samples and
                    len([r for r in window if r["scope"] == "control_period"]) == jobs,
                    "scheduler mismatch")
        else:
            require(not window and jobs == 0, "independent group used scheduler")
        rows.append(dict(workflow=phys["workflow"], execution_ids=phys["execution_ids"],
                         elapsed_s=phys["elapsed_s"], xy_mm=phys["final_xy_mm"],
                         sampled_hz=phys["hz"], proposal=scope["classification"],
                         metered_calls=phys["model_calls"], feedback=samples, kernel_jobs=jobs,
                         over_budget=counts["jobs_over_budget"]-before["jobs_over_budget"]))
    require(len({r["workflow"] for r in rows}) == 2 and
            len({e for r in rows for e in r["execution_ids"] if e}) == 8, "repeated IDs")
    require(transport["header_200"] >= sum(r["metered_calls"] for r in rows) > 0,
            "unverified model calls")
    report = dict(directory=trial.name, group=group, revision=job["revision"], load=start["load"],
                  boxes=rows, foreground=result["foreground"], background=result["background"],
                  chain_spl=result["chain_spl"], headers=transport["header_200"],
                  retries=len(transport["retries"]))
    return report, start, seed, network


def paired(independent, joint):
    a, sa, ia, na = proof(independent, "Opt2")
    b, sb, ib, nb = proof(joint, "Opt1+Opt2")
    fields = ("scene_key", "seed", "layout", "kernel", "resources", "gate", "start_mode",
              "ablation", "load", "model", "prompt_sha256", "generation")
    require(all(sa[k] == sb[k] for k in fields) and na == nb, "unmatched controls")
    extra = {"ability-scheduler", "periodic-control-accounting"}
    require(not set(sa["mechanisms"]) & extra and
            set(sb["mechanisms"]) == set(sa["mechanisms"]) | extra, "mechanism mix")
    require(ia["original_solver_sha256"] == ib["original_solver_sha256"] and
            ia["runtime_patch_sha"] == ib["runtime_patch_sha"] and
            ia["modules"]["semantic-server"] == ib["modules"]["semantic-server"] and
            ia.get("place_reobserve") == ib.get("place_reobserve") and
            ia.get("reobserve") == ib.get("reobserve"),
            "solver or transport mismatch")
    diff = sorted(k for k in set(ia["modules"]) | set(ib["modules"])
                  if ia["modules"].get(k) != ib["modules"].get(k))
    require(set(diff) <= {"handlers/manipulator_motion.py","tool_load","managed_load_recovery"},
            "unexplained module difference")
    return dict(qualification_only=True, matched=True, controls={k:sa[k] for k in fields},
                solver_sha256=ia["original_solver_sha256"], https_mss=na["bytes"],
                additional_mechanisms=sorted(extra), different_modules=diff,
                independent=a, joint=b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("independent", type=Path)
    parser.add_argument("joint", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    evidence = json.dumps(paired(args.independent, args.joint), indent=2, ensure_ascii=False)
    if args.save:
        with args.save.open("x") as out:
            out.write(evidence + "\n")
    print(evidence)
