"""Bind only the ten registered S4 pairs to the two verified, unmodified-delay carry images."""
import argparse
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from audit_carry_windows import persist
from dispatch_s4_design_chain import register, status

PROTOCOL = "matched-s4-carry-v1"
QUALS = {"Opt2": "D2-qual-carry-opt2-feedback-r6", "Opt1+Opt2": "D2-qual-carry-opt12-cycles-r22"}
PROFILE = "matched-cohort-v1"


def read(path):
    return json.loads(path.read_text())


def original_records(work):
    ce = work / "ce-validation"
    reviews = ce / "reviews"
    matrix = read(work / "formal-matrix.json")
    assert matrix["profile"] == PROFILE
    registry = read(work / "design-s4-chain-order.json")
    rows = [r for r in registry["runs"] if r["formal"]]
    assert len(rows) == 10
    pair = read(reviews / "lift-stage-v1-pair-opt2-r6-opt12-r22.json")
    assert not pair["formal"] and pair["joint_additions"] == ["ability-scheduler", "periodic-control-accounting"]
    assert [c["trial"] for c in pair["cohorts"] if c["motion_pass"] and c["cross_box"]] == list(QUALS.values())
    originals = {}
    for group, name in QUALS.items():
        cell, = [c for c in matrix["formal_cells"] if c["case"] == "同客机连续两箱"
                 and c["load"] == "S4" and c["group"] == group]
        assert cell["target"] == 5
        q = read(ce / "jobs" / (name + ".json"))
        proof = read(reviews / (name + "-joined.json"))
        assert proof["original_trial_pass"] and proof["unique_executions"] == 8 and proof["cross_box"]
        # First-proposal coverage is a distinct Exp-A result. Preserve both misses.
        assert len(proof["boxes"]) == 2
        missed = [[key for key, ok in box["checks"].items() if not ok] for box in proof["boxes"]]
        assert missed == ([[], []] if group == "Opt2" else [["first_plan"], ["first_plan"]])
        assert proof["verified_with_load_trace"] == (group == "Opt2")
        assert proof["trial"] == q["directory"] == name and proof["group"] == group == q["group"]
        assert read(work.parent / name / "measurement.json")["passed"]
        assert read(work.parent / name / "exp_a/scene-release.json")["guest_released"]
        assert q["test_delay_ms"] == 0 and q["https_mss"] == 1200 and q["kind"] == "carry"
        assert q["revision"] == "lift-stage-v1" and not q["formal"] and q["controls"] == ["consecutive"]
        assert all(q[k] == v for k, v in pair["common"].items())
        assert q["resources"] == dict(vcpu=1, mib=4096, acceleration="kvm", solver_wall_s=3)
        assert q["prompt_sha256"] == hashlib.sha256(read(work / "s3-prompt-provenance.json")["design"].encode()).hexdigest()
        assert q["input_condition"] == "design-verbatim" and q["boxes"] == 2 and q["load"] == "S4"
        variant = "joint" if group == "Opt1+Opt2" else "independent"
        seal = read(ce / q["revision"] / variant / "seal.json")
        assert seal["verified"] and seal["top_sha256"] == q["seed_image"] and seal["kernel"] == q["kernel"]
        assert Path(seal["image"]).is_file()
        originals[group] = q
    result = []
    for i, row in enumerate(rows):
        group, n = row["group"], row["pair"]
        assert n == 1 + i // 2 and row["order_in_pair"] == i % 2 + 1
        joint = group == "Opt1+Opt2"
        assert joint == bool((i % 2 + i // 2) % 2)
        variant = "opt12-cycles" if joint else "opt2-feedback"
        assert row["directory"] == f"D2-formal-design-chain-s4-{variant}-r{n}"
        q = originals[group]
        for field in ("scenario", "load", "experiment", "group", "matched_s4", "resources", "boxes",
                      "input_condition", "prompt_sha256"):
            assert row[field] == q[field], field
        refs = q["prerequisites"] + [q["directory"] + "/measurement.json"]
        assert all(read(work.parent / r)["passed"] for r in refs)
        result.append(dict(q, directory=row["directory"], index=n, pair=n, order_in_pair=row["order_in_pair"],
                           formal=True, qualification=q["directory"], registered=row["registered"],
                           profile=PROFILE, protocol=PROTOCOL, prerequisites=refs))
    return result



REPLAN = "carry-replan-v1"
CONTROL = "carry-reaction-v1"
REPLAN_QUALS = {"Opt1+Opt2": "D2-qual-carry-opt12-cycles-r25", "Opt2": "D2-qual-carry-opt2-feedback-r13"}


def refreshed_records(work, rows):
    """Only the final four reserved positions can change their image and qualification."""
    import carry_reaction
    ce = work / "ce-validation"
    reviews = ce / "reviews"
    folder = reviews / (CONTROL + "-candidate")
    receipt = read(folder / "formal-transition.json")
    assert receipt["profile"] == PROFILE and receipt["protocol"] == PROTOCOL
    assert receipt["controller"] == CONTROL
    assert receipt["unchanged_count"] == 6
    assert receipt["prior"] == rows and len(rows) == 10
    assert receipt["qualification"] == REPLAN_QUALS
    for item, digest in receipt["proof"].items():
        path = (work.parent / item).resolve(strict=True)
        assert work.parent.resolve() in path.parents
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    previous = rows[5]["directory"]
    disposition = read(reviews / (previous + "-reviewed.json"))
    assert not disposition["registered_trial_passed"] and disposition["next_authorized"]
    assert disposition["next_directory"] == rows[6]["directory"]
    versions = {}
    modes = {}
    for group, name in REPLAN_QUALS.items():
        qual = read(ce / "jobs" / (name + ".json"))
        pair = read(folder / (name + "-pair.json"))
        joined = read(reviews / (name + "-joined.json"))
        root = work.parent / name
        actual = carry_reaction.verify(work, root, qual)
        startup = read(folder / (name + "-startup.json"))
        assert startup["controller"] == actual == pair["controller"]
        assert actual["controller"] == CONTROL and actual["no_step_trace"]
        assert actual["evidence"] == receipt["controller_evidence"]
        assert pair["trial"] == joined["trial"] == qual["directory"] == name
        assert qual["group"] == pair["group"] == joined["group"] == group
        assert qual["revision"] == pair["version"] == joined["revision"] == REPLAN
        assert not qual["formal"] and not pair["formal"] and not joined["formal"]
        assert pair["motion_verified"] and pair["cross_box"] and not pair["transport_errors"]
        assert pair["executions"] == joined["unique_executions"] == 8
        assert joined["original_trial_pass"] and joined["cross_box"] and len(joined["boxes"]) == 2
        assert all(all(v for key,v in box["checks"].items() if key != "first_plan") for box in joined["boxes"])
        assert all(box["scope_assigned"] and all(box["checks"].values()) for box in pair["boxes"])
        assert pair["first_plan_hits"] == sum(bool(box["checks"]["first_plan"]) for box in joined["boxes"])
        assert read(root / "measurement.json")["passed"]
        release = read(root / "exp_a/scene-release.json")
        assert release["scene_released"] and release["guest_released"]
        variant = "joint" if group == "Opt1+Opt2" else "independent"
        seal = read(ce / REPLAN / variant / "seal.json")
        assert seal["verified"] and seal["top_sha256"] == qual["seed_image"]
        assert seal["kernel"] == qual["kernel"] and seal["measurement_revision"] == REPLAN
        assert hashlib.sha256(Path(seal["image"]).read_bytes()).hexdigest() == seal["top_sha256"]
        versions[group] = (seal["modules"]["grasp-object-0.4.23.zip"]["after"], seal["original_solver_sha256"])
        modes[group] = set(read(root / "formal-start.json")["mechanisms"])
    assert len(set(versions.values())) == 1
    assert modes["Opt1+Opt2"] - modes["Opt2"] == {"ability-scheduler","periodic-control-accounting"}
    assert not modes["Opt2"] - modes["Opt1+Opt2"]
    rebound = list(rows[:6])
    for old in rows[6:]:
        assert old["pair"] in (4, 5) and old["revision"] == "lift-stage-v1"
        name = REPLAN_QUALS[old["group"]]
        qual = read(ce / "jobs" / (name + ".json"))
        prereqs = qual["prerequisites"] + [name + "/measurement.json"]
        assert all(read(work.parent / p)["passed"] for p in prereqs)
        updated = dict(qual, directory=old["directory"], formal=True, index=old["pair"], pair=old["pair"],
                       order_in_pair=old["order_in_pair"], qualification=name, registered=old["registered"],
                       prerequisites=prereqs, profile=PROFILE, protocol=PROTOCOL)
        changed = {k for k in set(old) | set(updated) if old.get(k) != updated.get(k)}
        assert changed == {"qualification", "revision", "seed_image", "prerequisites", "carry_controller", "controller_evidence"}
        assert carry_reaction.validate(work, updated)["profile"] == CONTROL
        assert updated["prerequisites"][:-1] == old["prerequisites"][:-1]
        rebound.append(updated)
    assert receipt["runs"] == rebound
    return rebound


def records(work):
    rows = original_records(work)
    assert rows == read(work / (PROTOCOL + ".json"))["runs"]
    # No guest or input existed on the first preboot failure. Retain its directory.
    failed = rows[0]["directory"]
    proof = work / "ce-validation/reviews" / PROTOCOL / "preboot-opt2-r1"
    release = read(proof / "released.json")
    prior = read(proof / "preflight.json")
    assert prior["original"] == release["original"] == failed
    assert not prior["submitted"] and not prior["booted"] and not prior["matrix_credit"]
    assert release["guest_never_started"] and release["private_runtime_stopped"]
    assert release["replacement"] == failed + "-a2" and not release["formally_submitted"]
    assert not any((work.parent / failed / f).exists() for f in (
        "formal-start.json", "box-01", "host-command-receipts.jsonl", "measurement.json"))
    rows[0] = dict(rows[0], directory=release["replacement"], attempt=2, preflight_exclusion_of=failed)
    transition = work / "ce-validation/reviews" / (CONTROL + "-candidate") / "formal-transition.json"
    if transition.is_file():
        return refreshed_records(work, rows)
    return rows


def verify_boot(work, guest):
    # The only formal use of this test-only socket setting is a registered S4 pair.
    if not __debug__:
        raise RuntimeError("Boot validation requires assertions")
    assert guest.parent == Path("/tmp") and guest == guest.resolve(strict=True)
    assert guest.stat().st_uid == os.getuid() and guest.stat().st_mode & 0o077 == 0
    tag = "D2-" + guest.name[4:]
    row, = [r for r in records(work) if r["directory"] == tag]
    assert check(work, row)
    cfg = read(guest / "continue-run.json")
    assert cfg["stage"] == tag and cfg["kernel_sha256"] == row["kernel"]
    assert cfg["seed_inode"] == (guest / "seed.img").stat().st_ino
    assert read(work.parent / tag / "seed-storage.json")["top_sha256"] == row["seed_image"]
    lib = guest / "qemu_https_mss.so"
    assert not lib.is_symlink() and lib.stat().st_uid == os.getuid()
    info = read(work.parent / tag / "https-mss.json")
    assert info["bytes"] == row["https_mss"] == 1200
    assert info["source"] == row["https_mss_source_sha256"] == hashlib.sha256(
        (Path(__file__).parent / "qemu_https_mss.c").read_bytes()).hexdigest()
    assert info["library"] == hashlib.sha256(lib.read_bytes()).hexdigest()
    sys.path.insert(0, str(work))
    from run_s4_priority import inherited_slot
    assert inherited_slot() and not (work.parent / tag / "formal-start.json").exists()


def check(work, spec):
    assert spec["protocol"] == PROTOCOL and spec["formal"] and spec in records(work)
    assert spec in read(work / (PROTOCOL + "-active.json"))["runs"]
    assert spec == read(work / "ce-validation/jobs" / (spec["directory"] + ".json"))
    return True


def stage(work):
    rows = records(work)
    path = work / (PROTOCOL + "-active.json")
    if not path.exists():
        assert not any((work.parent / row["directory"]).exists() for row in rows)
    persist(path, dict(protocol=PROTOCOL, runs=rows))
    for row in rows:
        persist(work / "ce-validation/jobs" / (row["directory"] + ".json"), row)
    assert all(check(work, r) for r in rows)
    return rows


def audit(work, row):
    from audit_carry_windows import combine
    import audit_jaw_transport
    import audit_lift_stream
    import audit_trajectory_clock
    trial = work.parent / row["directory"]
    reviews = work / "ce-validation/reviews"
    assert check(work, row)
    result = read(trial / "measurement.json")
    assert result == read(trial / "design-s4-chain.json")
    assert all(result[key] == value for key, value in row.items())
    assert read(trial / "exp_a/scene-release.json")["guest_released"] and result["submitted"]
    assert read(work / "ce-validation/runs" / (trial.name + ".json"))["passed"] == result["passed"]
    register(work, trial)
    if row.get("carry_controller") == CONTROL:
        import carry_reaction
        control = carry_reaction.verify(work, trial, row)
        persist(reviews / (trial.name + "-controller.json"), control)
    summary = combine(trial, True)
    checks = {}
    for box in sorted(trial.glob("box-??")):
        jaw = audit_jaw_transport.audit(box)
        lift = audit_lift_stream.audit(box)
        clock = dict(trial=trial.name, box=box.name,
                     **audit_trajectory_clock.inspect(box / "transport/round-01/s3-trajectory.jsonl"))
        for suffix, data in [("jaw", jaw), ("lift-stream", lift), ("clock", clock)]:
            persist(reviews / f"{trial.name}-{box.name}-{suffix}.json", data)
        checks[box.name] = dict(close=jaw["verified"], lift=lift["transport_verified"], clock=not clock["requires_review"])
    passed = summary["verified_with_load_trace"] and len(checks) == 2 and all(all(c.values()) for c in checks.values())
    persist(reviews / (trial.name + "-formal-check.json"),
            dict(directory=trial.name, trial_pass=result["passed"], checks=checks, complete_evidence=passed,
                 full_trace=summary["verified_with_load_trace"], missed=[{k: v for k, v in r["checks"].items() if not v}
                                                                          for r in summary["boxes"]]))
    return passed


def run_one(work, index):
    sys.path[:0] = [str(work), str(work.parent / "D2-hwaccel-verification")]
    from run_live import qemu_pids
    from run_s4_priority import inherited_slot
    ce = work / "ce-validation"
    rows = stage(work)
    assert 1 <= index <= len(rows)
    row = rows[index-1]
    trial = work.parent / row["directory"]
    for earlier in rows[:index-1]:
        proof = read(ce / "reviews" / (earlier["directory"] + "-formal-check.json"))
        assert proof["complete_evidence"] or read(ce / "reviews" / (earlier["directory"] + "-reviewed.json"))["next_authorized"]
    with (work / "design-s4-chain-dispatch.lock").open("a") as own:
        fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not trial.exists()
        status(work, row, "waiting_for_scene", controller=os.getpid(), protocol=PROTOCOL)
        with (work / "formal-live-series.lock").open("a") as series, (work / "formal-live.lock").open("a") as scene:
            fcntl.flock(series, fcntl.LOCK_EX)
            fcntl.flock(scene, fcntl.LOCK_EX)
            run = dict(directory=trial.name, group=row["group"], formal=True, controller=os.getpid(), protocol=PROTOCOL)
            try:
                assert inherited_slot() and not list(qemu_pids()) and check(work, row)
                assert not trial.exists() and not (Path("/tmp") / ("eos-" + trial.name[3:])).exists()
                cell, = [c for c in read(work / "formal-matrix.json")["formal_cells"]
                         if c["case"] == "同客机连续两箱" and c["load"] == "S4" and c["group"] == row["group"]]
                assert [r["group_round"] for r in cell["trials"]] == list(range(1, row["pair"]))
                pair = read(work.parent / read(work / "matched-storage-state.json")["trial"] / "paired-geometry-storage.json")
                joint = row["group"] == "Opt1+Opt2"
                donor = Path("/tmp") / ("eos-" + pair["joint" if joint else "independent"][3:])
                args = [sys.executable, "-Bu", str(work / "run_camera_clock.py"), str(row["pair"]),
                        "--formal-s4-carry", "--measure=carry", "--gate", "--feedback", "--reuse=" + str(donor)]
                if row.get("attempt") == 2:
                    args.append("--attempt=2")
                if joint:
                    args.extend(["--combined", "--cycles"])
                with (work / (trial.name + ".chain.log")).open("x") as out:
                    proc = subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT)
                    run.update(runner_pid=proc.pid, started=datetime.now().astimezone().isoformat())
                    status(work, row, "running", runner_pid=proc.pid, controller=os.getpid(), protocol=PROTOCOL)
                    rc = proc.wait()
                passed = (trial / "measurement.json").is_file() and bool(read(trial / "measurement.json")["passed"])
                run.update(passed=passed, returncode=rc, ended=datetime.now().astimezone().isoformat(),
                           phase="verified" if passed and rc == 0 else "needs_review")
                persist(ce / "runs" / (trial.name + ".json"), run)
                if not (trial / "measurement.json").is_file():
                    status(work, row, "needs_review", reason="missing measurement", returncode=rc, protocol=PROTOCOL)
                    return False
                ok = audit(work, row) and rc == 0
                status(work, row, "verified" if ok else "needs_review", returncode=rc, protocol=PROTOCOL)
                return ok
            except Exception as error:
                status(work, row, "needs_review", reason=type(error).__name__, protocol=PROTOCOL)
                raise


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check-boot", type=Path)
    action.add_argument("--stage", action="store_true")
    action.add_argument("--run", type=int)
    action.add_argument("--audit", type=int)
    args = parser.parse_args()
    work = args.work.resolve()
    if args.check_boot:
        verify_boot(work, args.check_boot)
    elif args.stage:
        print(len(stage(work)))
    elif args.audit is not None:
        assert 1 <= args.audit <= 10
        sys.exit(0 if audit(work, records(work)[args.audit-1]) else 1)
    else:
        sys.exit(0 if run_one(work, args.run) else 1)
