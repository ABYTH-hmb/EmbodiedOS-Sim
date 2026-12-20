"""Run a preregistered original-prompt S3 trial on one sealed, scene-locked guest."""
from pathlib import Path
import json
import sys
import traceback

from current_native_trial import qemu_runtime_identity
from native_design_prompt_idle import measure_box, read, save
from release_native_trial import release_native_trial


def snapshot(guest, trial, start):
    from pair_identity import identity
    platform = identity(guest, guest)
    qemu = qemu_runtime_identity(start["guest_pid"])
    physics = read(trial / "private-runtime.json")
    def ticks(pid):
        return (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[19]
    assert platform["status"] == "observed" and platform["scene_id"] == start["scene"]
    assert platform["platform_id"] == qemu["pid"] == start["guest_pid"]
    assert qemu["kvm_vm_open"] and qemu["vcpu_handles"] == ["0","1"] and qemu["kvm_device_open"] and qemu["launch_flags"]=={"-machine":"q35","-accel":"kvm","-cpu":"host,+invtsc","-smp":"2","-m":"4G"}
    assert qemu["seed_drive"]["snapshot"] == "on" and qemu["seed_drive"]["format"] == "qcow2"
    return dict(platform=platform, qemu_start=ticks(qemu["pid"]), boot=qemu["boot_id"],
                physics_pid=physics["pid"], physics_start=ticks(physics["pid"]), kernel=start["kernel"])


def same_guest(left, right):
    from pair_identity import same_platform
    return same_platform(left["platform"], right["platform"]) and all(
        left[k] == right[k] for k in left if k != "platform")


def complete_executions(rows, boxes):
    """A missing dispatch is recorded as null. It is never an execution."""
    ids = [value for row in rows for value in row.get("execution_ids", [])]
    return (len(rows) == boxes and all(len(row.get("execution_ids", [])) == 4 for row in rows)
            and all(isinstance(value, str) and value.strip() for value in ids)
            and len(set(ids)) == 4 * boxes)


def motion_audit(trial, box, result):
    gates = read(box / "gate-window.json")
    refs = {r["reference"] for r in gates if r.get("allowed") and r.get("runtime_ack") and r.get("buffer_released")}
    commands = []
    path = trial / "host-command-receipts.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if r["scene"] in result.get("scene_ids", []) and r["generation"] in result.get("generations", []):
                commands.append(r["command"])
    return dict(commands=commands, count=len(commands), verified=bool(commands) and
                len(commands) == len(set(commands)) and all(c in refs for c in commands))


def approval_audit(box, result):
    rd = box / "transport/round-01"
    checks = [read(p) for p in sorted(rd.glob("scope-check-*.json"))]
    approved = read(rd / "s3-approved.json")
    return bool(checks and checks[-1].get("model_matches") and all(
        x["conversation"] == result["conversation"] for x in checks) and
        checks[-1]["proposal"] == approved.get("proposal") and
        checks[-1]["revision"] == approved.get("revision") and approved.get("workflow") == result["workflow"])


def run(work, guest):
    sys.path[:0] = [str(work), str(work.parent / "D2-hwaccel-verification")]
    cfg = read(guest / "continue-run.json")
    trial = work.parent / cfg["stage"]
    spec, = [r for r in read(work / "design-native-idle-series-order.json")["runs"] if r["directory"] == trial.name]
    start = read(trial / "formal-start.json")
    result = dict(spec, submitted=False, passed=False, rounds=[])
    try:
        assert start["kernel"] == spec["kernel"] and cfg["clearance_revision"] == "placement-worker"
        assert read(trial / "seed-storage.json")["top_sha256"] == spec["qualified_top_sha256"]
        assert start["resources"] == dict(vcpu=2, mib=4096, acceleration="kvm", solver_wall_s=3)
        assert all(read(work.parent / p).get("passed") for p in spec["prerequisites"])
        first = snapshot(guest, trial, start)
        last = first
        for i in range(1, spec["boxes"] + 1):
            box = trial / f"box-{i:02}"
            box.mkdir()
            before = snapshot(guest, trial, start)
            save(box / "identity-before.json", before)
            assert same_guest(first, before) and last["platform"]["generation"] == before["platform"]["generation"]
            row = measure_box(work, guest, trial, box, dict(spec, resources=start["resources"], box=i))
            result["submitted"] |= row.get("submitted", False)
            result["rounds"].append(row)
            after = snapshot(guest, trial, start)
            save(box / "identity-after.json", after)
            audit = motion_audit(trial, box, row)
            save(box / "motion-audit.json", audit)
            generation = before["platform"]["generation"] + 1
            row["formal_checks"] = dict(qualification=row["passed"], motion=audit["verified"],
                unchanged_guest=same_guest(first, after), approval=approval_audit(box, row),
                generation=row.get("generations") == [generation] and after["platform"]["generation"] == generation)
            row["verified"] = all(row["formal_checks"].values())
            last = after
            if not row["verified"]:
                break
        rows = result["rounds"]
        result["passed"] = (len(rows) == spec["boxes"] and all(r["verified"] for r in rows) and
                            len({r["conversation"] for r in rows}) == len(rows) and
                            len({r["workflow"] for r in rows}) == len(rows) and
                            complete_executions(rows, spec["boxes"]))
    except Exception as error:
        result.update(error=type(error).__name__, frames=[(Path(x.filename).name, x.lineno)
                      for x in traceback.extract_tb(error.__traceback__)])
    finally:
        # Read once after all timed boxes. Keep diagnostic errors separate from the official verdict.
        try:
            if result.get("passed"):
                from audit_idle_s3_feedback import collect
                collect(work, guest, trial, result["rounds"])
        except Exception as problem:
            result["postflight_error_type"]=type(problem).__name__
        try:
            release_native_trial(work, guest, trial)
        finally:
            save(trial / "design-formal.json", result)
    return result["passed"]


if __name__ == "__main__":
    work, guest = map(Path, sys.argv[1:])
    raise SystemExit(0 if run(work.resolve(), guest.resolve()) else 1)
